"""Gate G3: Diff-scoped mutation testing executed inside Docker."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from task_factory.report.evidence import GateRecord

_MUTATION_RULES: tuple[tuple[str, str], ...] = (
    (" == ", " != "),
    (" != ", " == "),
    (" is None", " is not None"),
    (" is not None", " is None"),
    (" in ", " not in "),
    (" not in ", " in "),
    ("True", "False"),
    ("False", "True"),
)


@dataclass(frozen=True)
class Mutant:
    """Single-line mutant of a reference diff line."""

    rel_path: str
    line_no: int
    original: str
    mutated: str


def parse_diff_targets(solve_sh_text: str) -> dict[str, list[str]]:
    """Extract {rel_path: [added_line_text, ...]} from solution/solve.sh."""
    targets: dict[str, list[str]] = {}
    current_file: str | None = None

    for line in solve_sh_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            targets.setdefault(current_file, [])
        elif line.startswith("+") and not line.startswith("+++") and current_file:
            body = line[1:]
            stripped = body.strip()
            if stripped and not stripped.startswith(("#", '"""', "'''")):
                targets[current_file].append(body)

    return {k: v for k, v in targets.items() if k.endswith(".py") and v}


def generate_line_mutants(
    *,
    rel_path: str,
    source_text: str,
    added_lines: list[str],
    max_mutants: int = 15,
) -> list[Mutant]:
    """Generate deterministic mutants strictly on lines introduced by the patch."""
    added_set = set(added_lines)
    mutants: list[Mutant] = []
    lines = source_text.splitlines()

    for idx, line in enumerate(lines):
        if line not in added_set:
            continue
        for old, new in _MUTATION_RULES:
            if old in line:
                mutants.append(
                    Mutant(
                        rel_path=rel_path,
                        line_no=idx,
                        original=line,
                        mutated=line.replace(old, new, 1),
                    )
                )
                break
        else:
            stripped = line.lstrip()
            indent = line[: len(line) - len(stripped)]
            if stripped.startswith("raise "):
                mutants.append(
                    Mutant(
                        rel_path=rel_path,
                        line_no=idx,
                        original=line,
                        mutated=f"{indent}pass",
                    )
                )
            elif stripped.startswith("return ") and stripped != "return None":
                mutants.append(
                    Mutant(
                        rel_path=rel_path,
                        line_no=idx,
                        original=line,
                        mutated=f"{indent}return None",
                    )
                )
        if len(mutants) >= max_mutants:
            break

    return mutants


def compute_mutation_score(
    *,
    killed: int,
    total: int,
    threshold: float = 0.70,
) -> tuple[float, bool]:
    """Return (score, passed) for mutation testing (fail closed if total <= 0)."""
    if total <= 0:
        return 0.0, False
    score = round(killed / total, 4)
    return score, score >= threshold


_IN_CONTAINER_MUTATE = """
import json, subprocess, sys
from pathlib import Path

targets = json.loads(sys.argv[1])
max_mutants = int(sys.argv[2])
rules = [
    (" == ", " != "),
    (" != ", " == "),
    (" is None", " is not None"),
    (" is not None", " is None"),
    (" in ", " not in "),
    (" not in ", " in "),
    ("True", "False"),
    ("False", "True"),
]

mutants = []
for rel_path, added_lines in targets.items():
    p = Path("/app") / rel_path
    if not p.exists():
        continue
    src_lines = p.read_text(encoding="utf-8").splitlines()
    added_set = set(added_lines)
    for idx, line in enumerate(src_lines):
        if line not in added_set:
            continue
        mutated = None
        for old, new in rules:
            if old in line:
                mutated = line.replace(old, new, 1)
                break
        if mutated is None:
            stripped = line.lstrip()
            indent = line[: len(line) - len(stripped)]
            if stripped.startswith("raise "):
                mutated = f"{indent}pass"
            elif stripped.startswith("return ") and stripped != "return None":
                mutated = f"{indent}return None"
        if mutated is not None:
            mutants.append((rel_path, idx, line, mutated))
        if len(mutants) >= max_mutants:
            break

killed = 0
for rel_path, idx, orig, mut in mutants:
    p = Path("/app") / rel_path
    lines = p.read_text(encoding="utf-8").splitlines()
    lines[idx] = mut
    p.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
    try:
        proc = subprocess.run(
            ["pytest", "-p", "no:cacheprovider", "-q", "-x", "/tests/test_feature.py"],
            cwd="/app",
            capture_output=True,
            timeout=15,
        )
        if proc.returncode != 0:
            killed += 1
    except subprocess.TimeoutExpired:
        killed += 1
    lines[idx] = orig
    p.write_text("\\n".join(lines) + "\\n", encoding="utf-8")

print(f"MUTATION_RESULT killed={killed} total={len(mutants)}")
"""


def run_mutation_gate(
    *,
    task_dir: Path,
    threshold: float = 0.70,
    max_mutants: int = 15,
    docker_bin: str = "docker",
    timeout_sec: int = 300,
) -> GateRecord:
    """Build task image, apply solve.sh inside Docker, and run diff-scoped mutants."""
    solve_sh = task_dir / "solution" / "solve.sh"
    if not solve_sh.exists():
        return GateRecord(gate="G3_mutation", passed=False, detail="Missing solution/solve.sh")

    targets = parse_diff_targets(solve_sh.read_text(encoding="utf-8"))
    if not targets:
        return GateRecord(
            gate="G3_mutation",
            passed=False,
            detail="No Python diff targets found in solve.sh",
        )

    tag = f"tf-mut-{task_dir.name.lower()}"
    build_proc = subprocess.run(
        [docker_bin, "build", "-q", "-t", tag, str(task_dir / "environment")],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if build_proc.returncode != 0:
        return GateRecord(
            gate="G3_mutation",
            passed=False,
            detail=f"Docker build failed: {build_proc.stderr.strip()}",
        )

    cmd_script = (
        "bash /sol/solve.sh && python3 -c "
        + shlex.quote(_IN_CONTAINER_MUTATE)
        + " "
        + shlex.quote(json.dumps(targets))
        + f" {max_mutants}"
    )
    run_proc = subprocess.run(
        [
            docker_bin,
            "run",
            "--rm",
            "-v",
            f"{(task_dir / 'solution').resolve()}:/sol:ro",
            "-v",
            f"{(task_dir / 'tests').resolve()}:/tests:ro",
            tag,
            "bash",
            "-c",
            cmd_script,
        ],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    m = re.search(r"MUTATION_RESULT killed=(\d+) total=(\d+)", run_proc.stdout)
    if run_proc.returncode != 0 or not m:
        return GateRecord(
            gate="G3_mutation",
            passed=False,
            detail=f"Mutation container failed (exit={run_proc.returncode}): {run_proc.stderr.strip()}",
        )

    killed = int(m.group(1))
    total = int(m.group(2))
    score, passed = compute_mutation_score(killed=killed, total=total, threshold=threshold)
    return GateRecord(
        gate="G3_mutation",
        passed=passed,
        detail=f"killed={killed}/{total} score={score} (threshold={threshold})",
        metrics={"killed": killed, "total": total, "score": score, "threshold": threshold},
    )
