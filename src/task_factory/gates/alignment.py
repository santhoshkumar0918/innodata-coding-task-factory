"""Gate G4: Spec-to-test alignment check."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from pydantic import BaseModel

from task_factory.llm.client import ChatBackend, LLMConfig, generate_structured
from task_factory.report.evidence import GateRecord

_REQ_RE = re.compile(r"^\s*(?:R\d+|[-*]?\s*\d+\.)\s+", re.MULTILINE)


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
    tree = ast.parse(test_code)
    test_funcs = [
        n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]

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

    verdict = generate_structured(
        backend=backend,
        config=config,
        system=(
            "You audit benchmark specifications against feature tests. "
            "Check that every numbered requirement is tested and no test asserts unstated behaviour."
        ),
        user=f"Specification:\n{instruction}\n\nFeature tests:\n{test_code}",
        schema=AlignmentJudgeOutput,
        prompt_version="g4-align-v1",
    )
    return GateRecord(
        gate="G4_spec_alignment",
        passed=verdict.aligned,
        detail=verdict.reason,
        metrics={
            "requirements": len(req_matches),
            "tests": len(test_funcs),
            "llm_judged": True,
            "unmapped": verdict.unmapped_requirements,
            "under_specified": verdict.under_specified_assertions,
        },
    )
