"""CLI entry point for the task factory pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from task_factory.harness.runner import validate_task_package
from task_factory.report.evidence import GateRecord, TaskEvidence, write_task_evidence


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="factory",
        description="Automated coding task factory for Harbor 0.25.x task packages.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser(
        "run",
        help="Run the task factory pipeline on a pinned repository.",
    )
    run_parser.add_argument("--repo", required=True, help="Path to local repo clone.")
    run_parser.add_argument("--commit", required=True, help="40-char base commit SHA.")
    run_parser.add_argument("--n", type=int, default=5, help="Number of tasks to produce.")
    run_parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    run_parser.add_argument("--out", default="runs/latest", help="Output run directory.")

    val_parser = subparsers.add_parser(
        "validate",
        help="Validate a Harbor task package with nop and oracle and write evidence.json.",
    )
    val_parser.add_argument("--task", required=True, help="Path to Harbor task directory.")
    val_parser.add_argument("--out", required=True, help="Output directory for logs and evidence.")
    val_parser.add_argument("--harbor-bin", default="harbor", help="Path to harbor executable.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        print(
            f"Pipeline not yet implemented (Phase 3). "
            f"Requested repo={args.repo}, commit={args.commit}, n={args.n}, seed={args.seed}, out={args.out}"
        )
        return 0

    if args.command == "validate":
        task_dir = Path(args.task)
        out_dir = Path(args.out)
        nop_res, oracle_res = validate_task_package(
            task_dir=task_dir,
            out_dir=out_dir,
            harbor_bin=args.harbor_bin,
        )
        overall_valid = nop_res.valid and oracle_res.valid
        evidence = TaskEvidence(
            task_name=task_dir.name,
            base_commit="unknown",
            valid=overall_valid,
            gates=[
                GateRecord(
                    gate="G1_nop",
                    passed=nop_res.valid,
                    detail=nop_res.failure_detail or f"reward={nop_res.reward} ({nop_res.reward_reason})",
                    metrics={
                        "reward": nop_res.reward,
                        "p2p_exit": nop_res.p2p_exit,
                        "f2p_passed": nop_res.f2p_passed,
                        "f2p_total": nop_res.f2p_total,
                    },
                ),
                GateRecord(
                    gate="G2_oracle",
                    passed=oracle_res.valid,
                    detail=oracle_res.failure_detail or f"reward={oracle_res.reward} ({oracle_res.reward_reason})",
                    metrics={
                        "reward": oracle_res.reward,
                        "p2p_exit": oracle_res.p2p_exit,
                        "f2p_passed": oracle_res.f2p_passed,
                        "f2p_total": oracle_res.f2p_total,
                    },
                ),
            ],
        )
        ev_path = write_task_evidence(evidence, out_dir / "evidence.json")
        print(f"valid={overall_valid} nop={nop_res.reward} oracle={oracle_res.reward} evidence={ev_path}")
        return 0 if overall_valid else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
