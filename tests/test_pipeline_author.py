import json
import subprocess
from pathlib import Path

import pytest

from task_factory.author.author import (
    FileEdit,
    _apply_search_replace,
    _extract_failure_excerpt,
    _extract_relevant_context,
    author_task_spec_first,
    extract_test_nodeids,
    generate_diff_in_worktree,
)
from task_factory.llm.client import LLMConfig
from task_factory.propose.proposer import FeatureProposal


def _init_temp_git_repo(repo: Path) -> str:
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "mod.py").write_text("def greet():\n    return 'hi'\n")
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
    return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()


def test_extract_test_nodeids() -> None:
    code = (
        "def helper():\n    pass\n\n"
        "def test_one():\n    assert True\n\n"
        "class TestSuite:\n    def test_two(self):\n        assert True\n"
    )
    assert extract_test_nodeids(code) == [
        "test_feature.py::test_one",
        "test_feature.py::TestSuite::test_two",
    ]

    with pytest.raises(ValueError, match="no top-level test_"):
        extract_test_nodeids("def helper():\n    pass\n")


def test_generate_diff_in_worktree_and_reject_traversal(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sha = _init_temp_git_repo(repo)

    diff = generate_diff_in_worktree(
        repo_path=repo,
        base_commit=sha,
        edits=[FileEdit(path="src/mod.py", search="return 'hi'", replace="return 'hello'")],
    )
    assert "+    return 'hello'" in diff
    # Line-trimmed fallback also works when indentation differs in search
    diff_ws = generate_diff_in_worktree(
        repo_path=repo,
        base_commit=sha,
        edits=[FileEdit(path="src/mod.py", search="def greet():\nreturn 'hi'", replace="def greet():\n    return 'hey'")],
    )
    assert "+    return 'hey'" in diff_ws

    # Unindented search against indented block preserves target indentation offset
    indented = "class A:\n    def f(self):\n        return 1\n"
    patched = _apply_search_replace(indented, "def f(self):\n    return 1", "def f(self):\n    return 2", "m.py")
    assert "    def f(self):\n        return 2\n" in patched
    # Original repo remains untouched
    assert "return 'hi'" in (repo / "src" / "mod.py").read_text()

    with pytest.raises(ValueError, match="Unsafe edit path"):
        generate_diff_in_worktree(
            repo_path=repo,
            base_commit=sha,
            edits=[FileEdit(path="../escape.py", search="x", replace="y")],
        )


def test_author_task_spec_first(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sha = _init_temp_git_repo(repo)

    class _SeqBackend:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, *, system: str, user: str) -> str:
            self.calls += 1
            if self.calls == 1:
                return json.dumps({"instruction_md": "# Spec\n1. Update greet() to return hello.\n" * 3})
            if self.calls == 2:
                return json.dumps({"test_code": "def test_greet_hello():\n    assert True\n"})
            return json.dumps(
                {"edits": [{"path": "src/mod.py", "search": "return 'hi'", "replace": "return 'hello'"}]}
            )

    prop = FeatureProposal(
        task_slug="greet-hello",
        title="Update greet",
        bucket="new_rule",
        summary="Change greet output",
        target_files=["src/mod.py"],
        new_symbols=["greet_v2"],
        requirements=["R1: return hello", "R2: keep signature"],
    )
    authored = author_task_spec_first(
        proposal=prop,
        repo_path=repo,
        base_commit=sha,
        backend=_SeqBackend(),
        config=LLMConfig(base_url="http://localhost:11434/v1", api_key="ollama", model="m1"),
    )
    assert authored.fail_to_pass == ["test_feature.py::test_greet_hello"]
    assert "+    return 'hello'" in authored.patch_diff


def test_generate_diff_in_worktree_rejects_syntax_error(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sha = _init_temp_git_repo(repo)
    with pytest.raises(ValueError, match="Invalid Python syntax"):
        generate_diff_in_worktree(
            repo_path=repo,
            base_commit=sha,
            edits=[FileEdit(path="src/mod.py", search="return 'hi'", replace="return ('hi'")],
        )


def test_extract_relevant_context_targets_symbol_class() -> None:
    helpers = "\n".join(f"def _helper_{i}(allow=True):\n    return allow\n" for i in range(40))
    big_src = f"{helpers}\nclass Group:\n    def __init__(self, x=1):\n        self.x = x\n"
    prop = FeatureProposal(
        task_slug="group-aliases",
        title="Add Group aliases",
        bucket="feature_interaction",
        summary="Support command aliases on Group.",
        target_files=["src/click/core.py"],
        new_symbols=["core.Group.aliases"],
        requirements=["Allow aliases on Group"],
    )
    ctx = _extract_relevant_context("src/click/core.py", big_src, prop, max_chars=600)
    assert "class Group:" in ctx
    assert "def __init__(self, x=1):" in ctx


def test_extract_failure_excerpt_normalizes_timings_and_dirs() -> None:
    log_a = "..... [100%]\n=== FAILURES ===\n/tmp/pytest-of-root/pytest-1/t0\n1 passed in 8.43s\n"
    log_b = "..... [100%]\n=== FAILURES ===\n/tmp/pytest-of-ash09/pytest-7/t0\n1 passed in 9.12s\n"
    assert _extract_failure_excerpt(log_a) == _extract_failure_excerpt(log_b)
    assert "in <TIME>" in _extract_failure_excerpt(log_a)
    assert "pytest-tmp" in _extract_failure_excerpt(log_a)
