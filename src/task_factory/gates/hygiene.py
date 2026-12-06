"""Gate G6: Leakage and Dockerfile hygiene checks."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

from task_factory.report.evidence import GateRecord

_NETWORK_USAGE_RE = re.compile(
    r"\b(?:urllib\.request|urlopen|requests\.(?:get|post|put|delete|Session)|"
    r"httpx\.|aiohttp\.|http\.client|socket\.create_connection|socket\.socket)\b"
)


def _extract_test_names(test_path: Path) -> list[str]:
    if not test_path.exists():
        return []
    tree = ast.parse(test_path.read_text(encoding="utf-8"))
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]


def _extract_added_code_lines(solve_sh: Path) -> list[str]:
    if not solve_sh.exists():
        return []
    lines: list[str] = []
    in_docstring = False
    for line in solve_sh.read_text(encoding="utf-8").splitlines():
        if not (line.startswith("+") and not line.startswith("+++")):
            continue
        stripped = line[1:].strip()
        if not stripped or stripped.startswith("#"):
            continue
        triple_count = stripped.count('"""') + stripped.count("'''")
        if in_docstring:
            if triple_count % 2 == 1:
                in_docstring = False
            continue
        if triple_count % 2 == 1:
            in_docstring = True
            continue
        if triple_count > 0:
            continue
        # Public API signatures (`def ...`, wrapped typed parameters) may be documented in instruction.md.
        if stripped.startswith(("def ", "async def ", "class ")):
            continue
        if re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*\s*:\s*[^=]+(?:=\s*[^,]+)?,?\s*$", stripped):
            continue
        # Require non-trivial implementation syntax (not plain English docstring/wrapping fragments).
        if len(stripped) >= 24 and any(tok in stripped for tok in ("=", "(", "return ", "raise ", "if ", "for ", "while ", "[")):
            lines.append(stripped)
    return lines


def check_hygiene(task_dir: Path) -> GateRecord:
    """Verify no solution/test leakage in instruction.md and clean Dockerfile."""
    issues: list[str] = []

    req_files = [
        task_dir / "instruction.md",
        task_dir / "task.toml",
        task_dir / "environment" / "Dockerfile",
        task_dir / "solution" / "solve.sh",
        task_dir / "tests" / "test.sh",
        task_dir / "tests" / "test_feature.py",
    ]
    missing = [str(p.relative_to(task_dir)) for p in req_files if not p.exists()]
    if missing:
        return GateRecord(
            gate="G6_hygiene",
            passed=False,
            detail=f"Missing required files: {missing}",
            metrics={"issues": len(missing)},
        )

    toml_data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    base_commit = str(toml_data.get("metadata", {}).get("base_commit", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", base_commit):
        issues.append(f"metadata.base_commit is not a 40-char lowercase hex SHA: {base_commit!r}")

    dockerfile = (task_dir / "environment" / "Dockerfile").read_text(encoding="utf-8")
    for line in dockerfile.splitlines():
        upper = line.strip().upper()
        if upper.startswith(("COPY ", "ADD ")) and ("TESTS" in upper or "SOLUTION" in upper):
            issues.append(f"Dockerfile copies forbidden directory: {line.strip()}")

    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    for tname in _extract_test_names(task_dir / "tests" / "test_feature.py"):
        if re.search(rf"\b{re.escape(tname)}\b", instruction):
            issues.append(f"instruction.md leaks test function name: {tname}")

    test_code = (task_dir / "tests" / "test_feature.py").read_text(encoding="utf-8")
    net_match = _NETWORK_USAGE_RE.search(test_code)
    if net_match:
        issues.append(f"tests/test_feature.py uses forbidden network API: {net_match.group(0)}")

    for code_line in _extract_added_code_lines(task_dir / "solution" / "solve.sh"):
        if code_line in instruction:
            issues.append(f"instruction.md leaks reference code line: {code_line[:40]}")

    passed = len(issues) == 0
    return GateRecord(
        gate="G6_hygiene",
        passed=passed,
        detail="clean" if passed else "; ".join(issues),
        metrics={"issues": len(issues), "base_commit": base_commit},
    )
