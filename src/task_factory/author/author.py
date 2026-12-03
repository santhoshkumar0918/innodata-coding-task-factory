"""Stage 5: Spec-first authoring loop (instruction -> tests -> worktree patch)."""

from __future__ import annotations

import ast
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field, field_validator

from task_factory.llm.client import ChatBackend, LLMCallRecord, LLMConfig, generate_structured
from task_factory.propose.proposer import FeatureProposal

AUTHOR_PROMPT_VERSION = "author-v1"


class SpecOutput(BaseModel):
    """Generated instruction.md specification."""

    instruction_md: str = Field(min_length=50)


class FeatureTestsOutput(BaseModel):
    """Generated pytest feature tests derived strictly from instruction.md."""

    test_code: str = Field(min_length=30)

    @field_validator("test_code")
    @classmethod
    def _validate_python_syntax(cls, v: str) -> str:
        ast.parse(v)
        return v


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
    """Extract `test_*` function/method node IDs from pytest source via AST."""
    tree = ast.parse(test_code, filename=filename)
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            names.append(f"{filename}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                    names.append(f"{filename}::{node.name}::{item.name}")
    if not names:
        raise ValueError("Generated test_code contains no top-level test_* functions.")
    return names


def _apply_search_replace(content: str, search: str, replace: str, path: str) -> str:
    """Apply exact search/replace, falling back to unique stripped-line match."""
    if search in content:
        return content.replace(search, replace, 1)

    search_lines = search.splitlines()
    content_lines = content.splitlines()
    if not search_lines:
        raise ValueError(f"Empty search block in {path}")

    stripped_search = [ln.strip() for ln in search_lines]
    n = len(search_lines)
    matches: list[int] = []
    for i in range(len(content_lines) - n + 1):
        if [ln.strip() for ln in content_lines[i : i + n]] == stripped_search:
            matches.append(i)

    if len(matches) == 1:
        idx = matches[0]
        # Detect common leading indentation offset if LLM unindented the block.
        orig_indent = len(content_lines[idx]) - len(content_lines[idx].lstrip())
        search_indent = len(search_lines[0]) - len(search_lines[0].lstrip())
        delta = orig_indent - search_indent
        rep_lines = replace.splitlines()
        if delta > 0:
            pad = " " * delta
            rep_lines = [pad + ln if ln.strip() else ln for ln in rep_lines]
        new_lines = content_lines[:idx] + rep_lines + content_lines[idx + n :]
        trailing = "\n" if content.endswith("\n") else ""
        return "\n".join(new_lines) + trailing

    preview = search.strip().splitlines()[0][:80] if search.strip() else ""
    raise ValueError(f"Search block not found in {path} (starts with: {preview!r})")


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
            if edit.search == edit.replace:
                continue
            rel = Path(edit.path)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Unsafe edit path: {edit.path!r}")
            target = wt_dir / rel
            if not target.exists():
                raise FileNotFoundError(f"Target file not found at base_commit: {edit.path}")
            content = target.read_text(encoding="utf-8")
            updated = _apply_search_replace(content, edit.search, edit.replace, edit.path)
            target.write_text(updated, encoding="utf-8")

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


def _extract_relevant_context(
    rel_path: str, text: str, proposal: FeatureProposal, max_chars: int = 28000
) -> str:
    """Return compact file or matching class/method slices capped at `max_chars`."""
    lines = text.splitlines()
    if len(text) <= max_chars:
        return f"=== {rel_path} ===\n" + text

    head_end = min(60, len(lines))
    snippets = [f"=== {rel_path} (lines 1-{head_end}) ===\n" + "\n".join(lines[:head_end])]
    blob = f"{proposal.title} {proposal.summary} {' '.join(proposal.requirements)} {' '.join(proposal.new_symbols)}".lower()
    keywords = {
        w.strip(".,:;()`'\"")
        for w in blob.split()
        if len(w.strip(".,:;()`'\"")) >= 4
    }
    used_ranges: list[tuple[int, int]] = [(0, head_end)]

    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith(("class ", "def ")):
            continue
        lower_line = stripped.lower()
        is_init = stripped.startswith("def __init__(")
        is_key_entry = stripped.startswith("class ") or is_init
        kw_match = any(kw in lower_line for kw in keywords)
        if is_key_entry or kw_match:
            start = max(0, idx - 2)
            span = 80 if kw_match else (45 if is_init else 35)
            end = min(len(lines), idx + span)
            if any(s <= start <= e for s, e in used_ranges):
                continue
            used_ranges.append((start, end))
            snippets.append(
                f"=== {rel_path} (lines {start + 1}-{end}) ===\n"
                + "\n".join(lines[start:end])
            )
            if len("\n\n".join(snippets)) >= max_chars or len(snippets) >= 20:
                break

    tail_start = max(head_end, len(lines) - 60)
    if not any(s <= tail_start <= e for s, e in used_ranges):
        snippets.append(
            f"=== {rel_path} (lines {tail_start + 1}-{len(lines)}) ===\n"
            + "\n".join(lines[tail_start:])
        )
    return "\n\n".join(snippets)[:max_chars]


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
    api_hints: list[str] = []
    for rel_path in proposal.target_files:
        p = repo_path / rel_path
        if p.exists():
            file_lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(file_lines):
                s = line.strip()
                if s.startswith(("class ", "def __init__")):
                    sig = s
                    if s.startswith("def __init__") and ")" not in s:
                        sig = " ".join(x.strip() for x in file_lines[idx : idx + 8])
                    api_hints.append(f"{rel_path}: {sig[:200]}")
                    if len(api_hints) >= 20:
                        break

    spec = generate_structured(
        backend=backend,
        config=config,
        system=(
            "Write a clear, self-contained feature specification (instruction.md) for /app. "
            "Include numbered requirements (1., 2., ...), exact public API names matching existing signatures, and error cases. "
            "Do NOT include implementation code or test names. "
            'Return ONLY JSON with exact top-level key "instruction_md" (string).'
        ),
        user=(
            f"Title: {proposal.title}\n"
            f"Summary: {proposal.summary}\n"
            f"Target files: {', '.join(proposal.target_files)}\n"
            f"Existing class/init signatures:\n" + "\n".join(api_hints) + "\n"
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
            "Write 6 to 10 concise, standalone top-level pytest `def test_*` functions (test_feature.py) derived strictly from instruction.md. "
            "Every single test MUST test the NEW feature so it fails on the unmodified repository (do NOT write tests that pass on existing behavior alone), "
            "covering each numbered requirement and at least one error/validation path. "
            "Use valid existing Click APIs (e.g., pass a real click.Command('cli') to click.Context, never Context(None); use raw strings r'...' for regexes). "
            "No network calls. "
            'Return ONLY JSON with exact top-level key "test_code" (string).'
        ),
        user=(
            f"Specification:\n\n{spec.instruction_md}\n\n"
            f"Existing class/init signatures:\n" + "\n".join(api_hints)
        ),
        schema=FeatureTestsOutput,
        prompt_version=f"{AUTHOR_PROMPT_VERSION}:tests",
        on_record=on_record,
    )
    fail_to_pass = extract_test_nodeids(tests.test_code)

    # Step 5c: Reference edits against base_commit (normalize target_files & retry on patch error)
    resolved_files: list[str] = []
    for rel_path in proposal.target_files:
        if (repo_path / rel_path).exists():
            resolved_files.append(rel_path)
        elif (repo_path / "src" / "click" / f"{rel_path.removesuffix('.py')}.py").exists():
            resolved_files.append(f"src/click/{rel_path.removesuffix('.py')}.py")
    if not resolved_files and (repo_path / "src" / "click" / "core.py").exists():
        resolved_files = ["src/click/core.py"]

    file_contexts: list[str] = []
    for rel_path in resolved_files:
        text = (repo_path / rel_path).read_text(encoding="utf-8", errors="ignore")
        file_contexts.append(_extract_relevant_context(rel_path, text, proposal))

    patch_user = (
        f"Specification:\n{spec.instruction_md}\n\n"
        f"Allowed target files: {', '.join(resolved_files)}\n"
        f"Source context:\n" + "\n\n".join(file_contexts)
    )
    last_patch_err: Exception | None = None
    patch_diff = ""
    for _ in range(3):
        edits_out = generate_structured(
            backend=backend,
            config=config,
            system=(
                "Implement the feature specified in instruction.md using exact search/replace edits "
                "on the existing Python source files listed under Allowed target files (never edit instruction.md or tests). "
                "Use ONLY Python standard library (never import uninstalled third-party packages like orjson, rich, yaml). "
                'Return ONLY JSON with key "edits": list of {"path": str, "search": str, "replace": str}. '
                "Each `search` must match exact existing lines from the provided source context."
            ),
            user=patch_user,
            schema=ReferenceEditsOutput,
            prompt_version=f"{AUTHOR_PROMPT_VERSION}:patch",
            on_record=on_record,
        )
        try:
            patch_diff = generate_diff_in_worktree(
                repo_path=repo_path,
                base_commit=base_commit,
                edits=edits_out.edits,
            )
            break
        except Exception as exc:
            last_patch_err = exc
            patch_user = f"{patch_user}\n\nPrevious edit failed ({exc}). Use exact file paths and exact `search` text."
    else:
        raise RuntimeError(f"Reference patch failed: {last_patch_err}")

    return AuthoredTask(
        proposal=proposal,
        instruction_md=spec.instruction_md,
        feature_test_code=tests.test_code,
        fail_to_pass=fail_to_pass,
        patch_diff=patch_diff,
    )


def regenerate_patch_from_feedback(
    *,
    proposal: FeatureProposal,
    instruction_md: str,
    feature_test_code: str,
    previous_diff: str,
    failure_log: str,
    repo_path: Path,
    base_commit: str,
    backend: ChatBackend,
    config: LLMConfig,
    on_record: Callable[[LLMCallRecord], None] | None = None,
) -> str:
    """Regenerate reference patch using failing Docker oracle test output."""
    resolved_files: list[str] = []
    for rel_path in proposal.target_files:
        if (repo_path / rel_path).exists():
            resolved_files.append(rel_path)
        elif (repo_path / "src" / "click" / f"{rel_path.removesuffix('.py')}.py").exists():
            resolved_files.append(f"src/click/{rel_path.removesuffix('.py')}.py")
    if not resolved_files and (repo_path / "src" / "click" / "core.py").exists():
        resolved_files = ["src/click/core.py"]

    file_contexts: list[str] = []
    for rel_path in resolved_files:
        text = (repo_path / rel_path).read_text(encoding="utf-8", errors="ignore")
        file_contexts.append(_extract_relevant_context(rel_path, text, proposal))

    log_excerpt = (
        failure_log
        if len(failure_log) <= 4500
        else f"{failure_log[:2000]}\n... [truncated] ...\n{failure_log[-2500:]}"
    )
    patch_user = (
        f"Specification:\n{instruction_md[:3500]}\n\n"
        f"Feature tests:\n{feature_test_code[:3500]}\n\n"
        f"Previous diff (for reference of what failed):\n{previous_diff[:2500]}\n\n"
        f"Oracle test failures:\n{log_excerpt}\n\n"
        f"Allowed target files: {', '.join(resolved_files)}\n"
        f"Original unmodified Source context (your `search` MUST match these exact lines):\n"
        + "\n\n".join(file_contexts)[:24000]
    )
    last_err: Exception | None = None
    for _ in range(3):
        edits_out = generate_structured(
            backend=backend,
            config=config,
            system=(
                "Fix the reference implementation so all feature tests AND existing regression tests pass. "
                "Only edit existing Python files under Allowed target files, using ONLY Python stdlib. "
                "IMPORTANT: `search` MUST match the exact ORIGINAL lines in Source context (not Previous diff). "
                'Return ONLY JSON with key "edits": list of {"path": str, "search": str, "replace": str}.'
            ),
            user=patch_user,
            schema=ReferenceEditsOutput,
            prompt_version=f"{AUTHOR_PROMPT_VERSION}:patch_fix",
            on_record=on_record,
        )
        try:
            return generate_diff_in_worktree(
                repo_path=repo_path,
                base_commit=base_commit,
                edits=edits_out.edits,
            )
        except Exception as exc:
            last_err = exc
            patch_user = f"{patch_user}\n\nPrevious edit failed ({exc}). Match exact lines from Original Source context."
    raise RuntimeError(f"Patch retry failed: {last_err}")
