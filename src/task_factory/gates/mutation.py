"""Gate G3: Diff-scoped AST mutation testing executed inside Docker."""

from __future__ import annotations

import ast
import copy
import inspect
import json
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from task_factory.report.evidence import GateRecord


@dataclass(frozen=True)
class Mutant:
    """Single diff-scoped mutant."""

    rel_path: str
    line_no: int
    original: str
    mutated: str
    operator: str = "ast"


@dataclass(frozen=True)
class MutantPlan:
    """Generated AST mutants together with excluded invalid/equivalent counts."""

    mutants: list[Mutant]
    excluded_equivalent: int = 0
    excluded_invalid: int = 0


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


def _collect_ast_mutants_raw(
    rel_path: str,
    source_text: str,
    added_lines: list[str],
    max_mutants: int = 15,
) -> tuple[list[tuple[str, int, str, str]], int, int]:
    """Generate validated AST mutants strictly on diff-changed lines.

    Self-contained (stdlib-only) so the exact logic runs both on host and in Docker.
    Returns `(mutants, excluded_equivalent, excluded_invalid)` where each mutant is
    `(rel_path, line_no, operator, mutated_full_source)`.
    """
    try:
        orig_tree = ast.parse(source_text)
    except SyntaxError:
        return [], 0, 1

    orig_dump = ast.dump(orig_tree)
    added_set = set(added_lines)
    target_lines = {idx + 1 for idx, ln in enumerate(source_text.splitlines()) if ln in added_set}
    if not target_lines:
        return [], 0, 0

    candidates: list[tuple[int, str, ast.AST]] = []

    def _visit(node: ast.AST) -> None:
        lineno = getattr(node, "lineno", None)
        if isinstance(lineno, int) and lineno in target_lines:
            # 1. Comparison operator flips
            if isinstance(node, ast.Compare):
                for idx, op in enumerate(node.ops):
                    flipped_cls = None
                    for src_cls, dst_cls in (
                        (ast.Eq, ast.NotEq),
                        (ast.NotEq, ast.Eq),
                        (ast.Lt, ast.GtE),
                        (ast.GtE, ast.Lt),
                        (ast.LtE, ast.Gt),
                        (ast.Gt, ast.LtE),
                        (ast.Is, ast.IsNot),
                        (ast.IsNot, ast.Is),
                        (ast.In, ast.NotIn),
                        (ast.NotIn, ast.In),
                    ):
                        if type(op) is src_cls:
                            flipped_cls = dst_cls
                            break
                    if flipped_cls is not None:
                        tree_copy = copy.deepcopy(orig_tree)
                        for n in ast.walk(tree_copy):
                            if isinstance(n, ast.Compare) and ast.dump(n) == ast.dump(node) and n.lineno == lineno:
                                n.ops[idx] = flipped_cls()
                                candidates.append((lineno, "cmp_flip", tree_copy))
                                break

            # 2. Boolean and/or swap
            if isinstance(node, ast.BoolOp):
                new_op: ast.boolop = ast.Or() if isinstance(node.op, ast.And) else ast.And()
                tree_copy = copy.deepcopy(orig_tree)
                for n in ast.walk(tree_copy):
                    if isinstance(n, ast.BoolOp) and ast.dump(n) == ast.dump(node) and n.lineno == lineno:
                        n.op = new_op
                        candidates.append((lineno, "bool_op_swap", tree_copy))
                        break

            # 3. Boolean negation / True<->False flip
            if isinstance(node, ast.Constant) and isinstance(node.value, bool):
                tree_copy = copy.deepcopy(orig_tree)
                for n in ast.walk(tree_copy):
                    if isinstance(n, ast.Constant) and n.value is node.value and getattr(n, "lineno", None) == lineno:
                        n.value = not node.value
                        candidates.append((lineno, "bool_negate", tree_copy))
                        break
            elif isinstance(node, ast.If) and not (isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)):
                tree_copy = copy.deepcopy(orig_tree)
                for n in ast.walk(tree_copy):
                    if isinstance(n, ast.If) and n.lineno == lineno and ast.dump(n.test) == ast.dump(node.test):
                        n.test = ast.UnaryOp(op=ast.Not(), operand=n.test)
                        candidates.append((lineno, "bool_negate", tree_copy))
                        break

            # 4. Return-None mutation
            if isinstance(node, ast.Return) and node.value is not None:
                if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                    tree_copy = copy.deepcopy(orig_tree)
                    for n in ast.walk(tree_copy):
                        if isinstance(n, ast.Return) and n.lineno == lineno and n.value is not None:
                            n.value = ast.Constant(value=None)
                            candidates.append((lineno, "return_none", tree_copy))
                            break

            # 5. Integer constant +/-1 mutation
            if isinstance(node, ast.Constant) and type(node.value) is int:
                new_val = node.value + 1 if node.value >= 0 else node.value - 1
                tree_copy = copy.deepcopy(orig_tree)
                for n in ast.walk(tree_copy):
                    if isinstance(n, ast.Constant) and type(n.value) is int and n.value == node.value and getattr(n, "lineno", None) == lineno:
                        n.value = new_val
                        candidates.append((lineno, "const_delta", tree_copy))
                        break

            # 6. Argument drop on Call
            if isinstance(node, ast.Call) and (node.args or node.keywords):
                tree_copy = copy.deepcopy(orig_tree)
                for n in ast.walk(tree_copy):
                    if isinstance(n, ast.Call) and n.lineno == lineno and ast.dump(n) == ast.dump(node):
                        if n.keywords:
                            n.keywords.pop()
                        elif n.args:
                            n.args.pop()
                        candidates.append((lineno, "arg_drop", tree_copy))
                        break

        # 7. Statement deletion inside block bodies on diff-changed lines
        for body_attr in ("body", "orelse", "finalbody"):
            stmts = getattr(node, body_attr, None)
            if not isinstance(stmts, list):
                continue
            for idx, stmt in enumerate(stmts):
                s_line = getattr(stmt, "lineno", None)
                if not (isinstance(s_line, int) and s_line in target_lines):
                    continue
                if isinstance(stmt, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.Raise, ast.Delete)):
                    tree_copy = copy.deepcopy(orig_tree)
                    for parent in ast.walk(tree_copy):
                        p_stmts = getattr(parent, body_attr, None)
                        if isinstance(p_stmts, list) and len(p_stmts) == len(stmts) and getattr(parent, "lineno", None) == getattr(node, "lineno", None):
                            if ast.dump(p_stmts[idx]) == ast.dump(stmt):
                                if len(p_stmts) == 1:
                                    p_stmts[idx] = ast.Pass()
                                else:
                                    p_stmts.pop(idx)
                                candidates.append((s_line, "stmt_delete", tree_copy))
                                break

        for child in ast.iter_child_nodes(node):
            _visit(child)

    _visit(orig_tree)

    mutants: list[tuple[str, int, str, str]] = []
    seen_dumps: set[str] = {orig_dump}
    excluded_equiv = 0
    excluded_invalid = 0

    for lineno, op_name, mut_tree in candidates:
        ast.fix_missing_locations(mut_tree)
        try:
            mut_src = ast.unparse(mut_tree) + "\n"
            re_tree = ast.parse(mut_src)
        except Exception:
            excluded_invalid += 1
            continue
        mut_dump = ast.dump(re_tree)
        if mut_dump in seen_dumps:
            excluded_equiv += 1
            continue
        seen_dumps.add(mut_dump)
        mutants.append((rel_path, lineno, op_name, mut_src))
        if len(mutants) >= max_mutants:
            break

    return mutants, excluded_equiv, excluded_invalid


