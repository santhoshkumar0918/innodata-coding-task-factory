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
