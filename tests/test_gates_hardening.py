import json
from pathlib import Path

from task_factory.gates.alignment import check_spec_alignment
from task_factory.gates.flakiness import check_flakiness
from task_factory.gates.hygiene import check_hygiene
from task_factory.gates.mutation import (
    compute_mutation_score,
    generate_ast_mutants,
    generate_line_mutants,
    parse_diff_targets,
)
from task_factory.harbor.package import HarborTaskSpec, write_harbor_package
from task_factory.harness.runner import HarborRunResult
from task_factory.llm.client import LLMConfig


def _make_sample_task(task_dir: Path) -> Path:
    spec = HarborTaskSpec(
        name="innodata/sample",
        description="Sample",
        instruction_md="# Feature\n1. Support new_flag option.\n2. Raise ValueError on conflict.\n",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        repository="https://github.com/pallets/click",
        license_spdx="BSD-3-Clause",
        patch_diff=(
            "diff --git a/src/click/core.py b/src/click/core.py\n"
            "+++ b/src/click/core.py\n"
            "@@ -1,2 +1,4 @@\n"
            "+        if new_flag == True:\n"
            "+            raise ValueError('bad')\n"
        ),
        feature_test_code="def test_new_flag():\n    assert True\n",
        fail_to_pass=["test_feature.py::test_new_flag"],
        pass_to_pass=["tests/test_basic.py::test_ok"],
    )
    return write_harbor_package(spec, task_dir)


def test_g6_hygiene_passes_clean_and_catches_leaks(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "clean")
    assert check_hygiene(tdir).passed is True

    # Leak test function name into instruction.md
    (tdir / "instruction.md").write_text("# Feature\n1. Make test_new_flag pass.\n")
    res = check_hygiene(tdir)
    assert res.passed is False
    assert "leaks test function name" in res.detail

    # Restore instruction.md, break Dockerfile
    (tdir / "instruction.md").write_text("# Feature\n1. Clean spec.\n")
    (tdir / "environment" / "Dockerfile").write_text("FROM python:3.13\nCOPY tests/ /tests/\n")
    res_df = check_hygiene(tdir)
    assert res_df.passed is False
    assert "forbidden directory" in res_df.detail

    # Fix Dockerfile, inject network API call in test_feature.py
    (tdir / "environment" / "Dockerfile").write_text("FROM python:3.13\n")
    (tdir / "tests" / "test_feature.py").write_text("import requests\ndef test_new_flag():\n    requests.get('http://example.com')\n")
    res_net = check_hygiene(tdir)
    assert res_net.passed is False
    assert "network" in res_net.detail

    # Public def signatures & docstrings documented in instruction.md are allowed,
    # whereas long implementation body lines remain caught.
    (tdir / "tests" / "test_feature.py").write_text("def test_new_flag():\n    assert True\n")
    (tdir / "solution" / "solve.sh").write_text(
        "#!/bin/bash\n"
        "+def load_default_map_from_file(\n"
        "+    filepath: str | None = None,\n"
        '+    """Load mapping from disk automatically."""\n'
        "+    resolved_mapping = compute_internal_map_cache(filepath)\n"
    )
    (tdir / "instruction.md").write_text(
        "# Feature\n1. Add def load_default_map_from_file(\n   filepath: str | None = None,\n"
    )
    assert check_hygiene(tdir).passed is True
    (tdir / "instruction.md").write_text(
        "# Feature\n1. Call resolved_mapping = compute_internal_map_cache(filepath)\n"
    )
    res_leak = check_hygiene(tdir)
    assert res_leak.passed is False
    assert "leaks reference code line" in res_leak.detail


def test_g5_flakiness_consistent_and_inconsistent(tmp_path: Path) -> None:
    def _consistent_runner(*, task_dir, agent, output_dir, harbor_bin="harbor"):
        return HarborRunResult(
            agent=agent,
            exit_code=0,
            reward=0.0 if agent == "nop" else 1.0,
            p2p_exit=0,
            f2p_passed=0 if agent == "nop" else 3,
            f2p_total=3,
            reward_reason="ok",
            valid=True,
            failure_detail=None,
            output_dir=output_dir,
        )

    ok_res = check_flakiness(
        task_dir=tmp_path,
        out_dir=tmp_path / "f1",
        repeats=3,
        runner=_consistent_runner,
    )
    assert ok_res.passed is True

    calls = {"n": 0}

    def _flaky_runner(*, task_dir, agent, output_dir, harbor_bin="harbor"):
        calls["n"] += 1
        flaky_fail = agent == "oracle" and calls["n"] == 4
        return HarborRunResult(
            agent=agent,
            exit_code=0,
            reward=0.0 if (agent == "nop" or flaky_fail) else 1.0,
            p2p_exit=0,
            f2p_passed=0 if (agent == "nop" or flaky_fail) else 3,
            f2p_total=3,
            reward_reason="flaky" if flaky_fail else "ok",
            valid=not flaky_fail,
            failure_detail="flaky" if flaky_fail else None,
            output_dir=output_dir,
        )

    bad_res = check_flakiness(
        task_dir=tmp_path,
        out_dir=tmp_path / "f2",
        repeats=3,
        runner=_flaky_runner,
    )
    assert bad_res.passed is False


