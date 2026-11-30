"""Stage 1: Profile repository baseline test suite across repeated runs."""

from __future__ import annotations

import json
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProfileReport:
    """Result of running the baseline suite N times."""

    repo_path: str
    runs: int
    baseline_green: bool
    stable_passing: list[str]
    flaky_quarantined: list[str]
    failing_tests: list[str]


def _parse_junit_outcomes(junit_path: Path) -> tuple[set[str], set[str]]:
    """Return (passed_nodeids, failed_nodeids) from a pytest JUnit XML file."""
    root = ET.parse(junit_path).getroot()
    passed: set[str] = set()
    failed: set[str] = set()

    for case in root.iter("testcase"):
        classname = case.attrib.get("classname", "")
        name = case.attrib.get("name", "")
        nodeid = f"{classname}::{name}" if classname else name
        if case.find("failure") is not None or case.find("error") is not None:
            failed.add(nodeid)
        elif case.find("skipped") is None:
            passed.add(nodeid)

    return passed, failed


def profile_repository(
    *,
    repo_path: Path,
    out_dir: Path,
    pytest_bin: str = "pytest",
    runs: int = 3,
    timeout_sec: int = 300,
) -> ProfileReport:
    """Run pytest `runs` times from `repo_path`, quarantine flakes, and write profile.json."""
    if runs < 1:
        raise ValueError("runs must be >= 1")

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    per_run_passed: list[set[str]] = []
    all_failed: set[str] = set()

    for idx in range(1, runs + 1):
        junit_path = out_dir / f"baseline_run_{idx}.xml"
        proc = subprocess.run(
            [
                pytest_bin,
                "-p",
                "no:cacheprovider",
                "-q",
                f"--junitxml={junit_path}",
            ],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        if not junit_path.exists():
            raise RuntimeError(
                f"Baseline run {idx} failed to produce JUnit XML (exit={proc.returncode}): "
                f"{proc.stderr.strip()}"
            )
        passed, failed = _parse_junit_outcomes(junit_path)
        per_run_passed.append(passed)
        all_failed.update(failed)

    all_seen_passed = set().union(*per_run_passed)
    always_passed = set.intersection(*per_run_passed) if per_run_passed else set()
    flaky = sorted((all_seen_passed - always_passed) | (all_seen_passed & all_failed))
    stable = sorted(always_passed - all_failed)
    failing = sorted(all_failed - all_seen_passed)

    baseline_green = len(failing) == 0 and len(stable) > 0
    report = ProfileReport(
        repo_path=str(repo_path),
        runs=runs,
        baseline_green=baseline_green,
        stable_passing=stable,
        flaky_quarantined=flaky,
        failing_tests=failing,
    )
    (out_dir / "profile.json").write_text(json.dumps(asdict(report), indent=2) + "\n")
    (out_dir / "pass_to_pass.json").write_text(json.dumps(stable, indent=2) + "\n")
    return report