def generate_ast_mutants(
    *,
    rel_path: str,
    source_text: str,
    added_lines: list[str],
    max_mutants: int = 15,
) -> MutantPlan:
    """Generate diff-scoped AST mutants with equivalent/invalid filtering."""
    raw, equiv, invalid = _collect_ast_mutants_raw(
        rel_path=rel_path,
        source_text=source_text,
        added_lines=added_lines,
        max_mutants=max_mutants,
    )
    return MutantPlan(
        mutants=[
            Mutant(rel_path=rp, line_no=ln, original=source_text, mutated=src, operator=op)
            for rp, ln, op, src in raw
        ],
        excluded_equivalent=equiv,
        excluded_invalid=invalid,
    )


def generate_line_mutants(
    *,
    rel_path: str,
    source_text: str,
    added_lines: list[str],
    max_mutants: int = 15,
) -> list[Mutant]:
    """Generate deterministic diff-scoped mutants (AST-backed compatibility wrapper)."""
    return generate_ast_mutants(
        rel_path=rel_path,
        source_text=source_text,
        added_lines=added_lines,
        max_mutants=max_mutants,
    ).mutants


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


def _build_in_container_mutate_script() -> str:
    """Build the Docker-side mutation runner script reusing `_collect_ast_mutants_raw`."""
    header = "import ast, copy, json, subprocess, sys\nfrom pathlib import Path\n\n"
    collector_src = inspect.getsource(_collect_ast_mutants_raw)
    runner_tail = """
targets = json.loads(sys.argv[1])
max_mutants = int(sys.argv[2])

mutants = []
total_equiv = 0
total_invalid = 0
for rel_path, added_lines in targets.items():
    p = Path("/app") / rel_path
    if not p.exists():
        continue
    src = p.read_text(encoding="utf-8")
    remaining = max_mutants - len(mutants)
    if remaining <= 0:
        break
    batch, equiv, invalid = _collect_ast_mutants_raw(rel_path, src, added_lines, remaining)
    mutants.extend(batch)
    total_equiv += equiv
    total_invalid += invalid

killed = 0
surviving = []
for rel_path, line_no, op_name, mut_src in mutants:
    p = Path("/app") / rel_path
    orig_src = p.read_text(encoding="utf-8")
    try:
        p.write_text(mut_src, encoding="utf-8")
        try:
            proc = subprocess.run(
                ["pytest", "-p", "no:cacheprovider", "-q", "-x", "/tests/test_feature.py"],
                cwd="/app",
                capture_output=True,
                timeout=15,
            )
            if proc.returncode != 0:
                killed += 1
            else:
                surviving.append({"file": rel_path, "line": line_no, "operator": op_name})
        except subprocess.TimeoutExpired:
            killed += 1
    finally:
        p.write_text(orig_src, encoding="utf-8")

print(f"MUTATION_EXCLUDED equivalent={total_equiv} invalid={total_invalid}")
print("SURVIVING_MUTANTS=" + json.dumps(surviving))
print(f"MUTATION_RESULT killed={killed} total={len(mutants)}")
"""
    return header + collector_src + "\n" + runner_tail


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
        + shlex.quote(_build_in_container_mutate_script())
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
    excl_m = re.search(r"MUTATION_EXCLUDED equivalent=(\d+) invalid=(\d+)", run_proc.stdout)
    excluded_equivalent = int(excl_m.group(1)) if excl_m else 0
    excluded_invalid = int(excl_m.group(2)) if excl_m else 0
    surv_m = re.search(r"SURVIVING_MUTANTS=(\[.*\])", run_proc.stdout)
    surviving_mutants: list[dict[str, object]] = json.loads(surv_m.group(1)) if surv_m else []

    score, passed = compute_mutation_score(killed=killed, total=total, threshold=threshold)
    return GateRecord(
        gate="G3_mutation",
        passed=passed,
        detail=(
            f"killed={killed}/{total} score={score} (threshold={threshold}, "
            f"excluded_equiv={excluded_equivalent}, excluded_invalid={excluded_invalid})"
        ),
        metrics={
            "killed": killed,
            "total": total,
            "score": score,
            "threshold": threshold,
            "excluded_equivalent": excluded_equivalent,
            "excluded_invalid": excluded_invalid,
            "surviving_mutants": surviving_mutants,
        },
    )
