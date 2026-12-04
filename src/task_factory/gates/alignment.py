"""Gate G4: Spec-to-test alignment check."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from pydantic import BaseModel

from task_factory.llm.client import ChatBackend, LLMConfig, generate_structured
from task_factory.report.evidence import GateRecord

_REQ_RE = re.compile(r"^\s*(?:R\d+|[-*]?\s*\d+\.)\s+", re.MULTILINE)

PROMPT_VERSION = "g4-align-v2"

_JUDGE_SYSTEM = (
    "You audit coding-benchmark tasks. An AI agent will see ONLY the specification and must "
    "implement it; hidden feature tests then decide pass/fail. Check two things:\n"
    "1. Coverage: every numbered requirement in the specification is exercised by at least one test. "
    "List uncovered requirements (e.g. 'R2') in unmapped_requirements.\n"
    "2. Derivability: every assertion in the tests follows from the specification alone. An assertion is "
    "under-specified if a correct implementation of the specification could still fail it (for example an "
    "exact error message, name, signature, ordering or output format the specification does not state). "
    "List each such assertion, quoting the test name, in under_specified_assertions.\n"
    "Set aligned=true only if both lists are empty. Reply with JSON: "
    '{"aligned": bool, "unmapped_requirements": [str], "under_specified_assertions": [str], "reason": str}.'
)


class AlignmentJudgeOutput(BaseModel):
    """Structured verdict from a second-model spec-alignment judge."""

    aligned: bool
    unmapped_requirements: list[str]
    under_specified_assertions: list[str]
    reason: str


def check_spec_alignment(
    *,
    task_dir: Path,
    backend: ChatBackend | None = None,
    config: LLMConfig | None = None,
) -> GateRecord:
    """Verify numbered requirements exist and tests are derivable from instruction.md."""
    inst_path = task_dir / "instruction.md"
    test_path = task_dir / "tests" / "test_feature.py"
    if not inst_path.exists() or not test_path.exists():
        return GateRecord(
            gate="G4_spec_alignment",
            passed=False,
            detail="Missing instruction.md or tests/test_feature.py",
        )

    instruction = inst_path.read_text(encoding="utf-8")
    test_code = test_path.read_text(encoding="utf-8")

    req_matches = _REQ_RE.findall(instruction)
    test_funcs = _collect_test_names(ast.parse(test_code))

    if not req_matches or not test_funcs:
        return GateRecord(
            gate="G4_spec_alignment",
            passed=False,
            detail=f"Insufficient structure: requirements={len(req_matches)}, tests={len(test_funcs)}",
            metrics={"requirements": len(req_matches), "tests": len(test_funcs)},
        )

    if backend is None or config is None:
        return GateRecord(
            gate="G4_spec_alignment",
            passed=True,
            detail=f"structural_pass (requirements={len(req_matches)}, tests={len(test_funcs)}, llm_judge=skipped)",
            metrics={"requirements": len(req_matches), "tests": len(test_funcs), "llm_judged": False},
        )

    base_metrics: dict[str, object] = {
        "requirements": len(req_matches),
        "tests": len(test_funcs),
        "judge_model": config.model,
        "prompt_version": PROMPT_VERSION,
    }
    try:
        verdict = generate_structured(
            backend=backend,
            config=config,
            system=_JUDGE_SYSTEM,
            user=f"Specification (instruction.md):\n{instruction}\n\nFeature tests (test_feature.py):\n{test_code}",
            schema=AlignmentJudgeOutput,
            prompt_version=PROMPT_VERSION,
        )
    except Exception as exc:  # fail closed: a judge that cannot run must not pass the gate
        return GateRecord(
            gate="G4_spec_alignment",
            passed=False,
            detail=f"fail_closed: LLM judge did not return a verdict: {exc}",
            metrics={**base_metrics, "llm_judged": False},
        )

    passed = verdict.aligned and not verdict.unmapped_requirements and not verdict.under_specified_assertions
    return GateRecord(
        gate="G4_spec_alignment",
        passed=passed,
        detail=verdict.reason,
        metrics={
            **base_metrics,
            "llm_judged": True,
            "aligned": verdict.aligned,
            "unmapped": verdict.unmapped_requirements,
            "under_specified": verdict.under_specified_assertions,
        },
    )


def _collect_test_names(tree: ast.Module) -> list[str]:
    """Top-level `test_*` functions plus `test_*` methods of `Test*` classes."""
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            names.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            names.extend(
                f"{node.name}::{item.name}"
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_")
            )
    return names
