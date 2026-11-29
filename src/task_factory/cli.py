"""CLI entry point for the task factory pipeline."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence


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

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        print(
            f"Pipeline not yet implemented (Phase 0). "
            f"Requested repo={args.repo}, commit={args.commit}, n={args.n}, seed={args.seed}, out={args.out}"
        )
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
