"""Gates G8b (solvability) and G8c (alternative-solution / over-specification check)."""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import BaseModel, Field

from task_factory.author.author import FileEdit, ReferenceEditsOutput, _extract_relevant_context
from task_factory.llm.client import ChatBackend, LLMConfig, OpenAIChatBackend, generate_structured, model_family
from task_factory.propose.proposer import FeatureProposal
from task_factory.report.evidence import GateRecord

SOLVABILITY_PROMPT_VERSION = "g8b-solve-v1"
ALT_SOLUTION_PROMPT_VERSION = "g8c-alt-v1"


class AltSolutionEditsOutput(BaseModel):
    """Alternative, structurally different edits derived from instruction.md only."""

    primary_approach: str = Field(min_length=10)
    alternative_approach: str = Field(min_length=10)
    edits: list[FileEdit] = Field(min_length=1)


@dataclass(frozen=True)
class DockerTestOutcome:
    """Result of applying edits and running p2p + f2p tests inside Docker."""

    patch_applied: bool
    changed_lines: int
    p2p_exit: int | None
    f2p_exit: int | None
    passed_all: bool
    failing_tests: list[dict[str, str]]
    error: str | None = None


def _select_source_files_from_instruction(instruction_md: str, candidates: list[str]) -> list[str]:
    """Pick repo source files relevant to `instruction_md` without touching tests/solution."""
    lower = instruction_md.lower()
    picked = [p for p in candidates if Path(p).name in lower or Path(p).stem in lower or p in lower]
    if not picked:
        picked = [p for p in candidates if p.endswith(("core.py", "termui.py", "formatting.py", "types.py"))]
    return (picked or candidates)[:4]


