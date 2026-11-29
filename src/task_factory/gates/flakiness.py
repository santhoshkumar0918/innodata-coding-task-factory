"""Gate G5: 3x repeatability / flakiness check for nop and oracle."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from task_factory.harness.runner import HarborRunResult, run_harbor_agent
from task_factory.report.evidence import GateRecord


def check_flakiness(
    *,
    task_dir: Path,
    out_dir: Path,
    repeats: int = 3,
    harbor_bin: str = "harbor",
    runner: Callable[..., HarborRunResult] = run_harbor_agent,
) -> GateRecord:
    """Run nop and oracle `repeats` times and require identical valid outcomes."""
    if repeats < 1:
        raise ValueError("repeats must be >= 1")

    nop_outcomes: list[tuple[bool, float | None, int | None, int | None]] = []
    oracle_outcomes: list[tuple[bool, float | None, int | None, int | None]] = []

    for idx in range(1, repeats + 1):
        nop_res = runner(
            task_dir=task_dir,
            agent="nop",
            output_dir=out_dir / f"nop_{idx}",
            harbor_bin=harbor_bin,
        )
        oracle_res = runner(
            task_dir=task_dir,
            agent="oracle",
            output_dir=out_dir / f"oracle_{idx}",
            harbor_bin=harbor_bin,
        )
        nop_outcomes.append((nop_res.valid, nop_res.reward, nop_res.f2p_passed, nop_res.p2p_exit))
        oracle_outcomes.append(
            (oracle_res.valid, oracle_res.reward, oracle_res.f2p_passed, oracle_res.p2p_exit)
        )

    nop_consistent = len(set(nop_outcomes)) == 1 and all(o[0] for o in nop_outcomes)
    oracle_consistent = len(set(oracle_outcomes)) == 1 and all(o[0] for o in oracle_outcomes)
    passed = nop_consistent and oracle_consistent

    detail = (
        f"{repeats}x nop & oracle consistent"
        if passed
        else f"flaky or invalid: nop={nop_outcomes}, oracle={oracle_outcomes}"
    )
    return GateRecord(
        gate="G5_flakiness",
        passed=passed,
        detail=detail,
        metrics={
            "repeats": repeats,
            "nop_consistent": nop_consistent,
            "oracle_consistent": oracle_consistent,
        },
    )
