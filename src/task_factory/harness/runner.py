"""Run Harbor nop and oracle validations and inspect verifier logs."""

from __future__ import annotations

import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class HarborRunResult:
    """Parsed outcome of a single Harbor nop or oracle run."""

    agent: str
    exit_code: int
    reward: float | None
    p2p_exit: int | None
    f2p_passed: int | None
    f2p_total: int | None
    reward_reason: str | None
    valid: bool
    failure_detail: str | None
    output_dir: Path
    failure_classification: str | None = None
    failure_reasons: dict[str, int] | None = None


_P2P_RE = re.compile(r"^P2P_EXIT=(\d+)$", re.MULTILINE)
_F2P_RE = re.compile(
    r"^F2P_PASSED=(\d+)\s+F2P_TOTAL=(\d+)\s+REWARD=([0-9.]+)\s+REWARD_REASON=(\S+)$",
    re.MULTILINE,
)
_REASON_RE = re.compile(r"^REWARD_REASON=(\S+)$", re.MULTILINE)
_DISALLOWED_REASON_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("syntax_error", re.compile(r"\b(?:SyntaxError|IndentationError|TabError)\b")),
    ("fixture_error", re.compile(r"fixture '[^']+' not found|\b(?:FixtureLookupError|ScopeMismatch)\b")),
    ("import_error", re.compile(r"\b(?:ImportError|ModuleNotFoundError)\b|collection failure|ERROR collecting")),
)
_ASSERTION_RE = re.compile(r"\bAssertionError\b|^\s*E\s+assert\b|Failed:\s+DID NOT RAISE", re.MULTILINE)
_MISSING_FEATURE_RE = re.compile(
    r"\b(?:AttributeError|TypeError|KeyError|ValueError|LookupError|NotImplementedError|"
    r"NoSuchOption|UsageError|BadParameter|BadOptionUsage|MissingParameter|ClickException|"
    r"JSONDecodeError|DecodeError|RuntimeError|Abort)\b|"
    r"No such option|unexpected keyword argument",
)
_CLICK_MISSING_SYMBOL_IMPORT_RE = re.compile(
    r"ImportError:\s+cannot import name\s+'[^']+'\s+from\s+'click(?:\.[^']*)?'",
)


def _classify_trace_text(text: str, *, is_error_tag: bool = False) -> str:
    if not is_error_tag and _CLICK_MISSING_SYMBOL_IMPORT_RE.search(text):
        return "missing_attribute_or_option"
    for label, pat in _DISALLOWED_REASON_PATTERNS:
        if pat.search(text):
            return label
    if _ASSERTION_RE.search(text):
        return "assertion_error"
    if _MISSING_FEATURE_RE.search(text):
        return "missing_attribute_or_option"
    return "other_error"


def classify_nop_failure_reasons(
    stdout_text: str,
    junit_xml_text: str | None = None,
) -> tuple[bool, str, dict[str, int]]:
    """Classify `nop` fail_to_pass failures; reject ImportError/SyntaxError/fixture errors."""
    counts: dict[str, int] = {}
    if junit_xml_text:
        try:
            root = ET.fromstring(junit_xml_text)
        except ET.ParseError:
            root = None
        if root is not None:
            for tc in root.iter("testcase"):
                for tag in ("failure", "error"):
                    elem = tc.find(tag)
                    if elem is None:
                        continue
                    blob = f"{elem.attrib.get('message', '')}\n{elem.text or ''}"
                    cls = _classify_trace_text(blob, is_error_tag=(tag == "error"))
                    counts[cls] = counts.get(cls, 0) + 1

    if not counts:
        # Fallback to the feature-test section of test-stdout.txt after P2P_EXIT.
        p2p_m = _P2P_RE.search(stdout_text)
        feature_out = stdout_text[p2p_m.end() :] if p2p_m else stdout_text
        has_trace = bool(re.search(r"^(?:E\s+|FAILED\s+|ERROR\s+)", feature_out, re.MULTILINE))
        for label, pat in _DISALLOWED_REASON_PATTERNS:
            hits = len(pat.findall(feature_out))
            if hits:
                counts[label] = hits
        if not counts and has_trace:
            cls = _classify_trace_text(feature_out)
            counts[cls] = 1
        elif not counts:
            return True, "synthetic_no_trace", {}

    bad = {k: v for k, v in counts.items() if k in {"import_error", "syntax_error", "fixture_error", "other_error"}}
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    return len(bad) == 0, summary, counts


