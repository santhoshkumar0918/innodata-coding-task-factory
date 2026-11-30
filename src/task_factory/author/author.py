"""Stage 5: Spec-first authoring loop (instruction -> tests -> worktree patch)."""

from __future__ import annotations

import ast
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

from task_factory.llm.client import ChatBackend, LLMCallRecord, LLMConfig, generate_structured
from task_factory.propose.proposer import FeatureProposal

AUTHOR_PROMPT_VERSION = "author-v1"


class SpecOutput(BaseModel):
    """Generated instruction.md specification."""

    instruction_md: str = Field(min_length=50)


class FeatureTestsOutput(BaseModel):
    """Generated pytest feature tests derived strictly from instruction.md."""

    test_code: str = Field(min_length=30)


class FileEdit(BaseModel):
    """Exact search/replace edit against a file in the repository."""

    path: str
    search: str
    replace: str


class ReferenceEditsOutput(BaseModel):
    """Structured edits implementing the feature against base_commit."""

    edits: list[FileEdit] = Field(min_length=1)


@dataclass(frozen=True)
class AuthoredTask:
    """Complete authored artifacts ready for Harbor packaging."""

    proposal: FeatureProposal
    instruction_md: str
    feature_test_code: str
    fail_to_pass: list[str]
    patch_diff: str


def extract_test_nodeids(test_code: str, filename: str = "test_feature.py") -> list[str]:
    """Extract `test_*` function names from pytest source via AST."""
    tree = ast.parse(test_code, filename=filename)
    names = [
        f"{filename}::{node.name}"
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]
    if not names:
        raise ValueError("Generated test_code contains no top-level test_* functions.")
    return names


def generate_diff_in_worktree(
    *,
    repo_path: Path,
    base_commit: str,
    edits: list[FileEdit],
) -> str:
    """Apply `edits` in an isolated temporary git worktree and return `git diff`."""
    wt_parent = Path(tempfile.mkdtemp(prefix="tf_wt_"))
    wt_dir = wt_parent / "wt"
    try:
        add_proc = subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "add", "--detach", str(wt_dir), base_commit],
            capture_output=True,
            text=True,
            check=False,
        )
        if add_proc.returncode != 0:
            raise RuntimeError(f"git worktree add failed: {add_proc.stderr.strip()}")

        for edit in edits:
            rel = Path(edit.path)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Unsafe edit path: {edit.path!r}")
            target = wt_dir / rel
            if not target.exists():
                raise FileNotFoundError(f"Target file not found at base_commit: {edit.path}")
            content = target.read_text(encoding="utf-8")
            if edit.search not in content:
                raise ValueError(f"Search block not found in {edit.path}")
            target.write_text(content.replace(edit.search, edit.replace, 1), encoding="utf-8")

        diff_proc = subprocess.run(
            ["git", "-C", str(wt_dir), "diff"],
            capture_output=True,
            text=True,
            check=False,
        )
        if diff_proc.returncode != 0 or not diff_proc.stdout.strip():
            raise RuntimeError("Generated edits produced an empty git diff.")
        return diff_proc.stdout
    finally:
        subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "remove", "--force", str(wt_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        shutil.rmtree(wt_parent, ignore_errors=True)


def author_task_spec_first(
    *,
    proposal: FeatureProposal,
    repo_path: Path,
    base_commit: str,
    backend: ChatBackend,
    config: LLMConfig,
    on_record: Callable[[LLMCallRecord], None] | None = None,
) -> AuthoredTask:
    """Run the 3-step spec-first authoring flow: spec -> tests -> reference diff."""
    # Step 5a: Spec (instruction.md)
    spec = generate_structured(
        backend=backend,
        config=config,
        system=(
            "Write a clear, self-contained feature specification (instruction.md) for /app. "
            "Include numbered requirements (1., 2., ...), exact public API names, and error cases. "
            "Do NOT include implementation code or test names. "
            'Return ONLY JSON with exact top-level key "instruction_md" (string).'
        ),
        user=(
            f"Title: {proposal.title}\n"
            f"Summary: {proposal.summary}\n"
            f"Target files: {', '.join(proposal.target_files)}\n"
            f"New public symbols: {', '.join(proposal.new_symbols)}\n"
            f"Requirements:\n" + "\n".join(f"- {r}" for r in proposal.requirements)
        ),
        schema=SpecOutput,
        prompt_version=f"{AUTHOR_PROMPT_VERSION}:spec",
        on_record=on_record,
    )

    # Step 5b: Feature tests from spec ONLY
    tests = generate_structured(
        backend=backend,
        config=config,
        system=(
            "Write standalone pytest tests (test_feature.py) derived strictly from instruction.md. "
            "Cover every numbered requirement and at least one error/validation path. "
            "No network calls. "
            'Return ONLY JSON with exact top-level key "test_code" (string).'
        ),
        user=f"Specification:\n\n{spec.instruction_md}",
        schema=FeatureTestsOutput,
        prompt_version=f"{AUTHOR_PROMPT_VERSION}:tests",
        on_record=on_record,
    )
    fail_to_pass = extract_test_nodeids(tests.test_code)

    # Step 5c: Reference edits against base_commit
    file_contexts: list[str] = []
    for rel_path in proposal.target_files:
        p = repo_path / rel_path
        if p.exists():
            text = p.read_text(encoding="utf-8", errors="ignore")
            lines = text.splitlines()
            # Include full file if <= 800 lines; otherwise include head + relevant class/def slices
            if len(lines) <= 800:
                file_contexts.append(f"=== {rel_path} ===\n" + "\n".join(lines))
            else:
                snippets = [f"=== {rel_path} (lines 1-120) ===\n" + "\n".join(lines[:120])]
                keywords = [w.lower() for w in proposal.summary.split() if len(w) > 4][:6]
                for idx, line in enumerate(lines):
                    if line.lstrip().startswith(("class ", "def ")) and any(
                        kw in line.lower() for kw in keywords
                    ):
                        start = max(0, idx - 5)
                        end = min(len(lines), idx + 80)
                        snippets.append(
                            f"=== {rel_path} (lines {start + 1}-{end}) ===\n"
                            + "\n".join(lines[start:end])
                        )
                        if len(snippets) >= 6:
                            break
                file_contexts.extend(snippets)

    edits_out = generate_structured(
        backend=backend,
        config=config,
        system=(
            "Implement the feature specified in instruction.md using exact search/replace edits. "
            'Return ONLY JSON with key "edits": list of {"path": str, "search": str, "replace": str}. '
            "Each `search` must match exact existing lines from the provided source context."
        ),
        user=(
            f"Specification:\n{spec.instruction_md}\n\n"
            f"Source context:\n" + "\n\n".join(file_contexts)
        ),
        schema=ReferenceEditsOutput,
        prompt_version=f"{AUTHOR_PROMPT_VERSION}:patch",
        on_record=on_record,
    )
    patch_diff = generate_diff_in_worktree(
        repo_path=repo_path,
        base_commit=base_commit,
        edits=edits_out.edits,
    )

    return AuthoredTask(
        proposal=proposal,
        instruction_md=spec.instruction_md,
        feature_test_code=tests.test_code,
        fail_to_pass=fail_to_pass,
        patch_diff=patch_diff,
    )
