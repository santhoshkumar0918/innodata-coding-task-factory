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


def _replace_block_with_fallback(content: str, search: str, replace: str) -> str:
    """Replace `search` in `content`, falling back to a unique line-trimmed match."""
    if search in content:
        return content.replace(search, replace, 1)

    src_lines = content.splitlines(keepends=True)
    search_lines = [ln.strip() for ln in search.splitlines()]
    if not search_lines:
        raise ValueError("Empty search block")

    matches: list[int] = []
    n = len(search_lines)
    for idx in range(len(src_lines) - n + 1):
        window = [src_lines[idx + j].strip() for j in range(n)]
        if window == search_lines:
            matches.append(idx)

    if len(matches) == 1:
        i = matches[0]
        rep = replace if replace.endswith("\n") else replace + "\n"
        return "".join(src_lines[:i]) + rep + "".join(src_lines[i + n :])

    raise ValueError("Search block not found")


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
            try:
                updated = _replace_block_with_fallback(content, edit.search, edit.replace)
            except ValueError:
                first_line = next(
                    (ln.strip() for ln in edit.search.splitlines() if ln.strip()), ""
                )
                raise ValueError(
                    f"Search block not found in {edit.path} (starts with {first_line[:80]!r})"
                ) from None
            if rel.suffix == ".py":
                try:
                    ast.parse(updated, filename=str(rel))
                except SyntaxError as exc:
                    raise ValueError(f"Invalid Python syntax in {edit.path}: {exc}") from exc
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


_STOPWORDS = frozenset(
    {
        "allow",
        "check",
        "click",
        "default",
        "defaults",
        "during",
        "error",
        "feature",
        "files",
        "from",
        "function",
        "functions",
        "handling",
        "invalid",
        "method",
        "methods",
        "must",
        "raise",
        "raises",
        "return",
        "rule",
        "support",
        "that",
        "this",
        "user",
        "using",
        "value",
        "values",
        "when",
        "with",
    }
)


def _slice_lines(lines: list[str], start_1: int, end_1: int) -> str:
    start_0 = max(0, start_1 - 1)
    end_0 = min(len(lines), end_1)
    return "\n".join(lines[start_0:end_0])