def test_g4_spec_alignment_structural_and_llm(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "align")
    res_struct = check_spec_alignment(task_dir=tdir)
    assert res_struct.passed is True
    assert res_struct.metrics["requirements"] == 2

    class _JudgeBackend:
        def complete(self, *, system: str, user: str) -> str:
            return json.dumps(
                {
                    "aligned": False,
                    "unmapped_requirements": ["R2"],
                    "under_specified_assertions": [],
                    "reason": "R2 not tested",
                }
            )

    res_llm = check_spec_alignment(
        task_dir=tdir,
        backend=_JudgeBackend(),
        config=LLMConfig(base_url="http://localhost:11434/v1", api_key="ollama", model="m1"),
    )
    assert res_llm.passed is False
    assert "R2 not tested" in res_llm.detail


def test_g3_mutation_helpers() -> None:
    solve_text = (
        "diff --git a/src/click/core.py b/src/click/core.py\n"
        "+++ b/src/click/core.py\n"
        "@@ -1,2 +1,4 @@\n"
        "+        if x == True:\n"
        "+            raise ValueError('bad')\n"
        "+        return cmd\n"
    )
    targets = parse_diff_targets(solve_text)
    assert "src/click/core.py" in targets
    src = "def f(x, cmd):\n        if x == True:\n            raise ValueError('bad')\n        return cmd\n"
    muts = generate_line_mutants(
        rel_path="src/click/core.py",
        source_text=src,
        added_lines=targets["src/click/core.py"],
    )
    assert len(muts) >= 3
    assert {"cmp_flip", "stmt_delete", "return_none"}.issubset({m.operator for m in muts})

    score_ok, passed_ok = compute_mutation_score(killed=8, total=10, threshold=0.70)
    assert score_ok == 0.8 and passed_ok is True

    score_zero, passed_zero = compute_mutation_score(killed=0, total=0, threshold=0.70)
    assert score_zero == 0.0 and passed_zero is False


def test_g3_ast_mutants_cover_all_operators_and_exclude_invalid() -> None:
    src = (
        "def evaluate(a, b, flag):\n"
        "    if a > 2 and b is not None:\n"
        "        x = helper(a, flag=flag)\n"
        "        return x\n"
        "    return 0\n"
    )
    added = [
        "    if a > 2 and b is not None:",
        "        x = helper(a, flag=flag)",
        "        return x",
    ]
    plan = generate_ast_mutants(
        rel_path="src/click/core.py",
        source_text=src,
        added_lines=added,
        max_mutants=20,
    )
    ops = {m.operator for m in plan.mutants}
    assert {"cmp_flip", "bool_op_swap", "bool_negate", "const_delta", "arg_drop", "stmt_delete", "return_none"}.issubset(ops)
    for m in plan.mutants:
        compile(m.mutated, m.rel_path, "exec")  # zero SyntaxError mutants

    bad_plan = generate_ast_mutants(rel_path="bad.py", source_text="def broken(:\n", added_lines=["def broken(:"], max_mutants=5)
    assert bad_plan.mutants == [] and bad_plan.excluded_invalid == 1


def _judge(payload: dict | None = None, *, error: Exception | None = None):
    class _Backend:
        def complete(self, *, system: str, user: str) -> str:
            if error is not None:
                raise error
            return json.dumps(payload)

    return _Backend()


_CFG = LLMConfig(base_url="http://localhost:11434/v1", api_key="ollama", model="judge-m")


def test_g4_judge_error_fails_closed(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "t")
    res = check_spec_alignment(task_dir=tdir, backend=_judge(error=ConnectionError("down")), config=_CFG)
    assert res.passed is False
    assert res.detail.startswith("fail_closed")
    assert res.metrics["llm_judged"] is False
    assert res.metrics["judge_model"] == "judge-m"


def test_g4_judge_aligned_but_listing_issues_fails(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "t")
    payload = {
        "aligned": True,
        "unmapped_requirements": [],
        "under_specified_assertions": ["test_new_flag asserts an exact message"],
        "reason": "mostly fine",
    }
    res = check_spec_alignment(task_dir=tdir, backend=_judge(payload), config=_CFG)
    assert res.passed is False


def test_g4_judge_pass_records_model_and_prompt(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "t")
    payload = {"aligned": True, "unmapped_requirements": [], "under_specified_assertions": [], "reason": "ok"}
    res = check_spec_alignment(task_dir=tdir, backend=_judge(payload), config=_CFG)
    assert res.passed is True
    assert res.metrics["llm_judged"] is True
    assert res.metrics["judge_model"] == "judge-m"
    assert res.metrics["prompt_version"] == "g4-align-v2"


def test_g4_counts_test_methods_in_classes(tmp_path: Path) -> None:
    tdir = _make_sample_task(tmp_path / "t")
    (tdir / "tests" / "test_feature.py").write_text(
        "class TestFlag:\n    def test_a(self):\n        assert True\n\n    def helper(self):\n        pass\n"
    )
    res = check_spec_alignment(task_dir=tdir)
    assert res.passed is True
    assert res.metrics["tests"] == 1


def test_judge_config_falls_back_to_author_and_can_be_overridden(monkeypatch) -> None:
    for var in ("JUDGE_MODEL", "JUDGE_BASE_URL", "JUDGE_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("MODEL_NAME", "author-m")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://author.example.com/v1")
    fallback = LLMConfig.judge_from_env()
    assert (fallback.model, fallback.base_url, fallback.temperature) == ("author-m", "http://author.example.com/v1", 0.0)

    monkeypatch.setenv("JUDGE_MODEL", "judge-m")
    monkeypatch.setenv("JUDGE_BASE_URL", "http://judge.example.com/v1")
    monkeypatch.setenv("JUDGE_API_KEY", "judge-key")
    judge = LLMConfig.judge_from_env()
    assert (judge.model, judge.base_url, judge.api_key) == ("judge-m", "http://judge.example.com/v1", "judge-key")
