import json
from pathlib import Path

from task_factory.report.evidence import (
    GateRecord,
    TaskEvidence,
    discover_evidence_files,
    write_evidence_report,
    write_task_evidence,
)


def test_write_task_evidence(tmp_path: Path) -> None:
    ev = TaskEvidence(
        task_name="innodata/click-group-aliases",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        valid=True,
        gates=[
            GateRecord(gate="G1_nop", passed=True, detail="reward=0.0", metrics={"reward": 0.0}),
            GateRecord(gate="G2_oracle", passed=True, detail="reward=1.0", metrics={"reward": 1.0}),
        ],
    )
    out = write_task_evidence(ev, tmp_path / "evidence" / "click-group-aliases.json")
    data = json.loads(out.read_text())
    assert data["task_name"] == "innodata/click-group-aliases"
    assert data["valid"] is True
    assert len(data["gates"]) == 2
    assert "created_at" in data

    (tmp_path / "rejected_candidates.json").write_text(
        json.dumps([{"task_slug": "dup", "gate": "G8_variation", "reason": "duplicate bucket"}])
    )
    rep = write_evidence_report(tmp_path)
    text = rep.read_text()
    assert "innodata/click-group-aliases" in text
    assert "G1_nop=PASS" in text
    assert "dup" in text


def test_discover_evidence_files_prefers_full_val(tmp_path: Path) -> None:
    write_task_evidence(
        TaskEvidence(
            task_name="alpha",
            base_commit="a" * 40,
            valid=False,
            gates=[GateRecord(gate="G1_nop", passed=False, detail="stale")],
        ),
        tmp_path / "evidence" / "alpha.json",
    )
    write_task_evidence(
        TaskEvidence(
            task_name="beta",
            base_commit="a" * 40,
            valid=True,
            gates=[GateRecord(gate="G1_nop", passed=True, detail="ok")],
        ),
        tmp_path / "evidence" / "beta.json",
    )
    full_alpha = write_task_evidence(
        TaskEvidence(
            task_name="alpha",
            base_commit="a" * 40,
            valid=True,
            gates=[
                GateRecord(gate="G1_nop", passed=True, detail="ok"),
                GateRecord(gate="G3_mutation", passed=True, detail="0.80"),
            ],
        ),
        tmp_path / "full_val" / "alpha" / "evidence.json",
    )
    found = discover_evidence_files(tmp_path)
    assert found["alpha"] == full_alpha
    assert found["beta"] == tmp_path / "evidence" / "beta.json"
    text = write_evidence_report(tmp_path).read_text(encoding="utf-8")
    assert "G3_mutation=PASS" in text
    assert "stale" not in text


def test_scorecard_renders_funnel_surviving_mutants_and_solvability(tmp_path: Path) -> None:
    (tmp_path / "proposals.json").write_text(
        json.dumps([{"task_slug": "alpha", "bucket": "new_rule"}, {"task_slug": "dup", "bucket": "new_rule"}])
    )
    (tmp_path / "rejected_candidates.json").write_text(
        json.dumps([{"task_slug": "dup", "gate": "G8_variation", "reason": "dup"}])
    )
    (tmp_path / "run_summary.json").write_text(
        json.dumps(
            {
                "base_commit": "a" * 40,
                "model": "gemini-flash-lite-latest",
                "models": {
                    "propose": "gemini-flash-lite-latest",
                    "author": "gemini-flash-lite-latest",
                    "judge": "gemini-flash-lite-latest",
                    "solver": "gemini-flash-lite-latest",
                },
                "llm_calls": [{"stage": "propose", "latency_sec": 1.2, "prompt_chars": 400, "response_chars": 200}],
            }
        )
    )
    write_task_evidence(
        TaskEvidence(
            task_name="alpha",
            base_commit="a" * 40,
            valid=True,
            gates=[
                GateRecord(gate="G1_nop", passed=True, detail="ok", metrics={"reward": 0.0}),
                GateRecord(gate="G2_oracle", passed=True, detail="ok", metrics={"reward": 1.0}),
                GateRecord(
                    gate="G3_mutation",
                    passed=True,
                    detail="80%",
                    metrics={
                        "score": 0.8,
                        "killed": 8,
                        "total": 10,
                        "surviving_mutants": [{"file": "src/click/core.py", "line": 42, "operator": "cmp_flip"}],
                    },
                ),
                GateRecord(gate="G8b_solvability", passed=True, detail="balanced", metrics={"passed_count": 2, "k": 3, "flag": "balanced"}),
                GateRecord(
                    gate="G8c_alt_solution",
                    passed=True,
                    detail="warn",
                    metrics={
                        "alt_passed": False,
                        "over_specified_likely": True,
                        "failing_tests": [{"test": "test_exact", "reason": "AssertionError"}],
                    },
                ),
            ],
        ),
        tmp_path / "full_val" / "alpha" / "evidence.json",
    )
    report = write_evidence_report(tmp_path).read_text(encoding="utf-8")
    assert "Funnel:** 2 proposed -> 1 rejected by guards -> 1 authored -> 1/1 validated" in report
    assert "Per-Task Scorecard" in report
    assert "2/3 (67% balanced)" in report
    assert "WARN (over-spec)" in report
    assert "src/click/core.py:42" in report
    assert "test_exact" in report
