"""Reward computation and test.sh generation for Harbor 0.25.x tasks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RewardOutcome:
    """Computed reward and machine-readable reason."""

    reward: float | None
    reason: str


def compute_reward(
    *,
    p2p_exit: int,
    total_feature: int,
    failures: int,
    errors: int,
    skipped: int = 0,
) -> RewardOutcome:
    """Compute task reward per the validation matrix.

    - Any regression failure (p2p_exit != 0) -> 0.0
    - No feature tests collected (total_feature <= 0) -> None (fail closed)
    - All feature tests pass -> 1.0
    - Otherwise -> passed / total_feature
    """
    if p2p_exit != 0:
        return RewardOutcome(reward=0.0, reason="regression_failed")

    if total_feature <= 0:
        return RewardOutcome(reward=None, reason="no_feature_tests")

    passed = max(0, total_feature - failures - errors - skipped)
    if failures == 0 and errors == 0 and skipped == 0:
        return RewardOutcome(reward=1.0, reason="all_feature_and_regression_passed")

    reward = round(passed / total_feature, 4)
    return RewardOutcome(reward=reward, reason=f"feature_partial_{passed}_of_{total_feature}")


def render_test_sh(feature_test_relpath: str = "test_feature.py") -> str:
    """Render deterministic Harbor verifier test.sh script."""
    return f"""#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier

cd /app

# 1. Run regression suite (pass_to_pass)
pytest -p no:cacheprovider -q /app/tests
P2P_EXIT=$?
echo "P2P_EXIT=${{P2P_EXIT}}"

# 2. Run new feature tests (fail_to_pass)
pytest -p no:cacheprovider -v --junitxml=/logs/verifier/feature_junit.xml "/tests/{feature_test_relpath}"
F2P_EXIT=$?
echo "F2P_EXIT=${{F2P_EXIT}}"

# 3. Compute reward per validation matrix
python3 - <<'PY' "${{P2P_EXIT}}"
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

p2p_exit = int(sys.argv[1])
junit_path = Path("/logs/verifier/feature_junit.xml")
reward_path = Path("/logs/verifier/reward.txt")

if p2p_exit != 0:
    print("REWARD_REASON=regression_failed")
    reward_path.write_text("0.0\\n")
    sys.exit(0)

if not junit_path.exists():
    print("REWARD_REASON=missing_feature_junit")
    sys.exit(1)

root = ET.parse(junit_path).getroot()
suite = root.find("testsuite") if root.tag != "testsuite" else root
total = int(suite.attrib.get("tests", 0))
failures = int(suite.attrib.get("failures", 0))
errors = int(suite.attrib.get("errors", 0))
skipped = int(suite.attrib.get("skipped", 0))
passed = max(0, total - failures - errors - skipped)

if total == 0:
    print("REWARD_REASON=no_feature_tests")
    sys.exit(1)

if failures == 0 and errors == 0 and skipped == 0:
    reward = 1.0
    reason = "all_feature_and_regression_passed"
else:
    reward = round(passed / total, 4)
    reason = f"feature_partial_{{passed}}_of_{{total}}"

print(f"F2P_PASSED={{passed}} F2P_TOTAL={{total}} REWARD={{reward}} REWARD_REASON={{reason}}")
reward_path.write_text(f"{{reward}}\\n")
PY
"""
