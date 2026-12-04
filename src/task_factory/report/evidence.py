"""Structured JSON evidence report writer for validated task packages."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class GateRecord:
    """Single validation gate outcome."""

    gate: str
    passed: bool
    detail: str
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TaskEvidence:
    """Complete validation evidence record for one task package."""

    task_name: str
    base_commit: str
    valid: bool
    gates: list[GateRecord]
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def write_task_evidence(evidence: TaskEvidence, out_path: Path) -> Path:
    """Write TaskEvidence to a JSON file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(asdict(evidence), indent=2) + "\n")
    return out_path


def discover_evidence_files(run_dir: Path) -> dict[str, Path]:
    """Map task slug -> evidence JSON path, preferring `full_val/<task>/evidence.json`."""
    files: dict[str, Path] = {}
    evidence_dir = run_dir / "evidence"
    if evidence_dir.exists():
        for ev_file in sorted(evidence_dir.glob("*.json")):
            try:
                ev_data = json.loads(ev_file.read_text(encoding="utf-8"))
                slug = str(ev_data.get("task_name") or ev_file.stem)
            except Exception:
                slug = ev_file.stem
            files[slug] = ev_file

    full_val_dir = run_dir / "full_val"
    if full_val_dir.exists():
        for child in sorted(full_val_dir.iterdir()):
            cand = child / "evidence.json"
            if child.is_dir() and cand.exists():
                files[child.name] = cand

    return dict(sorted(files.items()))


def render_evidence_markdown(run_dir: Path) -> str:
    """Render a Markdown evidence report from run artifacts in `run_dir`."""
    discovered = discover_evidence_files(run_dir)
    evidence_files = list(discovered.values())
    evidences = [json.loads(p.read_text(encoding="utf-8")) for p in evidence_files]

    summary_path = run_dir / "run_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}

    rej_path = run_dir / "rejected_candidates.json"
    rejected = json.loads(rej_path.read_text(encoding="utf-8")) if rej_path.exists() else []

    lines: list[str] = [
        "# Validation & Evidence Report",
        "",
        f"- **Run directory:** `{run_dir}`",
        f"- **Base commit:** `{summary.get('base_commit', evidences[0]['base_commit'] if evidences else 'unknown')}`",
    ]
    if "model" in summary:
        lines.append(f"- **Model:** `{summary['model']}`")
    lines.extend(
        [
            "",
            "## Task Results",
            "",
            "| Task | Valid | Gates | Evidence |",
            "|---|---|---|---|",
        ]
    )

    for ev_file, ev in zip(evidence_files, evidences, strict=True):
        gate_bits = [
            f"{g['gate']}={'PASS' if g['passed'] else 'FAIL'}"
            for g in ev.get("gates", [])
        ]
        lines.append(
            f"| `{ev['task_name']}` | {ev['valid']} | {', '.join(gate_bits)} | `{ev_file.name}` |"
        )

    if rejected:
        lines.extend(["", "## Rejected Candidates", ""])
        for item in rejected:
            lines.append(
                f"- `{item.get('task_slug', 'unknown')}` ({item.get('gate', 'unknown')}): {item.get('reason', '')}"
            )

    lines.append("")
    return "\n".join(lines)


def write_evidence_report(run_dir: Path, out_path: Path | None = None) -> Path:
    """Write rendered Markdown evidence report to `out_path` (defaults to `run_dir/REPORT.md`)."""
    target = out_path or (run_dir / "REPORT.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_evidence_markdown(run_dir), encoding="utf-8")
    return target