def parse_harbor_run_logs(
    *,
    agent: str,
    exit_code: int,
    output_dir: Path,
) -> HarborRunResult:
    """Inspect Harbor output directory (reward.txt + test-stdout.txt) and validate."""
    reward_files = sorted(output_dir.rglob("verifier/reward.txt"))
    stdout_files = sorted(output_dir.rglob("verifier/test-stdout.txt"))
    junit_files = sorted(output_dir.rglob("verifier/feature_junit.xml"))

    reward: float | None = None
    if reward_files:
        raw = reward_files[-1].read_text().strip()
        try:
            reward = float(raw)
        except ValueError:
            reward = None

    stdout_text = stdout_files[-1].read_text() if stdout_files else ""
    junit_text = junit_files[-1].read_text(errors="ignore") if junit_files else None
    p2p_match = _P2P_RE.search(stdout_text)
    p2p_exit = int(p2p_match.group(1)) if p2p_match else None

    f2p_match = _F2P_RE.search(stdout_text)
    f2p_passed = int(f2p_match.group(1)) if f2p_match else None
    f2p_total = int(f2p_match.group(2)) if f2p_match else None

    reason_match = _REASON_RE.search(stdout_text)
    reward_reason = (
        f2p_match.group(4)
        if f2p_match
        else (reason_match.group(1) if reason_match else None)
    )

    if exit_code != 0 or reward is None:
        return HarborRunResult(
            agent=agent,
            exit_code=exit_code,
            reward=reward,
            p2p_exit=p2p_exit,
            f2p_passed=f2p_passed,
            f2p_total=f2p_total,
            reward_reason=reward_reason,
            valid=False,
            failure_detail=f"Harbor run crashed or produced null reward (exit={exit_code})",
            output_dir=output_dir,
        )

    failure_classification: str | None = None
    failure_reasons: dict[str, int] | None = None

    if agent == "nop":
        # G1: reward must be 0.0, regressions pass (p2p_exit == 0), feature tests fail,
        # and failures must stem from the missing feature (not import/syntax/fixture errors).
        reasons_ok, failure_classification, failure_reasons = classify_nop_failure_reasons(stdout_text, junit_text)
        base_valid = (
            reward == 0.0
            and p2p_exit == 0
            and f2p_passed == 0
            and f2p_total is not None
            and f2p_total > 0
        )
        valid = base_valid and reasons_ok
        detail = None
        if not valid:
            reason_note = f", reasons=[{failure_classification}]" if not reasons_ok else ""
            detail = (
                f"Invalid nop outcome: reward={reward}, p2p_exit={p2p_exit}, "
                f"f2p={f2p_passed}/{f2p_total}, reason={reward_reason}{reason_note}"
            )
    elif agent == "oracle":
        # G2: reward must be 1.0 with all regression and feature tests passing.
        valid = (
            reward == 1.0
            and p2p_exit == 0
            and f2p_passed is not None
            and f2p_total is not None
            and f2p_total > 0
            and f2p_passed == f2p_total
        )
        detail = None
        if not valid:
            detail = (
                f"Invalid oracle outcome: reward={reward}, p2p_exit={p2p_exit}, "
                f"f2p={f2p_passed}/{f2p_total}, reason={reward_reason}"
            )
    else:
        raise ValueError(f"Unsupported agent for validation: {agent!r}")

    return HarborRunResult(
        agent=agent,
        exit_code=exit_code,
        reward=reward,
        p2p_exit=p2p_exit,
        f2p_passed=f2p_passed,
        f2p_total=f2p_total,
        reward_reason=reward_reason,
        valid=valid,
        failure_detail=detail,
        output_dir=output_dir,
        failure_classification=failure_classification,
        failure_reasons=failure_reasons,
    )


def run_harbor_agent(
    *,
    task_dir: Path,
    agent: str,
    output_dir: Path,
    harbor_bin: str = "harbor",
    timeout_sec: int = 600,
) -> HarborRunResult:
    """Execute `harbor run` for `nop` or `oracle` and parse the resulting logs."""
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        harbor_bin,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(output_dir),
        "--no-delete",
        "-y",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    return parse_harbor_run_logs(
        agent=agent,
        exit_code=proc.returncode,
        output_dir=output_dir,
    )


def validate_task_package(
    *,
    task_dir: Path,
    out_dir: Path,
    harbor_bin: str = "harbor",
    timeout_sec: int = 600,
) -> tuple[HarborRunResult, HarborRunResult]:
    """Run both nop (G1) and oracle (G2) validations on a Harbor task package."""
    nop_res = run_harbor_agent(
        task_dir=task_dir,
        agent="nop",
        output_dir=out_dir / "nop",
        harbor_bin=harbor_bin,
        timeout_sec=timeout_sec,
    )
    oracle_res = run_harbor_agent(
        task_dir=task_dir,
        agent="oracle",
        output_dir=out_dir / "oracle",
        harbor_bin=harbor_bin,
        timeout_sec=timeout_sec,
    )
    return nop_res, oracle_res