def _extract_relevant_context(
    rel_path: str,
    text: str,
    proposal: FeatureProposal,
    max_chars: int = 16000,
    extra_query: str = "",
) -> str:
    """Return compact file or AST-targeted class/method slices capped at `max_chars`."""
    lines = text.splitlines()
    if len(text) <= max_chars:
        return f"=== {rel_path} ===\n" + text

    try:
        tree = ast.parse(text)
    except SyntaxError:
        return f"=== {rel_path} (lines 1-120) ===\n" + "\n".join(lines[:120])

    # Extract explicit symbol targets (e.g. "core.Group.add_alias" -> "group", "add_alias")
    symbol_tokens: set[str] = set()
    for sym in proposal.new_symbols:
        for part in sym.replace(".", " ").split():
            tok = part.strip().lower()
            if len(tok) >= 3:
                symbol_tokens.add(tok)

    blob = f"{proposal.title} {proposal.summary} {' '.join(proposal.requirements)} {extra_query}".lower()
    query_tokens = {
        w.strip(".,:;()`'\"[]*")
        for w in blob.split()
        if len(w.strip(".,:;()`'\"[]*")) >= 4 and w.strip(".,:;()`'\"[]*") not in _STOPWORDS
    }

    candidates: list[tuple[int, int, int, str]] = []  # (score, start_1, end_1, label)
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            cname = node.name.lower()
            class_score = 10 if cname in symbol_tokens else (4 if cname in query_tokens else 0)
            if node.name.startswith("_") and class_score == 0:
                continue
            class_end = node.end_lineno or node.lineno
            # Find class header up to __init__ or first method
            first_method_line = class_end
            methods: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(item)
                    if item.lineno < first_method_line:
                        first_method_line = item.lineno
            header_end = min(class_end, max(node.lineno, first_method_line - 1))
            if class_score > 0 and header_end >= node.lineno:
                candidates.append(
                    (class_score + 5, node.lineno, header_end, f"class {node.name} header")
                )

            for m in methods:
                mname = m.name.lower()
                if m.name.startswith("_") and m.name != "__init__":
                    m_score = 3 if mname in symbol_tokens else 0
                else:
                    m_score = class_score
                    if m.name == "__init__" and class_score > 0:
                        m_score += 6
                    if mname in symbol_tokens:
                        m_score += 8
                    elif any(tok in mname for tok in query_tokens):
                        m_score += 4
                if m_score > 0:
                    m_end = min(m.end_lineno or (m.lineno + 60), m.lineno + 90)
                    candidates.append((m_score, m.lineno, m_end, f"{node.name}.{m.name}"))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fname = node.name.lower()
            if node.name.startswith("_") and fname not in symbol_tokens:
                continue
            f_score = 8 if fname in symbol_tokens else (4 if any(t in fname for t in query_tokens) else 0)
            if f_score > 0:
                f_end = min(node.end_lineno or (node.lineno + 60), node.lineno + 90)
                candidates.append((f_score, node.lineno, f_end, node.name))

    # Select top-scoring non-overlapping blocks within budget, then sort in file order
    candidates.sort(key=lambda c: (-c[0], c[1]))
    first_top_line = min((n.lineno for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))), default=45)
    header_limit = min(45, max(0, first_top_line - 1))
    chosen: list[tuple[int, int, str]] = []
    budget = max_chars
    if header_limit > 0:
        header_txt = _slice_lines(lines, 1, header_limit)
        if len(header_txt) + 60 < budget:
            chosen.append((1, header_limit, "imports/header"))
            budget -= len(header_txt) + 60

    for _score, start_1, end_1, label in candidates:
        if any(s <= start_1 <= e or s <= end_1 <= e for s, e, _ in chosen):
            continue
        snippet = _slice_lines(lines, start_1, end_1)
        if len(snippet) + 60 > budget:
            continue
        chosen.append((start_1, end_1, label))
        budget -= len(snippet) + 60

    chosen.sort(key=lambda c: c[0])
    parts = [
        f"=== {rel_path} (lines {s}-{e}: {lbl}) ===\n{_slice_lines(lines, s, e)}"
        for s, e, lbl in chosen
    ]
    return "\n\n".join(parts)[:max_chars]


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
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s.startswith(("class ", "def __init__")):
                    api_hints.append(f"{rel_path}: {s}")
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
            "Write 6 to 10 concise, standalone pytest tests (test_feature.py) derived strictly from instruction.md. "
            "test_feature.py runs standalone outside /app/tests (do NOT assume conftest.py fixtures like `runner`; "
            "instantiate CliRunner() directly or define local fixtures). "
            "Use public Click APIs, CliRunner().invoke(..., input=...), or click.termui.visible_prompt_func/builtins.input "
            "rather than nonexistent internal attributes. "
            "Every test MUST fail on the unmodified repository (never catch bare `Exception` when asserting ValueError/KeyError). "
            "No network calls. "
            'Return ONLY JSON with exact top-level key "test_code" (string).'
        ),
        user=f"Specification:\n\n{spec.instruction_md}",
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
        file_contexts.append(
            _extract_relevant_context(
                rel_path, text, proposal, extra_query=spec.instruction_md
            )
        )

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
                "Keep each search/replace block minimal (3-15 lines around the change). "
                "When defining a subclass (e.g. class Sub(Base):), place it AFTER the base class definition in the file. "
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
        file_contexts.append(
            _extract_relevant_context(
                rel_path, text, proposal, extra_query=instruction_md
            )
        )

    patch_user = (
        f"Specification:\n{instruction_md[:3000]}\n\n"
        f"Feature tests:\n{feature_test_code[:2500]}\n\n"
        f"Previous diff (for reference of what failed):\n{previous_diff[:1500]}\n\n"
        f"Oracle test failures:\n{failure_log[-1500:]}\n\n"
        f"Allowed target files: {', '.join(resolved_files)}\n"
        f"Original unmodified Source context (your `search` MUST match these exact lines):\n"
        + "\n\n".join(file_contexts)[:6000]
    )
    last_err: Exception | None = None
    for _ in range(2):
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
