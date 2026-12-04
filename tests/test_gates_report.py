import json
from pathlib import Path

from task_factory.report.evidence import (
    GateRecord,
    TaskEvidence,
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