def _load_repo_context_from_image(
    *,
    tag: str,
    instruction_md: str,
    docker_bin: str = "docker",
    timeout_sec: int = 120,
) -> dict[str, str]:
    """Read target source files from `/app` inside the base Docker image."""
    list_proc = subprocess.run(
        [
            docker_bin,
            "run",
            "--rm",
            tag,
            "python3",
            "-c",
            "import json; from pathlib import Path; "
            "files = sorted(str(p.relative_to('/app')) for p in Path('/app/src').rglob('*.py') "
            "if p.name != '__init__.py') if Path('/app/src').exists() else []; "
            "print(json.dumps(files))",
        ],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if list_proc.returncode != 0:
        return {}
    try:
        candidates = json.loads(list_proc.stdout.strip() or "[]")
    except json.JSONDecodeError:
        candidates = []
    chosen = _select_source_files_from_instruction(instruction_md, candidates)
    if not chosen:
        return {}

    read_proc = subprocess.run(
        [
            docker_bin,
            "run",
            "--rm",
            tag,
            "python3",
            "-c",
            "import json, sys; from pathlib import Path; "
            "out = {}; "
            "[out.__setitem__(p, (Path('/app') / p).read_text(encoding='utf-8', errors='ignore')) "
            "for p in json.loads(sys.argv[1]) if (Path('/app') / p).exists()]; "
            "print(json.dumps(out))",
            json.dumps(chosen),
        ],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if read_proc.returncode != 0:
        return {}
    try:
        return dict(json.loads(read_proc.stdout.strip() or "{}"))
    except json.JSONDecodeError:
        return {}


def _build_docker_image(task_dir: Path, tag: str, docker_bin: str = "docker", timeout_sec: int = 300) -> str | None:
    proc = subprocess.run(
        [docker_bin, "build", "-q", "-t", tag, str(task_dir / "environment")],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        return proc.stderr.strip() or f"docker build exited {proc.returncode}"
    return None


def _parse_failing_tests_xml(xml_text: str) -> list[dict[str, str]]:
    if not xml_text.strip():
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    out: list[dict[str, str]] = []
    for tc in root.iter("testcase"):
        for tag in ("failure", "error"):
            elem = tc.find(tag)
            if elem is not None:
                name = tc.attrib.get("name", "unknown")
                msg = (elem.attrib.get("message") or elem.text or "").strip().splitlines()[0][:240]
                out.append({"test": name, "reason": msg})
    return out


def apply_edits_and_run_tests_in_docker(
    *,
    tag: str,
    task_dir: Path,
    edits: list[FileEdit],
    docker_bin: str = "docker",
    timeout_sec: int = 240,
) -> DockerTestOutcome:
    """Apply LLM edits inside a fresh container and execute hidden p2p + f2p suites."""
    inner = """
import json, subprocess, sys
from pathlib import Path

edits = json.loads(sys.argv[1])

def apply_one(content, search, replace_txt):
    if search in content:
        return content.replace(search, replace_txt, 1)
    s_lines = search.splitlines()
    c_lines = content.splitlines()
    stripped_s = [l.strip() for l in s_lines]
    n = len(s_lines)
    if n == 0:
        raise ValueError("empty search block")
    matches = [i for i in range(len(c_lines) - n + 1) if [l.strip() for l in c_lines[i:i+n]] == stripped_s]
    if len(matches) != 1:
        raise ValueError(f"search block not found cleanly (matches={len(matches)})")
    idx = matches[0]
    orig_indent = len(c_lines[idx]) - len(c_lines[idx].lstrip())
    search_indent = len(s_lines[0]) - len(s_lines[0].lstrip())
    delta = orig_indent - search_indent
    r_lines = replace_txt.splitlines()
    if delta > 0:
        pad = " " * delta
        r_lines = [pad + ln if ln.strip() else ln for ln in r_lines]
    new_lines = c_lines[:idx] + r_lines + c_lines[idx + n:]
    trailing = "\\n" if content.endswith("\\n") else ""
    return "\\n".join(new_lines) + trailing

changed_lines = 0
try:
    for ed in edits:
        if ed["search"] == ed["replace"]:
            continue
        rel = Path(ed["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"unsafe path: {rel}")
        target = Path("/app") / rel
        if not target.exists():
            raise ValueError(f"missing target file: {rel}")
        old_text = target.read_text(encoding="utf-8")
        new_text = apply_one(old_text, ed["search"], ed["replace"])
        old_set = old_text.splitlines()
        new_set = new_text.splitlines()
        changed_lines += abs(len(new_set) - len(old_set)) + sum(1 for l in ed["replace"].splitlines() if l.strip())
        target.write_text(new_text, encoding="utf-8")
except Exception as exc:
    print("DOCKER_SOLV_OUT=" + json.dumps({"patch_applied": False, "error": str(exc), "changed_lines": 0}))
    sys.exit(0)

p2p = subprocess.run(["pytest", "-p", "no:cacheprovider", "-q", "/app/tests"], cwd="/app", capture_output=True, text=True)
f2p = subprocess.run(
    ["pytest", "-p", "no:cacheprovider", "-v", "--junitxml=/tmp/solv_junit.xml", "/tests/test_feature.py"],
    cwd="/app",
    capture_output=True,
    text=True,
)
xml_path = Path("/tmp/solv_junit.xml")
xml_text = xml_path.read_text(encoding="utf-8", errors="ignore") if xml_path.exists() else ""
print("DOCKER_SOLV_OUT=" + json.dumps({
    "patch_applied": True,
    "changed_lines": changed_lines,
    "p2p_exit": p2p.returncode,
    "f2p_exit": f2p.returncode,
    "junit_xml": xml_text,
    "p2p_tail": p2p.stdout[-400:],
}))
"""
    payload = [ed.model_dump() for ed in edits]
    proc = subprocess.run(
        [
            docker_bin,
            "run",
            "--rm",
            "-v",
            f"{(task_dir / 'tests').resolve()}:/tests:ro",
            tag,
            "python3",
            "-c",
            inner,
            json.dumps(payload),
        ],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    m = re.search(r"DOCKER_SOLV_OUT=(\{.*\})", proc.stdout)
    if proc.returncode != 0 or not m:
        return DockerTestOutcome(
            patch_applied=False,
            changed_lines=0,
            p2p_exit=None,
            f2p_exit=None,
            passed_all=False,
            failing_tests=[],
            error=proc.stderr.strip() or f"docker run failed ({proc.returncode})",
        )
    data = json.loads(m.group(1))
    if not data.get("patch_applied"):
        return DockerTestOutcome(
            patch_applied=False,
            changed_lines=0,
            p2p_exit=None,
            f2p_exit=None,
            passed_all=False,
            failing_tests=[],
            error=str(data.get("error") or "patch failed"),
        )
    p2p_exit = int(data["p2p_exit"])
    f2p_exit = int(data["f2p_exit"])
    failing = _parse_failing_tests_xml(str(data.get("junit_xml", "")))
    if p2p_exit != 0 and not failing:
        failing = [{"test": "pass_to_pass", "reason": f"regression exited {p2p_exit}: {data.get('p2p_tail', '')}"}]
    return DockerTestOutcome(
        patch_applied=True,
        changed_lines=int(data["changed_lines"]),
        p2p_exit=p2p_exit,
        f2p_exit=f2p_exit,
        passed_all=(p2p_exit == 0 and f2p_exit == 0),
        failing_tests=failing,
    )


def _format_source_context(source_map: dict[str, str], instruction_md: str = "") -> str:
    if not instruction_md:
        return "\n\n".join(f"=== {path} ===\n{text[:24000]}" for path, text in source_map.items())
    # Extract symbol hints and requirements from instruction.md for AST-targeted slicing.
    syms = list(dict.fromkeys(re.findall(r"`([A-Za-z_][A-Za-z0-9_.]*)`", instruction_md)))[:8] or ["Command"]
    reqs = [ln.strip() for ln in instruction_md.splitlines() if ln.strip()[:2].isdigit()][:6]
    while len(reqs) < 2:
        reqs.append(instruction_md.strip()[:120] or "Implement specified behavior")
    dummy_prop = FeatureProposal(
        task_slug="solver-target",
        title="Solver Context",
        bucket="new_rule",
        summary=instruction_md[:400] or "Feature implementation",
        target_files=list(source_map.keys()),
        new_symbols=syms,
        requirements=reqs,
    )
    return "\n\n".join(
        _extract_relevant_context(path, text, dummy_prop, max_chars=24000, extra_query=instruction_md)
        for path, text in source_map.items()
    )


def check_solvability_gate(
    *,
    task_dir: Path,
    k: int = 3,
    strict: bool = False,
    trivial_max_lines: int = 6,
    backend: ChatBackend | None = None,
    config: LLMConfig | None = None,
    docker_bin: str = "docker",
    timeout_sec: int = 300,
) -> GateRecord:
    """G8b: Run an independent LLM solver K times from `instruction.md` only and verify against hidden tests."""
    inst_path = task_dir / "instruction.md"
    if not inst_path.exists():
        return GateRecord(gate="G8b_solvability", passed=False, detail="Missing instruction.md")
    instruction_md = inst_path.read_text(encoding="utf-8")

    solver_cfg = config or LLMConfig.for_role("solver")
    solver_backend = backend or OpenAIChatBackend(solver_cfg)
    author_model = LLMConfig.for_role("author").model
    independent = model_family(solver_cfg.model) != model_family(author_model)
    if not independent:
        print(
            f"[G8b] WARNING: solver model {solver_cfg.model!r} (family={model_family(solver_cfg.model)}) "
            f"matches author model {author_model!r}; set SOLVER_MODEL to a different family.",
            flush=True,
        )

    tag = f"tf-solv-{task_dir.name.lower()}"
    build_err = _build_docker_image(task_dir, tag, docker_bin=docker_bin, timeout_sec=timeout_sec)
    if build_err:
        return GateRecord(gate="G8b_solvability", passed=False, detail=f"Docker build failed: {build_err}")

    source_map = _load_repo_context_from_image(tag=tag, instruction_md=instruction_md, docker_bin=docker_bin)
    if not source_map:
        return GateRecord(gate="G8b_solvability", passed=False, detail="Could not load repository source files")

    context_blob = _format_source_context(source_map, instruction_md=instruction_md)
    attempts: list[dict[str, object]] = []
    passed_count = 0
    passing_diff_lines: list[int] = []

    for attempt_idx in range(1, k + 1):
        print(f"[G8b] Attempt {attempt_idx}/{k} via {solver_cfg.model}...", flush=True)
        attempt_cfg = replace(
            solver_cfg,
            temperature=max(solver_cfg.temperature, 0.3),
            seed=solver_cfg.seed + attempt_idx,
        )
        try:
            edits_out = generate_structured(
                backend=solver_backend,
                config=attempt_cfg,
                system=(
                    "You are an independent solver implementing a requested feature cleanly from `instruction.md`. "
                    "Edit ONLY existing Python files in Allowed target files using exact search/replace blocks. "
                    "Use stdlib only. Return ONLY JSON with key \"edits\": [{\"path\", \"search\", \"replace\"}]."
                ),
                user=(
                    f"Attempt {attempt_idx}/{k}\n"
                    f"Specification:\n{instruction_md}\n\n"
                    f"Allowed target files: {', '.join(source_map.keys())}\n"
                    f"Source context:\n{context_blob}"
                ),
                schema=ReferenceEditsOutput,
                prompt_version=f"{SOLVABILITY_PROMPT_VERSION}:a{attempt_idx}",
            )
            outcome = apply_edits_and_run_tests_in_docker(
                tag=tag,
                task_dir=task_dir,
                edits=edits_out.edits,
                docker_bin=docker_bin,
            )
            if outcome.passed_all:
                passed_count += 1
                passing_diff_lines.append(outcome.changed_lines)
            attempts.append(
                {
                    "attempt": attempt_idx,
                    "passed": outcome.passed_all,
                    "patch_applied": outcome.patch_applied,
                    "changed_lines": outcome.changed_lines,
                    "p2p_exit": outcome.p2p_exit,
                    "f2p_exit": outcome.f2p_exit,
                    "error": outcome.error,
                    "failing_count": len(outcome.failing_tests),
                }
            )
        except Exception as exc:
            attempts.append({"attempt": attempt_idx, "passed": False, "error": str(exc)})

    pass_rate = round(passed_count / max(1, k), 4)
    avg_lines = round(sum(passing_diff_lines) / len(passing_diff_lines), 1) if passing_diff_lines else 0.0
    if passed_count == 0:
        flag = "unsolvable"
    elif passed_count == k and avg_lines <= trivial_max_lines:
        flag = "trivial"
    else:
        flag = "balanced"

    is_flagged = flag in {"unsolvable", "trivial"}
    passed = True if not strict else (not is_flagged)
    warn_prefix = "WARNING: " if (is_flagged and not strict) else ""
    base_url_info = _read_toml_repo_url(task_dir)
    return GateRecord(
        gate="G8b_solvability",
        passed=passed,
        detail=f"{warn_prefix}{flag}: solved {passed_count}/{k} (rate={pass_rate}, avg_lines={avg_lines})",
        metrics={
            "pass_rate": pass_rate,
            "passed_count": passed_count,
            "k": k,
            "flag": flag,
            "avg_changed_lines": avg_lines,
            "attempts": attempts,
            "solver_model": solver_cfg.model,
            "author_model": author_model,
            "solver_independent_of_author": independent,
            "strict": strict,
            "repository": base_url_info,
        },
    )


def _read_toml_repo_url(task_dir: Path) -> str:
    toml_path = task_dir / "task.toml"
    if not toml_path.exists():
        return ""
    return str(tomllib.loads(toml_path.read_text(encoding="utf-8")).get("metadata", {}).get("repository", ""))


def check_alternative_solution_gate(
    *,
    task_dir: Path,
    strict: bool = False,
    backend: ChatBackend | None = None,
    config: LLMConfig | None = None,
    docker_bin: str = "docker",
    timeout_sec: int = 300,
) -> GateRecord:
    """G8c: Ask LLM for a structurally different implementation from spec only and verify tests accept it."""
    inst_path = task_dir / "instruction.md"
    if not inst_path.exists():
        return GateRecord(gate="G8c_alt_solution", passed=False, detail="Missing instruction.md")
    instruction_md = inst_path.read_text(encoding="utf-8")

    solver_cfg = config or LLMConfig.for_role("solver")
    solver_backend = backend or OpenAIChatBackend(solver_cfg)

    tag = f"tf-solv-{task_dir.name.lower()}"
    build_err = _build_docker_image(task_dir, tag, docker_bin=docker_bin, timeout_sec=timeout_sec)
    if build_err:
        return GateRecord(gate="G8c_alt_solution", passed=False, detail=f"Docker build failed: {build_err}")

    source_map = _load_repo_context_from_image(tag=tag, instruction_md=instruction_md, docker_bin=docker_bin)
    if not source_map:
        return GateRecord(gate="G8c_alt_solution", passed=False, detail="Could not load repository source files")

    print(f"[G8c] Testing alternative spec-only implementation via {solver_cfg.model}...", flush=True)
    try:
        alt_out = generate_structured(
            backend=solver_backend,
            config=solver_cfg,
            system=(
                "Design TWO valid, structurally different Python architectures from `instruction.md` ONLY: "
                "first describe `primary_approach` (direct obvious design), then implement `alternative_approach` "
                "(a different decomposition, data flow, or helper mechanism that still satisfies every public requirement in `instruction.md`). "
                "Output exact search/replace `edits` implementing ONLY `alternative_approach` on Allowed target files. "
                'Return ONLY JSON with keys "primary_approach", "alternative_approach", and '
                '"edits": [{"path": "...", "search": "...", "replace": "..."}]. '
                'Every edit object MUST use exact keys "path", "search", and "replace".'
            ),
            user=(
                f"Specification:\n{instruction_md}\n\n"
                f"Allowed target files: {', '.join(source_map.keys())}\n"
                f"Source context:\n{_format_source_context(source_map, instruction_md=instruction_md)}"
            ),
            schema=AltSolutionEditsOutput,
            prompt_version=ALT_SOLUTION_PROMPT_VERSION,
        )
    except Exception as exc:
        passed = not strict
        return GateRecord(
            gate="G8c_alt_solution",
            passed=passed,
            detail=f"Alternative solution generation failed: {exc}",
            metrics={"alt_passed": False, "over_specified_likely": False, "error": str(exc), "model": solver_cfg.model},
        )

    outcome = apply_edits_and_run_tests_in_docker(
        tag=tag,
        task_dir=task_dir,
        edits=alt_out.edits,
        docker_bin=docker_bin,
    )
    if outcome.passed_all:
        return GateRecord(
            gate="G8c_alt_solution",
            passed=True,
            detail=f"alt implementation passed all tests (changed_lines={outcome.changed_lines})",
            metrics={
                "alt_passed": True,
                "over_specified_likely": False,
                "primary_approach": alt_out.primary_approach,
                "alternative_approach": alt_out.alternative_approach,
                "changed_lines": outcome.changed_lines,
                "failing_tests": [],
                "model": solver_cfg.model,
            },
        )

    first_fail = outcome.failing_tests[0] if outcome.failing_tests else {"test": "patch_or_suite", "reason": outcome.error or "failed"}
    reason_summary = f"{first_fail['test']}: {first_fail['reason']}"
    over_spec = outcome.patch_applied
    passed = not strict
    return GateRecord(
        gate="G8c_alt_solution",
        passed=passed,
        detail=f"WARNING: alt solution failed (over-specified tests likely) -> {reason_summary}",
        metrics={
            "alt_passed": False,
            "over_specified_likely": over_spec,
            "primary_approach": alt_out.primary_approach,
            "alternative_approach": alt_out.alternative_approach,
            "failing_tests": outcome.failing_tests,
            "error": outcome.error,
            "model": solver_cfg.model,
        },
    )
