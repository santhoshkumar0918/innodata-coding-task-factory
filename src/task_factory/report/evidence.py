"""Structured JSON evidence report writer and one-page scorecard renderer."""

from __future__ import annotations

import importlib.metadata
import json
import subprocess
import tomllib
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


def _harbor_version() -> str:
    try:
        return importlib.metadata.version("harbor")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _docker_version() -> str:
    try:
        proc = subprocess.run(["docker", "--version"], capture_output=True, text=True, timeout=2, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    return "unknown"


def _bucket_lookup(run_dir: Path) -> dict[str, str]:
    buckets: dict[str, str] = {}
    for fname in ("proposals.json", "selected_proposals.json"):
        p = run_dir / fname
        if not p.exists():
            continue
        try:
            for item in json.loads(p.read_text(encoding="utf-8")):
                slug = str(item.get("task_slug", ""))
                bucket = str(item.get("bucket", ""))
                if slug and bucket:
                    buckets[slug] = bucket
        except Exception:
            pass
    tasks_dir = run_dir / "tasks"
    if tasks_dir.exists():
        for child in tasks_dir.iterdir():
            toml_path = child / "task.toml"
            if child.is_dir() and child.name not in buckets and toml_path.exists():
                try:
                    cat = str(tomllib.loads(toml_path.read_text(encoding="utf-8")).get("metadata", {}).get("category", ""))
                    if cat:
                        buckets[child.name] = cat
                except Exception:
                    pass
    return buckets


def _format_gate_cell(gates: dict[str, dict[str, Any]], name: str) -> str:
    g = gates.get(name)
    if not g:
        return "n/a"
    ok = bool(g.get("passed"))
    m = g.get("metrics") or {}
    if name in ("G1_nop", "G2_oracle"):
        rew = m.get("reward", "?")
        status = "PASS" if ok else "FAIL"
        return f"{rew} {status}"
    if name == "G3_mutation":
        score = m.get("score")
        killed, total = m.get("killed"), m.get("total")
        if isinstance(score, (int, float)) and total:
            return f"{round(score * 100)}% ({killed}/{total}) {'PASS' if ok else 'FAIL'}"
        return "PASS" if ok else "FAIL"
    if name == "G4_spec_alignment":
        mode = str(m.get("judge_model", "struct")) if m.get("llm_judged") else "struct"
        return f"{'PASS' if ok else 'FAIL'} ({mode})"
    if name == "G5_flakiness":
        reps = m.get("repeats")
        return f"{reps}x {'PASS' if ok else 'FAIL'}" if reps else ("PASS" if ok else "FAIL")
    if name == "G8b_solvability":
        passed_cnt, k = m.get("passed_count"), m.get("k")
        flag = m.get("flag", "")
        if passed_cnt is not None and k:
            pct = round((float(passed_cnt) / max(1, int(k))) * 100)
            return f"{passed_cnt}/{k} ({pct}% {flag})"
        return "PASS" if ok else "FAIL"
    if name == "G8c_alt_solution":
        if m.get("alt_passed") is True:
            return "PASS"
        if m.get("over_specified_likely"):
            return "WARN (over-spec)"
        return "WARN (patch/gen)" if m.get("alt_passed") is False else ("PASS" if ok else "FAIL")
    return "PASS" if ok else "FAIL"


def _summarize_llm_usage(summary: dict[str, Any]) -> tuple[str, str]:
    calls = summary.get("llm_calls") or []
    if not calls:
        return "0 calls (0.0s / replay or external)", "n/a"
    total_sec = sum(float(c.get("latency_sec", 0.0)) for c in calls)
    total_chars = sum(int(c.get("prompt_chars", 0)) + int(c.get("response_chars", 0)) for c in calls)
    timing_str = f"{len(calls)} calls, {total_sec:.1f}s total (~{round(total_chars / 4):,} est. tokens)"
    return timing_str, "$0.00 (free tier / logged per-call)"


def render_evidence_markdown(run_dir: Path) -> str:
    """Render a one-page scorecard plus detailed Markdown evidence report from `run_dir`."""
    discovered = discover_evidence_files(run_dir)
    evidence_files = list(discovered.values())
    evidences = [json.loads(p.read_text(encoding="utf-8")) for p in evidence_files]

    summary_path = run_dir / "run_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}

    rej_path = run_dir / "rejected_candidates.json"
    rejected = json.loads(rej_path.read_text(encoding="utf-8")) if rej_path.exists() else []

    props_path = run_dir / "proposals.json"
    proposals = json.loads(props_path.read_text(encoding="utf-8")) if props_path.exists() else []

    tasks_dir = run_dir / "tasks"
    authored_count = len([d for d in tasks_dir.iterdir() if d.is_dir()]) if tasks_dir.exists() else len(evidences)
    validated_count = sum(1 for ev in evidences if ev.get("valid"))
    rejected_count = len(rejected)
    proposed_count = len(proposals) or (authored_count + rejected_count)

    models = summary.get("models") or {}
    propose_m = models.get("propose", summary.get("model", "unknown"))
    author_m = models.get("author", summary.get("model", "unknown"))
    judge_m = models.get("judge", "unknown")
    solver_m = models.get("solver", "unknown")
    llm_timing, cost_note = _summarize_llm_usage(summary)

    base_commit = summary.get("base_commit", evidences[0]["base_commit"] if evidences else "unknown")
    lines: list[str] = [
        "# Task Factory Scorecard & Evidence Report",
        "",
        f"- **Run directory:** `{run_dir}`",
        f"- **Base commit:** `{base_commit}`",
        f"- **Funnel:** {proposed_count} proposed -> {rejected_count} rejected by guards -> {authored_count} authored -> {validated_count}/{len(evidences) or authored_count} validated",
        f"- **Models:** propose=`{propose_m}`, author=`{author_m}`, judge=`{judge_m}`, solver=`{solver_m}`",
        f"- **LLM Usage & Cost:** {llm_timing}; estimated API cost: {cost_note}",
        f"- **Toolchain:** Harbor `{_harbor_version()}` | `{_docker_version()}`",
        "",
        "## Per-Task Scorecard",
        "",
        "| Task | Bucket | Valid | Nop (G1) | Oracle (G2) | Mutation (G3) | Alignment (G4) | Repeat (G5) | Hygiene (G6) | Novelty (G7) | Solvability (G8b) | Alt Solution (G8c) | Evidence |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    buckets = _bucket_lookup(run_dir)
    surviving_notes: list[str] = []
    alt_notes: list[str] = []

    for (slug, ev_file), ev in zip(discovered.items(), evidences, strict=True):
        task_name = str(ev.get("task_name") or slug)
        short_slug = task_name.split("/")[-1]
        bucket = buckets.get(short_slug, buckets.get(slug, "-"))
        gate_map = {str(g["gate"]): g for g in ev.get("gates", [])}
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{task_name}`",
                    f"`{bucket}`",
                    "PASS" if ev.get("valid") else "FAIL",
                    _format_gate_cell(gate_map, "G1_nop"),
                    _format_gate_cell(gate_map, "G2_oracle"),
                    _format_gate_cell(gate_map, "G3_mutation"),
                    _format_gate_cell(gate_map, "G4_spec_alignment"),
                    _format_gate_cell(gate_map, "G5_flakiness"),
                    _format_gate_cell(gate_map, "G6_hygiene"),
                    _format_gate_cell(gate_map, "G7_behavioral"),
                    _format_gate_cell(gate_map, "G8b_solvability"),
                    _format_gate_cell(gate_map, "G8c_alt_solution"),
                    f"`{ev_file.name}`",
                ]
            )
            + " |"
        )
        g3 = gate_map.get("G3_mutation")
        if g3 and (g3.get("metrics") or {}).get("surviving_mutants"):
            for mut in g3["metrics"]["surviving_mutants"]:
                surviving_notes.append(
                    f"- `{short_slug}` `{mut.get('file')}:{mut.get('line')}` (`{mut.get('operator')}`)"
                )
        g8c = gate_map.get("G8c_alt_solution")
        if g8c and (g8c.get("metrics") or {}).get("over_specified_likely"):
            for fail in (g8c.get("metrics") or {}).get("failing_tests") or []:
                alt_notes.append(
                    f"- `{short_slug}` `{fail.get('test')}`: {fail.get('reason')}"
                )

    if evidences:
        lines.extend(["", "## Gate Summary Details", ""])
        for ev in evidences:
            gate_bits = [f"{g['gate']}={'PASS' if g['passed'] else 'FAIL'}" for g in ev.get("gates", [])]
            lines.append(f"- `{ev['task_name']}` (valid={ev['valid']}): {', '.join(gate_bits)}")

    if surviving_notes:
        lines.extend(["", "## Surviving Mutants (G3)", "", *surviving_notes])

    if alt_notes:
        lines.extend(["", "## Alternative-Solution Warnings (G8c)", "", *alt_notes])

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
