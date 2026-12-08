"""Rich Terminal UI (TUI) dashboard for inspecting and live-watching factory runs."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import re
import select
import sys
import threading
import time
import tomllib
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from rich import box
from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.layout import Layout
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.segment import Segment
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from task_factory.report.evidence import discover_evidence_files


def _optional_module(name: str) -> Any:
    """Import a platform-specific module, or None where it does not exist."""
    try:
        return importlib.import_module(name)
    except ImportError:
        return None


# POSIX key input uses termios/tty; Windows uses msvcrt. Typed as Any so mypy
# accepts both code paths on every platform.
termios: Any = _optional_module("termios")
tty: Any = _optional_module("tty")
msvcrt: Any = _optional_module("msvcrt")


INSPECTOR_TABS: tuple[str, ...] = ("spec", "diff", "tests", "guards", "log")
_TAB_LABELS: dict[str, str] = {
    "spec": "1 Spec",
    "diff": "2 Diff",
    "tests": "3 Gates & Tests",
    "guards": "4 Guards",
    "log": "5 Log",
}
_TAB_LABELS_SHORT: dict[str, str] = {
    "spec": "1 Spec",
    "diff": "2 Diff",
    "tests": "3 Gates",
    "guards": "4 Guards",
    "log": "5 Log",
}

VARIATION_BUCKETS: tuple[str, ...] = (
    "new_rule",
    "feature_interaction",
    "output_formatting",
    "validation_semantics",
    "config_defaults",
)
_BUCKET_SHORT: dict[str, str] = {
    "new_rule": "new_rule",
    "feature_interaction": "interaction",
    "output_formatting": "formatting",
    "validation_semantics": "validation",
    "config_defaults": "defaults",
}
_BUCKET_STYLE: dict[str, str] = {
    "new_rule": "bright_cyan",
    "feature_interaction": "bright_magenta",
    "output_formatting": "bright_blue",
    "validation_semantics": "bright_yellow",
    "config_defaults": "bright_green",
}


@dataclass(frozen=True)
class GateSummary:
    """Normalized gate outcome parsed from `evidence/*.json`."""

    gate: str
    passed: bool
    detail: str
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TaskCard:
    """Combined proposal, package artifacts, and validation gates for one task."""

    slug: str
    title: str
    bucket: str
    summary: str
    target_files: list[str]
    new_symbols: list[str]
    requirements: list[str]
    has_instruction: bool
    has_tests: bool
    has_solution: bool
    instruction_md: str
    patch_diff: str
    feature_test_code: str
    f2p_count: int
    gates: dict[str, GateSummary]
    valid: bool | None
    author_error: str | None = None


@dataclass(frozen=True)
class StageState:
    """Single stage pill in the pipeline stepper."""

    number: int
    name: str
    status: str  # "done" | "active" | "pending" | "failed"
    metric: str = ""


@dataclass(frozen=True)
class RunSnapshot:
    """Read-only point-in-time view of all artifacts in a factory run directory."""

    run_dir: Path
    base_commit: str
    model: str
    requested: int
    p2p_count: int
    map_modules: int
    map_symbols: int
    upstream_ref: str
    upstream_sha: str
    proposed_count: int
    rejected: list[dict[str, Any]]
    author_failures: list[dict[str, str]]
    tasks: list[TaskCard]
    validated_slugs: list[str]
    cache_mode: str | None
    cache_hits: int
    cache_misses: int
    llm_calls_count: int
    status: str  # "waiting" | "running" | "complete" | "partial"
    stages: list[StageState]
    novelty_paths: list[str] = field(default_factory=list)


def _read_json_safe(path: Path) -> Any:
    """Read JSON defensively so live polling never crashes on partial/missing files."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_text_safe(path: Path) -> str:
    """Read text defensively during live directory watching."""
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def extract_patch_from_solve_sh(solve_text: str) -> str:
    """Extract the unified diff payload from a Harbor `solution/solve.sh` script."""
    if not solve_text.strip():
        return ""
    match = re.search(
        r"git\s+apply\b[^\n]*<<\s*['\"]?([A-Za-z0-9_]+)['\"]?\s*\n(.*?)\n\1(?:\n|$)",
        solve_text,
        re.DOTALL,
    )
    if match:
        return match.group(2).strip("\n")
    diff_idx = solve_text.find("diff --git ")
    if diff_idx >= 0:
        return solve_text[diff_idx:].strip("\n")
    return solve_text.strip("\n")


def _build_stages(
    *,
    p2p_count: int,
    map_modules: int,
    map_symbols: int,
    proposed_count: int,
    selected_count: int,
    rejected_count: int,
    tasks: Sequence[TaskCard],
    has_summary: bool,
    validated_count: int,
    requested: int,
    has_corpus: bool,
) -> list[StageState]:
    has_packages = any(t.has_instruction or t.has_tests or t.has_solution for t in tasks)
    has_evidence = any(bool(t.gates) for t in tasks)
    all_validated = requested > 0 and validated_count >= requested

    s1 = "done" if p2p_count > 0 else "pending"
    s2 = "done" if map_modules > 0 else ("active" if s1 == "done" and not has_summary else "pending")
    s3 = (
        "done"
        if proposed_count > 0 or (has_summary and (selected_count > 0 or rejected_count > 0))
        else ("active" if s2 == "done" and not has_summary else "pending")
    )
    s4 = (
        "done"
        if (selected_count > 0 or rejected_count > 0 or has_corpus)
        else ("active" if s3 == "done" and not has_summary else "pending")
    )
    s5 = (
        "done"
        if has_packages and (has_evidence or has_summary)
        else ("active" if has_packages or (s4 == "done" and not has_summary) else "pending")
    )
    s6 = (
        "done"
        if has_summary and all_validated
        else (
            "failed"
            if has_summary and not all_validated and has_evidence
            else ("active" if has_evidence or s5 == "done" else "pending")
        )
    )
    s7 = "done" if has_summary else ("active" if s6 == "done" else "pending")

    return [
        StageState(1, "Profile", s1, f"{p2p_count:,} tests" if p2p_count else ""),
        StageState(2, "Map", s2, f"{map_modules} mod/{map_symbols} sym" if map_modules else ""),
        StageState(3, "Propose", s3, f"{proposed_count}" if proposed_count else ""),
        StageState(
            4,
            "Guards",
            s4,
            f"{selected_count} kept/{rejected_count} rej" if (selected_count or rejected_count) else "",
        ),
        StageState(5, "Author", s5, f"{sum(1 for t in tasks if t.has_solution)}/{len(tasks)}" if tasks else ""),
        StageState(
            6,
            "Validate",
            s6,
            f"{validated_count}/{len(tasks)} pass" if tasks and (has_evidence or has_summary) else "",
        ),
        StageState(7, "Report", s7, "ready" if has_summary else ""),
    ]


def load_run_snapshot(run_dir: Path) -> RunSnapshot:
    """Load all persisted factory artifacts under `run_dir` without mutating files."""
    if not run_dir.exists():
        return RunSnapshot(
            run_dir=run_dir,
            base_commit="unknown",
            model="unconfigured",
            requested=5,
            p2p_count=0,
            map_modules=0,
            map_symbols=0,
            upstream_ref="origin/main",
            upstream_sha="",
            proposed_count=0,
            rejected=[],
            author_failures=[],
            tasks=[],
            validated_slugs=[],
            cache_mode=None,
            cache_hits=0,
            cache_misses=0,
            llm_calls_count=0,
            status="waiting",
            stages=_build_stages(
                p2p_count=0,
                map_modules=0,
                map_symbols=0,
                proposed_count=0,
                selected_count=0,
                rejected_count=0,
                tasks=[],
                has_summary=False,
                validated_count=0,
                requested=5,
                has_corpus=False,
            ),
        )

    p2p_raw = _read_json_safe(run_dir / "profile" / "pass_to_pass.json")
    p2p_count = len(p2p_raw) if isinstance(p2p_raw, list) else 0

    map_raw = _read_json_safe(run_dir / "repo_map.json")
    map_modules = len(map_raw.get("modules", [])) if isinstance(map_raw, dict) else 0
    map_symbols = len(map_raw.get("symbols", [])) if isinstance(map_raw, dict) else 0

    corpus_raw = _read_json_safe(run_dir / "novelty_corpus.json")
    has_corpus = isinstance(corpus_raw, dict)
    upstream_ref = str(corpus_raw.get("upstream_ref", "origin/main")) if isinstance(corpus_raw, dict) else "origin/main"
    upstream_sha = str(corpus_raw.get("upstream_sha", "")) if isinstance(corpus_raw, dict) else ""
    novelty_paths: list[str] = []
    if isinstance(corpus_raw, dict):
        for key in ("code_paths", "prose_paths"):
            vals = corpus_raw.get(key)
            if isinstance(vals, list):
                novelty_paths.extend(str(v) for v in vals)

    proposals_raw = _read_json_safe(run_dir / "proposals.json")
    proposed_list = proposals_raw if isinstance(proposals_raw, list) else []
    proposed_by_slug: dict[str, dict[str, Any]] = {
        str(p["task_slug"]): p for p in proposed_list if isinstance(p, dict) and "task_slug" in p
    }

    selected_raw = _read_json_safe(run_dir / "selected_proposals.json")
    selected_list = selected_raw if isinstance(selected_raw, list) else []
    selected_by_slug: dict[str, dict[str, Any]] = {
        str(p["task_slug"]): p for p in selected_list if isinstance(p, dict) and "task_slug" in p
    }

    rejected_raw = _read_json_safe(run_dir / "rejected_candidates.json")
    rejected = [r for r in rejected_raw if isinstance(r, dict)] if isinstance(rejected_raw, list) else []

    summary_raw = _read_json_safe(run_dir / "run_summary.json")
    has_summary = isinstance(summary_raw, dict)
    summary = summary_raw if isinstance(summary_raw, dict) else {}

    author_failures_raw = summary.get("author_failures", [])
    author_failures = (
        [f for f in author_failures_raw if isinstance(f, dict)]
        if isinstance(author_failures_raw, list)
        else []
    )
    failure_by_slug = {
        str(f.get("task_slug", "")): str(f.get("reason", ""))
        for f in author_failures
        if f.get("task_slug")
    }

    evidence_by_slug: dict[str, dict[str, Any]] = {}
    for slug, ev_file in discover_evidence_files(run_dir).items():
        ev_data = _read_json_safe(ev_file)
        if isinstance(ev_data, dict):
            evidence_by_slug[slug] = ev_data

    tasks_dir = run_dir / "tasks"
    task_dirs_by_slug: dict[str, Path] = {}
    if tasks_dir.exists():
        for child in sorted(tasks_dir.iterdir()):
            if child.is_dir():
                task_dirs_by_slug[child.name] = child

    ordered_slugs: list[str] = []
    for slug in list(selected_by_slug) + list(task_dirs_by_slug) + list(evidence_by_slug) + list(failure_by_slug):
        if slug and slug not in ordered_slugs:
            ordered_slugs.append(slug)

    tasks: list[TaskCard] = []
    base_commit = str(
        summary.get("base_commit")
        or (corpus_raw.get("base_commit") if isinstance(corpus_raw, dict) else "")
        or "unknown"
    )
    for slug in ordered_slugs:
        prop = selected_by_slug.get(slug) or proposed_by_slug.get(slug) or {}
        tdir = task_dirs_by_slug.get(slug)
        bucket_val = str(prop.get("bucket", ""))
        if not bucket_val and tdir and (tdir / "task.toml").exists():
            try:
                toml_meta = tomllib.loads((tdir / "task.toml").read_text(encoding="utf-8")).get("metadata", {})
                bucket_val = str(toml_meta.get("category", ""))
            except Exception:
                bucket_val = ""
        instruction_md = _read_text_safe(tdir / "instruction.md") if tdir else ""
        solve_text = _read_text_safe(tdir / "solution" / "solve.sh") if tdir else ""
        test_code = _read_text_safe(tdir / "tests" / "test_feature.py") if tdir else ""
        f2p_raw = _read_json_safe(tdir / "tests" / "fail_to_pass.json") if tdir else None
        f2p_count = len(f2p_raw) if isinstance(f2p_raw, list) else 0

        ev = evidence_by_slug.get(slug)
        if base_commit == "unknown" and isinstance(ev, dict) and ev.get("base_commit"):
            base_commit = str(ev["base_commit"])
        gates: dict[str, GateSummary] = {}
        if isinstance(ev, dict):
            for g in ev.get("gates", []):
                if isinstance(g, dict) and "gate" in g:
                    gates[str(g["gate"])] = GateSummary(
                        gate=str(g["gate"]),
                        passed=bool(g.get("passed", False)),
                        detail=str(g.get("detail", "")),
                        metrics=dict(g.get("metrics", {})) if isinstance(g.get("metrics"), dict) else {},
                    )
        valid_val: bool | None = bool(ev["valid"]) if isinstance(ev, dict) and "valid" in ev else None
        tasks.append(
            TaskCard(
                slug=slug,
                title=str(prop.get("title", slug)),
                bucket=bucket_val or "unknown",
                summary=str(prop.get("summary", "")),
                target_files=[str(x) for x in prop.get("target_files", [])],
                new_symbols=[str(x) for x in prop.get("new_symbols", [])],
                requirements=[str(x) for x in prop.get("requirements", [])],
                has_instruction=bool(instruction_md),
                has_tests=bool(test_code),
                has_solution=bool(solve_text),
                instruction_md=instruction_md,
                patch_diff=extract_patch_from_solve_sh(solve_text),
                feature_test_code=test_code,
                f2p_count=f2p_count,
                gates=gates,
                valid=valid_val,
                author_error=failure_by_slug.get(slug),
            )
        )

    cache_manifest = _read_json_safe(run_dir / "llm_cache" / "manifest.json")
    raw_cache_info = summary.get("llm_cache")
    cache_info: dict[str, Any] = raw_cache_info if isinstance(raw_cache_info, dict) else {}
    cache_mode: str | None = (
        str(cache_info["mode"])
        if "mode" in cache_info
        else ("record" if isinstance(cache_manifest, dict) else None)
    )
    cache_hits = int(cache_info.get("hits", 0)) if cache_info else 0
    cache_misses = int(cache_info.get("misses", 0)) if cache_info else 0

    llm_calls = summary.get("llm_calls", [])
    llm_calls_count = len(llm_calls) if isinstance(llm_calls, list) else 0
    first_call_model = (
        str(llm_calls[0].get("model", ""))
        if isinstance(llm_calls, list) and llm_calls and isinstance(llm_calls[0], dict)
        else ""
    )
    model = str(
        summary.get("model")
        or (cache_manifest.get("model") if isinstance(cache_manifest, dict) else "")
        or first_call_model
        or "unconfigured"
    )
    requested = int(summary.get("requested") or max(len(selected_by_slug), 5))
    validated_slugs = (
        [str(s) for s in summary["validated"]]
        if isinstance(summary.get("validated"), list)
        else [t.slug for t in tasks if t.valid is True]
    )

    if has_summary:
        status = "complete" if len(validated_slugs) >= requested else "partial"
    elif any((p2p_count, map_modules, proposed_list, tasks, evidence_by_slug)):
        status = "running"
    else:
        status = "waiting"

    stages = _build_stages(
        p2p_count=p2p_count,
        map_modules=map_modules,
        map_symbols=map_symbols,
        proposed_count=len(proposed_list),
        selected_count=len(selected_by_slug),
        rejected_count=len(rejected),
        tasks=tasks,
        has_summary=has_summary,
        validated_count=len(validated_slugs),
        requested=requested,
        has_corpus=has_corpus,
    )

    return RunSnapshot(
        run_dir=run_dir,
        base_commit=base_commit,
        model=model,
        requested=requested,
        p2p_count=p2p_count,
        map_modules=map_modules,
        map_symbols=map_symbols,
        upstream_ref=upstream_ref,
        upstream_sha=upstream_sha,
        proposed_count=len(proposed_list),
        rejected=rejected,
        author_failures=author_failures,
        tasks=tasks,
        validated_slugs=validated_slugs,
        cache_mode=cache_mode,
        cache_hits=cache_hits,
        cache_misses=cache_misses,
        llm_calls_count=llm_calls_count,
        status=status,
        stages=stages,
        novelty_paths=novelty_paths,
    )


def _format_bar(fraction: float, width: int = 8) -> str:
    clamped = max(0.0, min(1.0, fraction))
    filled = round(clamped * width)
    return ("█" * filled) + ("░" * (width - filled))


def _gate_cell(task: TaskCard, gate_name: str, *, compact: bool = False) -> Text:
    g = task.gates.get(gate_name)
    if g is None:
        return Text("·", style="dim")

    if gate_name in ("G1_nop", "G2_oracle"):
        reward = g.metrics.get("reward")
        label = f"{reward:.1f}" if isinstance(reward, (int, float)) else ("OK" if g.passed else "ERR")
        sym = "✓" if g.passed else "✕"
        style = ("green" if gate_name == "G1_nop" else "bold green") if g.passed else "bold red"
        return Text(f"{label}{sym}" if compact else f"{label} {sym}", style=style)

    if gate_name == "G3_mutation":
        score = g.metrics.get("score")
        if isinstance(score, (int, float)):
            pct = int(round(float(score) * 100))
            if compact:
                return Text(f"{pct}%", style="green" if g.passed else "red")
            bar = _format_bar(float(score), width=5)
            style = "bright_green" if pct >= 85 else ("green" if g.passed else "bold red")
            return Text(f"{bar} {pct}%", style=style)
        return Text("✓" if g.passed else "✕", style="green" if g.passed else "red")

    if gate_name == "G4_spec_alignment":
        llm_judged = g.metrics.get("llm_judged")
        tag = "LLM" if llm_judged else "STR"
        if g.passed:
            return Text(f"{tag} ✓", style="bright_green" if llm_judged else "cyan")
        return Text(f"{tag} ✕", style="bold red")

    if gate_name == "G5_flakiness":
        runs = g.metrics.get("runs", 3)
        return Text(f"{runs}×✓" if g.passed else "FLK", style="green" if g.passed else "bold red")

    if gate_name == "G6_hygiene":
        return Text("✓" if g.passed else "LEAK", style="green" if g.passed else "bold red")

    return Text("✓" if g.passed else "✕", style="green" if g.passed else "red")


_GATE_INFO: dict[str, tuple[str, str]] = {
    "G1_nop": ("G1 nop", "No-op agent scores 0.0: feature tests fail, regressions pass"),
    "G2_oracle": ("G2 oracle", "Reference solution scores 1.0"),
    "G3_mutation": ("G3 mutation", "Feature tests kill at least 70% of mutants of the patch"),
    "G4_spec_alignment": ("G4 spec", "Every requirement is tested; every test follows from the spec"),
    "G5_flakiness": ("G5 repeat", "nop and oracle give identical results across 3 runs"),
    "G6_hygiene": ("G6 hygiene", "No leakage of tests or solution into the agent's view"),
}
_GATE_ORDER: tuple[str, ...] = tuple(_GATE_INFO)


def failure_reason(task: TaskCard) -> str | None:
    """One-line, human-readable reason a task is not valid (None if valid or not yet judged)."""
    if task.author_error:
        return f"authoring failed: {task.author_error}"
    ordered = [n for n in _GATE_ORDER if n in task.gates] + [n for n in task.gates if n not in _GATE_INFO]
    for name in ordered:
        g = task.gates[name]
        if g.passed:
            continue
        reward = g.metrics.get("reward")
        score = g.metrics.get("score")
        if name == "G1_nop" and isinstance(reward, (int, float)):
            return f"G1 nop scored {reward:.1f} (expected 0.0)"
        if name == "G2_oracle" and isinstance(reward, (int, float)):
            return f"G2 oracle scored {reward:.2f} (expected 1.0)"
        if name == "G3_mutation" and isinstance(score, (int, float)):
            return f"G3 mutation score {float(score):.0%} (needs at least 70%)"
        label = _GATE_INFO.get(name, (name, ""))[0]
        return f"{label}: {g.detail}" if g.detail else f"{label} failed"
    if task.valid is False:
        return "validation failed"
    return None


def _render_header(
    snap: RunSnapshot, live_mode: bool, spinner_idx: int, *, compact: bool, show_metrics: bool = True
) -> Panel:
    spinners = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    spin = spinners[spinner_idx % len(spinners)]

    status_map = {
        "complete": ("✓ COMPLETE", "bold black on bright_green"),
        "partial": ("◐ PARTIAL", "bold black on yellow"),
        "running": (f"{spin} LIVE", "bold black on bright_cyan"),
        "waiting": ("◌ NO RUN YET", "bold white on grey35"),
    }
    status_label, status_style = status_map.get(snap.status, ("•", "white"))

    left = Text(no_wrap=True, overflow="ellipsis")
    left.append(" ⚡ INNODATA TASK FACTORY", style="bold bright_cyan")
    left.append(" │ ", style="dim")
    left.append("pallets/click", style="bold white")
    if snap.base_commit != "unknown":
        left.append(f"@{snap.base_commit[:8]}", style="cyan")
    if snap.model != "unconfigured":
        left.append(" │ ", style="dim")
        left.append(snap.model, style="bold magenta")
    if snap.cache_mode:
        left.append(" ")
        cache_style = "bold black on bright_yellow" if snap.cache_mode == "replay" else "cyan"
        cache_txt = f"REPLAY {snap.cache_hits}h" if snap.cache_mode == "replay" else f"CACHE:{snap.cache_mode}"
        left.append(f"[{cache_txt}]", style=cache_style)

    right = Text(f" {status_label} ", style=status_style, no_wrap=True)
    top_row = Table.grid(expand=True)
    top_row.add_column(ratio=1, no_wrap=True)
    top_row.add_column(justify="right", no_wrap=True)
    top_row.add_row(left, right)

    stepper = Text(" ", no_wrap=True, overflow="ellipsis")
    for i, st in enumerate(snap.stages):
        if i > 0:
            stepper.append(" ─ " if not compact else "─", style="dim")
        label = f"{st.number}.{st.name}" if not compact else f"{st.number}.{st.name[:4]}"
        if st.status == "done":
            stepper.append(f"✓{label}", style="bold green")
        elif st.status == "active":
            icon = spin if live_mode else "◉"
            stepper.append(f"{icon}{label}", style="bold bright_cyan")
        elif st.status == "failed":
            stepper.append(f"✕{label}", style="bold red")
        else:
            stepper.append(f"○{label}", style="dim")
        if st.metric and show_metrics and not compact:
            stepper.append(f"({st.metric})", style="dim")

    val_count = len(snap.validated_slugs)
    req_count = max(snap.requested, 1)
    prog_bar = _format_bar(val_count / req_count, width=10 if not compact else 6)
    buckets_line = Text(" ", no_wrap=True, overflow="ellipsis")
    buckets_line.append("Valid ", style="dim")
    buckets_line.append(f"[{prog_bar}] ", style="bright_green" if val_count >= req_count else "bright_cyan")
    buckets_line.append(f"{val_count}/{snap.requested}", style="bold white")
    buckets_line.append(" target", style="dim")
    if snap.tasks and len(snap.tasks) != snap.requested:
        buckets_line.append(f" ({len(snap.tasks)} built)", style="dim")
    buckets_line.append("  │  ", style="dim")

    by_bucket = {t.bucket: t for t in snap.tasks}
    for idx, bucket in enumerate(VARIATION_BUCKETS):
        if idx > 0:
            buckets_line.append(" ")
        task = by_bucket.get(bucket)
        short = _BUCKET_SHORT.get(bucket, bucket)
        if compact:
            short = short[:5]
        if task and task.valid is True:
            buckets_line.append(f"✓{short}", style="bold black on green")
        elif task and task.valid is False:
            buckets_line.append(f"✕{short}", style="bold white on red")
        elif task:
            buckets_line.append(f"◉{short}", style="bold cyan")
        else:
            buckets_line.append(f"○{short}", style="dim")

    return Panel(
        Group(top_row, stepper, buckets_line, _render_kpis(snap, compact=compact)),
        box=box.ROUNDED,
        border_style="bright_cyan",
        padding=(0, 1),
    )


def _render_kpis(snap: RunSnapshot, *, compact: bool) -> Text:
    """Headline quality numbers for the run: the one line a judge should read."""
    line = Text(" ", no_wrap=True, overflow="ellipsis")
    tasks = snap.tasks
    if not tasks:
        line.append("No tasks yet", style="dim italic")
        return line

    valid_n = sum(1 for t in tasks if t.valid is True)
    buckets_n = len({t.bucket for t in tasks if t.bucket in VARIATION_BUCKETS})
    scores = [
        float(g.metrics["score"])
        for t in tasks
        if (g := t.gates.get("G3_mutation")) is not None and isinstance(g.metrics.get("score"), (int, float))
    ]
    judged = sum(
        1 for t in tasks if (g := t.gates.get("G4_spec_alignment")) is not None and g.metrics.get("llm_judged")
    )
    rej_g7 = sum(1 for r in snap.rejected if str(r.get("gate", "")).startswith("G7"))
    rej_g8 = sum(1 for r in snap.rejected if str(r.get("gate", "")).startswith("G8"))

    def kpi(label: str, value: str, good: bool | None = None) -> None:
        if len(line) > 1:
            line.append("  ·  " if not compact else " · ", style="dim")
        line.append(f"{label} ", style="dim")
        style = "bold white" if good is None else ("bold bright_green" if good else "bold yellow")
        line.append(value, style=style)

    kpi("valid" if compact else "Tasks valid", f"{valid_n}/{len(tasks)}", valid_n == len(tasks))
    kpi("buckets" if compact else "Buckets", f"{buckets_n}/{len(VARIATION_BUCKETS)}", buckets_n == len(VARIATION_BUCKETS))
    if scores:
        avg = sum(scores) / len(scores)
        kpi("mut" if compact else "Mutation avg", f"{avg:.0%}", avg >= 0.70)
    if not compact:
        kpi("G4 LLM-judged", f"{judged}/{len(tasks)}", judged == len(tasks))
    rej_detail = f" (G7 {rej_g7} · G8 {rej_g8})" if (rej_g7 or rej_g8) and not compact else ""
    kpi("rej" if compact else "Rejected", f"{len(snap.rejected)}{rej_detail}")
    if snap.llm_calls_count and not compact:
        kpi("LLM calls", str(snap.llm_calls_count))
    return line


def _render_tasks_panel(snap: RunSnapshot, selected_index: int, *, compact: bool) -> Panel:
    table = Table(
        expand=True,
        box=box.SIMPLE_HEAD,
        pad_edge=False,
        show_edge=False,
        header_style="bold bright_white",
    )
    table.add_column("", width=1, no_wrap=True)
    table.add_column("#", width=2, justify="right", style="dim", no_wrap=True)
    table.add_column("Task", ratio=1, min_width=14, no_wrap=True, overflow="ellipsis")
    table.add_column("Bucket", width=10 if compact else 11, no_wrap=True, overflow="ellipsis")
    if not compact:
        table.add_column("Pkg", width=3, justify="center", no_wrap=True)
    table.add_column("G1", width=5, justify="center", no_wrap=True)
    table.add_column("G2", width=5, justify="center", no_wrap=True)
    table.add_column("G3" if compact else "G3 mut", width=4 if compact else 10, justify="center", no_wrap=True)
    table.add_column("G4", width=5, justify="center", no_wrap=True)
    if not compact:
        table.add_column("G5", width=3, justify="center", no_wrap=True)
        table.add_column("G6", width=4, justify="center", no_wrap=True)
    table.add_column("Res", width=4, justify="right", no_wrap=True)
    n_cols = len(table.columns)

    if not snap.tasks:
        msg = "Waiting for Stage 4/5 tasks..." if snap.status != "waiting" else "No tasks in this run yet."
        table.add_row("", "-", Text(msg, style="dim italic"), *([""] * (n_cols - 3)))
    else:
        for i, task in enumerate(snap.tasks):
            is_sel = i == selected_index
            cursor = Text("▶", style="bold bright_cyan") if is_sel else Text(" ")
            slug_style = "bold bright_white" if is_sel else "white"
            b_style = _BUCKET_STYLE.get(task.bucket, "cyan")
            b_short = _BUCKET_SHORT.get(task.bucket, task.bucket)

            pkg_done = sum((task.has_instruction, task.has_tests, task.has_solution))
            if pkg_done == 3:
                pkg_txt = Text("✓", style="green")
            elif pkg_done > 0:
                pkg_txt = Text(f"{pkg_done}/3", style="yellow")
            else:
                pkg_txt = Text("·", style="dim")

            reason = failure_reason(task)
            if task.valid is True:
                state_txt = Text("PASS", style="bold black on green")
            elif task.valid is False or task.author_error:
                state_txt = Text("FAIL", style="bold white on red")
            elif task.has_solution:
                state_txt = Text("WAIT", style="yellow")
            else:
                state_txt = Text("PROP", style="dim")

            row_style = "on grey15" if is_sel else ""
            row: list[RenderableType] = [
                cursor,
                str(i + 1),
                Text(task.slug, style=slug_style),
                Text(b_short, style=b_style),
            ]
            if not compact:
                row.append(pkg_txt)
            row.extend(
                [
                    _gate_cell(task, "G1_nop", compact=True),
                    _gate_cell(task, "G2_oracle", compact=True),
                    _gate_cell(task, "G3_mutation", compact=compact),
                    _gate_cell(task, "G4_spec_alignment", compact=True),
                ]
            )
            if not compact:
                row.extend(
                    [
                        _gate_cell(task, "G5_flakiness", compact=True),
                        _gate_cell(task, "G6_hygiene", compact=True),
                    ]
                )
            row.append(state_txt)
            table.add_row(*row, style=row_style)
            if reason and (task.valid is False or task.author_error):
                why = Text(f"└ {reason}", style="red", no_wrap=True, overflow="ellipsis")
                table.add_row("", "", why, *([""] * (n_cols - 3)), style=row_style)

    funnel = Text(no_wrap=True, overflow="ellipsis")
    funnel.append("Funnel ", style="bold dim")
    if compact:
        funnel.append(f"{snap.p2p_count:,} tests", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{snap.map_modules} mod/{snap.map_symbols} sym", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{snap.proposed_count} prop", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{len(snap.rejected)} rej", style="yellow" if snap.rejected else "dim")
    else:
        funnel.append(f"{snap.p2p_count:,} regression tests", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{snap.map_modules} modules / {snap.map_symbols} symbols", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{snap.proposed_count} proposed", style="white")
        funnel.append(" → ", style="dim")
        funnel.append(f"{len(snap.rejected)} rejected", style="yellow" if snap.rejected else "dim")
    funnel.append(" → ", style="dim")
    funnel.append(f"{len(snap.tasks)} tasks", style="bright_cyan")
    if snap.upstream_sha and not compact:
        funnel.append(f"  (G7 {snap.upstream_ref}@{snap.upstream_sha[:8]})", style="dim")

    return Panel(
        Group(table, Rule(style="dim"), funnel),
        title="[bold cyan]Task Packages & Gate Scorecard[/]",
        box=box.ROUNDED,
        border_style="cyan",
        padding=(0, 1),
    )


class _Lines:
    """Pre-rendered lines (lists of segments), re-emitted as a renderable."""

    def __init__(self, lines: list[list[Segment]]) -> None:
        self._lines = lines

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        for line in self._lines:
            yield from line
            yield Segment.line()


def _scroll_window(
    renderable: RenderableType, *, width: int, height: int, offset: int
) -> tuple[RenderableType, int, int]:
    """Render `renderable` at `width` and return `(visible_window, clamped_offset, total_lines)`."""
    measure = Console(
        file=io.StringIO(), width=max(width, 10), force_terminal=True, color_system="truecolor", legacy_windows=False
    )
    lines = measure.render_lines(renderable, measure.options.update(width=max(width, 10)), pad=False)
    total = len(lines)
    height = max(height, 1)
    start = max(0, min(offset, max(0, total - height)))
    return _Lines(lines[start : start + height]), start, total


def _verdict_banner(task: TaskCard) -> Text:
    line = Text(no_wrap=True, overflow="ellipsis")
    reason = failure_reason(task)
    if task.valid is True:
        line.append(" ✓ VALID ", style="bold black on green")
        passed = sum(1 for g in task.gates.values() if g.passed)
        if passed == len(task.gates):
            line.append(f"  all {len(task.gates)} gates passed", style="green")
        else:
            # Valid means every blocking gate passed; scored diagnostics can still fall short.
            line.append(f"  {passed}/{len(task.gates)} gates passed; failed ones are scored diagnostics", style="yellow")
    elif reason:
        line.append(" ✕ INVALID ", style="bold white on red")
        line.append(f"  {reason}", style="red")
    elif task.has_solution:
        line.append(" … VALIDATING ", style="bold black on yellow")
        line.append("  packaged; waiting for the validation gates", style="yellow")
    else:
        line.append(" ○ PROPOSED ", style="bold white on grey35")
        line.append("  selected; package not authored yet", style="dim")
    return line


def _help_body() -> RenderableType:
    keys = Table(box=None, pad_edge=False, show_header=False, expand=True)
    keys.add_column(width=16, style="bold cyan", no_wrap=True)
    keys.add_column(ratio=1)
    rows = [
        ("↑ ↓   j k", "Select task"),
        ("Tab  ← →  h l", "Next / previous view"),
        ("1 – 5", "Jump to Spec, Diff, Gates & Tests, Guards, Log"),
        ("PgDn PgUp  Space b", "Scroll the view by a page"),
        ("J K", "Scroll by one line"),
        ("Home End  g G", "Top / bottom of the view"),
        ("r", "Reload the run directory now"),
        ("?", "Show / hide this help"),
        ("q  Ctrl+C", "Quit"),
    ]
    for k, v in rows:
        keys.add_row(k, v)
    gates = Table(box=None, pad_edge=False, show_header=False, expand=True)
    gates.add_column(width=16, style="bold green", no_wrap=True)
    gates.add_column(ratio=1)
    for label, desc in _GATE_INFO.values():
        gates.add_row(label, desc)
    gates.add_row("G7 novelty", "Feature is absent at base_commit and in upstream click")
    gates.add_row("G8 variation", "The 5 tasks cover 5 different change categories")
    return Group(keys, Rule("What each gate proves", style="dim green"), gates)


def _tab_bar(active_tab: str, *, narrow: bool) -> Text:
    bar = Text(no_wrap=True, overflow="ellipsis")
    for i, tab in enumerate(INSPECTOR_TABS):
        if i > 0:
            bar.append(" " if narrow else "  ", style="dim")
        label = _TAB_LABELS_SHORT[tab] if narrow else _TAB_LABELS[tab]
        style = "bold black on bright_cyan" if tab == active_tab else "dim"
        bar.append(f" {label} ", style=style)
    return bar


def _render_inspector_panel(
    snap: RunSnapshot,
    selected_index: int,
    active_tab: str,
    logs: Sequence[str],
    *,
    scroll: int = 0,
    viewport: int | None = None,
    inner_width: int = 80,
    show_help: bool = False,
    scroll_info: dict[str, int] | None = None,
) -> Panel:
    task = snap.tasks[selected_index] if snap.tasks and 0 <= selected_index < len(snap.tasks) else None
    fixed: list[RenderableType] = [_tab_bar(active_tab, narrow=inner_width < 66)]
    content: RenderableType
    title: str
    rule_style = "dim blue"

    if show_help:
        title, rule_style = "Keys & gates", "dim cyan"
        content = _help_body()
    elif active_tab == "guards":
        title, rule_style = "Rejected candidates (G7 novelty / G8 variation)", "dim yellow"
        rej_table = Table(expand=True, box=box.SIMPLE, pad_edge=False, show_edge=False)
        rej_table.add_column("Candidate", width=24, style="yellow", overflow="ellipsis", no_wrap=True)
        rej_table.add_column("Gate", width=13, style="magenta", no_wrap=True)
        rej_table.add_column("Reason", ratio=1, style="white")
        if snap.rejected:
            for item in snap.rejected:
                rej_table.add_row(
                    str(item.get("task_slug", "unknown")),
                    str(item.get("gate", "unknown")),
                    str(item.get("reason", "")),
                )
        else:
            rej_table.add_row("none yet", "-", Text("No rejected candidates recorded.", style="dim italic"))
        novelty = Text()
        novelty.append("Novelty corpus  ", style="bold")
        if snap.upstream_sha:
            base = snap.base_commit[:8] if snap.base_commit != "unknown" else "base"
            novelty.append(f"{base} → {snap.upstream_ref}@{snap.upstream_sha[:8]}\n", style="cyan")
            searched = ", ".join(snap.novelty_paths) if snap.novelty_paths else "source, docs, changelog"
            novelty.append(f"Searched: {searched} + upstream commit messages", style="dim")
        else:
            novelty.append("not built yet (written before Stage 3 as novelty_corpus.json)", style="dim italic")
        content = Group(rej_table, Text(""), novelty)
    elif active_tab == "log":
        title, rule_style = "Activity log (newest first)", "dim cyan"
        log_text = Text()
        if logs:
            for ln in reversed(list(logs)):
                low = ln.lower()
                style = (
                    "green"
                    if "valid=true" in low or "run complete" in low
                    else ("red" if "fail" in low or "error" in low or "abort" in low else "bright_white")
                )
                log_text.append(ln + "\n", style=style)
        else:
            if snap.llm_calls_count:
                log_text.append(
                    f"Recorded {snap.llm_calls_count} LLM call(s) across proposals & authoring.\n", style="cyan"
                )
            for af in snap.author_failures:
                log_text.append(f"✕ {af.get('task_slug')}: {af.get('reason')}\n", style="red")
            if not log_text.plain:
                log_text.append(
                    "Live logs appear here during `factory run --tui`; nothing recorded for this run.",
                    style="dim italic",
                )
        content = log_text
    elif task is None:
        title = "Inspector"
        content = Text("No task selected yet.", style="dim italic")
    else:
        fixed.append(_verdict_banner(task))
        if active_tab == "spec":
            title = "Specification (instruction.md): the only file the agent sees"
            meta = Text()
            meta.append(task.title, style="bold bright_white")
            meta.append(f"  [{task.bucket}]", style=_BUCKET_STYLE.get(task.bucket, "cyan"))
            if task.target_files:
                meta.append(f"\nFiles: {', '.join(task.target_files)}", style="dim")
            if task.new_symbols:
                meta.append(f"\nNew symbols: {', '.join(task.new_symbols)}", style="cyan")
            spec_view: RenderableType = (
                Markdown(task.instruction_md)
                if task.instruction_md
                else Text(task.summary or "Specification not authored yet.", style="dim italic")
            )
            content = Group(meta, Text(""), spec_view)
        elif active_tab == "diff":
            title = "Reference patch (solution/solve.sh)"
            if task.patch_diff:
                content = Syntax(task.patch_diff, "diff", theme="monokai", line_numbers=True, word_wrap=True)
            else:
                msg = f"Author failed: {task.author_error}" if task.author_error else "Reference patch not written yet."
                content = Text(msg, style="red" if task.author_error else "dim italic")
        else:  # "tests"
            title, rule_style = f"Gates & feature tests ({task.f2p_count} fail-to-pass)", "dim green"
            g_table = Table(expand=True, box=box.SIMPLE, pad_edge=False, show_edge=False, show_header=False)
            g_table.add_column("Gate", width=12, style="cyan", no_wrap=True)
            g_table.add_column("", width=2, no_wrap=True)
            g_table.add_column("Check", ratio=1)
            if task.gates:
                names = [n for n in _GATE_ORDER if n in task.gates] + [n for n in task.gates if n not in _GATE_INFO]
                for gname in names:
                    g = task.gates[gname]
                    label, desc = _GATE_INFO.get(gname, (gname, ""))
                    check = Text(desc or gname, style="white")
                    if g.detail:
                        check.append(f"\n{g.detail}", style="green" if g.passed else "bold red")
                    g_table.add_row(label, Text("✓" if g.passed else "✕", style="green" if g.passed else "bold red"), check)
            else:
                g_table.add_row("pending", Text("·", style="dim"), "Validation has not run yet.")
            code_view: RenderableType = (
                Syntax(task.feature_test_code, "python", theme="monokai", line_numbers=True, word_wrap=True)
                if task.feature_test_code
                else Text("tests/test_feature.py not authored yet.", style="dim italic")
            )
            content = Group(g_table, Rule("tests/test_feature.py", style="dim"), code_view)

    rule_title = title
    if viewport is not None:
        content_h = max(1, viewport - len(fixed) - 1)
        window, start, total = _scroll_window(content, width=inner_width, height=content_h, offset=scroll)
        if scroll_info is not None:
            scroll_info["max_scroll"] = max(0, total - content_h)
            scroll_info["page"] = content_h
        if total > content_h:
            rule_title = f"{title} · {start + 1}–{min(start + content_h, total)} of {total}"
        content = window
    fixed.append(Rule(rule_title, style=rule_style))

    title_slug = f" — {task.slug}" if task else ""
    return Panel(
        Group(*fixed, content),
        title=f"[bold bright_blue]Inspector{title_slug}[/]",
        box=box.ROUNDED,
        border_style="bright_blue",
        padding=(0, 1),
    )


_DEMO_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def _render_welcome(snap: RunSnapshot) -> Panel:
    """Shown instead of empty tables when the run directory has no factory artifacts."""
    exists = snap.run_dir.exists()
    head = Text()
    head.append("No factory run found\n", style="bold bright_white")
    head.append("Looked in: ", style="dim")
    head.append(_display_path(snap.run_dir), style="white")
    head.append("  (folder does not exist)" if not exists else "  (no run artifacts yet)", style="yellow")

    steps = Table(box=None, pad_edge=False, show_header=False, expand=True)
    steps.add_column(width=26, style="bold", no_wrap=True)
    steps.add_column(ratio=1, style="cyan")
    steps.add_row(
        "Generate 5 tasks, live",
        f"factory run --repo repos/click --commit {_DEMO_COMMIT} --n 5 --out runs/latest --tui",
    )
    steps.add_row("Open an existing run", "factory tui --out runs/<run-dir>")
    steps.add_row(
        "Replay with no API key",
        f"factory run --repo repos/click --commit {_DEMO_COMMIT} --n 5 --out runs/replay "
        "--replay runs/latest/llm_cache --tui",
    )
    steps.add_row("Check one package", "harbor run -p runs/latest/tasks/<task> -a oracle -k 1 -o runs/val -y")

    note = Text("See README section 6 for the network and API keys each command needs.", style="dim")
    return Panel(
        Group(head, Text(""), steps, Text(""), note),
        title="[bold bright_cyan]Getting started[/]",
        box=box.ROUNDED,
        border_style="bright_cyan",
        padding=(1, 2),
    )


def _display_path(path: Path, cwd: Path | None = None) -> str:
    """Short form of `path`: relative to the working dir when inside it, else `…/<parent>/<name>`."""
    base = cwd if cwd is not None else Path.cwd()
    try:
        return str(path.resolve().relative_to(base.resolve())) or "."
    except (ValueError, OSError):
        pass
    parts = path.parts
    if len(parts) <= 3:
        return str(path)
    return str(Path("…", *parts[-2:]))


def _render_footer(snap: RunSnapshot, interactive: bool, *, compact: bool = False) -> Panel:
    now_str = datetime.now().strftime("%H:%M:%S")
    left = Text(no_wrap=True, overflow="ellipsis")
    left.append("out: ", style="dim")
    left.append(_display_path(snap.run_dir), style="white")

    right = Text(no_wrap=True)
    if not compact:
        right.append(f"{now_str}  │  ", style="dim")
    if interactive:
        hints = (
            [("↑↓", "Task"), ("Tab", "View"), ("PgUp/Dn", "Scroll"), ("?", "Help"), ("q", "Quit")]
            if compact
            else [("↑/↓ j/k", "Task"), ("Tab 1-5", "View"), ("PgUp/PgDn", "Scroll"), ("?", "Help"), ("q", "Quit")]
        )
        for i, (key, label) in enumerate(hints):
            if i:
                right.append("  ")
            right.append(f"[{key}]", style="bold cyan")
            right.append(f" {label}", style="dim")
    else:
        right.append("snapshot (--once)", style="cyan")

    grid = Table.grid(expand=True)
    grid.add_column(ratio=1, no_wrap=True)
    grid.add_column(justify="right", no_wrap=True)
    grid.add_row(left, right)
    return Panel(grid, box=box.ROUNDED, border_style="dim cyan", padding=(0, 1))


def build_dashboard(
    snapshot: RunSnapshot,
    *,
    selected_index: int = 0,
    active_tab: str = "spec",
    logs: Sequence[str] = (),
    live_mode: bool = False,
    interactive: bool = False,
    spinner_idx: int = 0,
    width: int = 140,
    height: int | None = None,
    stacked: bool = False,
    scroll: int = 0,
    show_help: bool = False,
    pipeline_running: bool = False,
    scroll_info: dict[str, int] | None = None,
) -> RenderableType:
    """Compose the multi-pane Rich dashboard layout for a `RunSnapshot`.

    With `height` set (live mode), the inspector shows a scrollable window of
    its content starting at `scroll`; `scroll_info` receives `max_scroll` and
    `page` so callers can clamp. Without it (snapshots), content is unclipped.
    """
    if active_tab not in INSPECTOR_TABS:
        active_tab = "spec"
    safe_idx = 0
    if snapshot.tasks:
        safe_idx = max(0, min(selected_index, len(snapshot.tasks) - 1))

    compact = width < 130
    header_size = 6
    header_panel = _render_header(
        snapshot, live_mode=live_mode, spinner_idx=spinner_idx, compact=compact, show_metrics=width >= 160
    )
    footer_panel = _render_footer(snapshot, interactive=interactive, compact=compact)

    show_welcome = snapshot.status == "waiting" and not snapshot.tasks and not pipeline_running and not show_help

    if show_welcome:
        body: RenderableType = _render_welcome(snapshot)
        if stacked:
            return Group(header_panel, body, footer_panel)
        layout = Layout(name="root")
        layout.split_column(
            Layout(header_panel, name="header", size=header_size),
            Layout(body, name="body", ratio=1),
            Layout(footer_panel, name="footer", size=3),
        )
        return layout

    tasks_compact = width - 4 < 100
    tasks_panel = _render_tasks_panel(snapshot, safe_idx, compact=tasks_compact)

    # Scorecard on top, sized to its rows; the inspector takes the remaining height.
    viewport: int | None = None
    tasks_h = 0
    if height is not None and not stacked:
        body_h = max(8, height - header_size - 3)
        why_rows = sum(1 for t in snapshot.tasks if t.valid is False or t.author_error)
        table_rows = max(1, len(snapshot.tasks) + why_rows)
        tasks_h = min(2 + 2 + table_rows + 2, max(6, body_h // 2))
        viewport = max(3, body_h - tasks_h - 2)

    inspector_panel = _render_inspector_panel(
        snapshot,
        safe_idx,
        active_tab,
        logs,
        scroll=scroll,
        viewport=viewport,
        inner_width=max(20, width - 4),
        show_help=show_help,
        scroll_info=scroll_info,
    )

    if stacked:
        return Group(header_panel, tasks_panel, inspector_panel, footer_panel)

    layout = Layout(name="root")
    layout.split_column(
        Layout(header_panel, name="header", size=header_size),
        Layout(name="body", ratio=1),
        Layout(footer_panel, name="footer", size=3),
    )
    if tasks_h:
        layout["body"].split_column(
            Layout(tasks_panel, name="tasks", size=tasks_h),
            Layout(inspector_panel, name="inspector", ratio=1),
        )
    else:
        layout["body"].split_column(
            Layout(tasks_panel, name="tasks", ratio=5),
            Layout(inspector_panel, name="inspector", ratio=6),
        )
    return layout


# Windows console scan codes that follow a '\x00' / '\xe0' prefix.
_WIN_KEYS: dict[str, str] = {
    "H": "UP",
    "P": "DOWN",
    "M": "RIGHT",
    "K": "LEFT",
    "I": "PGUP",
    "Q": "PGDN",
    "G": "HOME",
    "O": "END",
}
# ANSI/VT escape sequences (after ESC) for the same keys.
_VT_KEYS: dict[str, str] = {
    "[A": "UP",
    "[B": "DOWN",
    "[C": "RIGHT",
    "[D": "LEFT",
    "[5~": "PGUP",
    "[6~": "PGDN",
    "[H": "HOME",
    "[F": "END",
    "[1~": "HOME",
    "[4~": "END",
    "OH": "HOME",
    "OF": "END",
}


class KeyReader:
    """Non-blocking single-key reader for POSIX (termios cbreak) and Windows (msvcrt).

    Use as a context manager. `available` is False when stdin is not an
    interactive console, in which case `read()` always returns None.
    """

    def __init__(self, stdin: Any = None) -> None:
        self._stdin = stdin if stdin is not None else sys.stdin
        self._fd = -1
        self._old_settings: Any = None
        self.backend: str | None = None
        try:
            is_tty = bool(self._stdin.isatty())
        except (AttributeError, ValueError):
            is_tty = False
        if not is_tty:
            return
        if msvcrt is not None:
            self.backend = "msvcrt"
        elif termios is not None and tty is not None:
            self.backend = "termios"

    @property
    def available(self) -> bool:
        return self.backend is not None

    def __enter__(self) -> KeyReader:
        if self.backend == "termios":
            try:
                self._fd = self._stdin.fileno()
                self._old_settings = termios.tcgetattr(self._fd)
                tty.setcbreak(self._fd)
            except (OSError, ValueError, termios.error):
                self.backend = None
        return self

    def __exit__(self, *exc: object) -> None:
        if self._old_settings is not None:
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old_settings)
            self._old_settings = None

    def read(self) -> str | None:
        if self.backend == "msvcrt":
            return self._read_msvcrt()
        if self.backend == "termios":
            return self._read_termios()
        return None

    def _read_msvcrt(self) -> str | None:
        if not msvcrt.kbhit():
            return None
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return _WIN_KEYS.get(msvcrt.getwch())
        if ch == "\x1b":  # VT input mode can deliver ANSI escape sequences on Windows too.
            seq = ""
            deadline = time.monotonic() + 0.03
            while time.monotonic() < deadline and not _vt_complete(seq):
                if msvcrt.kbhit():
                    seq += msvcrt.getwch()
            return _VT_KEYS.get(seq, ch) if seq else ch
        return ch

    def _read_termios(self) -> str | None:
        ready, _, _ = select.select([self._stdin], [], [], 0.0)
        if not ready:
            return None
        ch = self._stdin.read(1)
        if ch == "\x1b":
            seq = ""
            while not _vt_complete(seq):
                more, _, _ = select.select([self._stdin], [], [], 0.03)
                if not more:
                    break
                seq += self._stdin.read(1)
            return _VT_KEYS.get(seq, ch) if seq else ch
        return ch


def _vt_complete(seq: str) -> bool:
    """True once `seq` (the bytes after ESC) forms a whole key sequence we can map or reject."""
    if len(seq) < 2:
        return False
    if seq[0] in "[O" and seq[1].isdigit():
        return seq.endswith("~") or len(seq) >= 4
    return True


_GLYPH_PROBE = "\u26a1\u2713\u2715\u2588\u25b6\u2500\u25d0"


def _make_console(file: Any = None) -> Console:
    """Rich console that cannot crash on a stream whose encoding lacks the TUI glyphs.

    Pipes and files are switched to UTF-8; a console stuck on a legacy code page
    (e.g. cp1252) replaces unencodable glyphs instead of raising.
    """
    stream = file if file is not None else sys.stdout
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        _GLYPH_PROBE.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                is_tty = bool(stream.isatty())
            except (AttributeError, ValueError):
                is_tty = False
            try:
                if is_tty:
                    reconfigure(errors="replace")
                else:
                    reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    return Console(file=file)


def _apply_key(key: str, selected_idx: int, tab_idx: int, task_count: int) -> tuple[int, int, bool]:
    """Return updated `(selected_idx, tab_idx, should_quit)` for one navigation keypress."""
    if key in ("q", "Q", "\x03"):
        return selected_idx, tab_idx, True
    if key in ("j", "DOWN") and task_count > 0:
        return (selected_idx + 1) % task_count, tab_idx, False
    if key in ("k", "UP") and task_count > 0:
        return (selected_idx - 1) % task_count, tab_idx, False
    if key in ("\t", "l", "RIGHT"):
        return selected_idx, (tab_idx + 1) % len(INSPECTOR_TABS), False
    if key in ("h", "LEFT"):
        return selected_idx, (tab_idx - 1) % len(INSPECTOR_TABS), False
    if len(key) == 1 and key.isdigit() and 1 <= int(key) <= len(INSPECTOR_TABS):
        return selected_idx, int(key) - 1, False
    return selected_idx, tab_idx, False


_SCROLL_END = 10**9


@dataclass
class ViewState:
    """Interactive state of the dashboard: selection, view, scroll offset and help overlay."""

    selected: int = 0
    tab: int = 0
    scroll: int = 0
    show_help: bool = False

    def apply(self, key: str, task_count: int, page: int = 10) -> bool:
        """Apply one keypress; returns True when the user asked to quit."""
        if key == "?":
            self.show_help = not self.show_help
            self.scroll = 0
            return False
        if key == "\x1b":
            self.show_help = False
            return False
        page = max(1, page)
        scroll_keys = {
            "PGDN": self.scroll + page,
            " ": self.scroll + page,
            "PGUP": self.scroll - page,
            "b": self.scroll - page,
            "J": self.scroll + 1,
            "K": self.scroll - 1,
            "HOME": 0,
            "g": 0,
            "END": _SCROLL_END,
            "G": _SCROLL_END,
        }
        if key in scroll_keys:
            self.scroll = max(0, scroll_keys[key])
            return False
        selected, tab, quit_now = _apply_key(key, self.selected, self.tab, task_count)
        if (selected, tab) != (self.selected, self.tab):
            self.scroll = 0
            self.show_help = False
        self.selected, self.tab = selected, tab
        return quit_now

    def clamp(self, scroll_info: dict[str, int]) -> None:
        if "max_scroll" in scroll_info:
            self.scroll = min(self.scroll, scroll_info["max_scroll"])


def _initial_selection(snap: RunSnapshot, task_slug: str | None) -> int:
    if task_slug:
        for i, t in enumerate(snap.tasks):
            if t.slug == task_slug:
                return i
    return 0


def render_once(
    run_dir: Path,
    *,
    tab: str = "spec",
    task_slug: str | None = None,
    logs: Sequence[str] = (),
    console: Console | None = None,
) -> None:
    """Render one full unclipped dashboard snapshot to `console`."""
    target_console = console or _make_console()
    snap = load_run_snapshot(run_dir)
    width = target_console.width or 140
    target_console.print(
        build_dashboard(
            snap,
            selected_index=_initial_selection(snap, task_slug),
            active_tab=tab,
            logs=logs,
            live_mode=False,
            interactive=False,
            width=width,
            stacked=True,
        )
    )


def watch_run(
    run_dir: Path,
    *,
    tab: str = "spec",
    task_slug: str | None = None,
    refresh_seconds: float = 0.25,
) -> int:
    """Watch a factory run directory interactively in an alternate-screen Rich Live view."""
    console = _make_console()
    keys = KeyReader()
    if not sys.stdout.isatty() or not keys.available:
        render_once(run_dir, tab=tab, task_slug=task_slug, console=console)
        return 0

    snap = load_run_snapshot(run_dir)
    state = ViewState(
        selected=_initial_selection(snap, task_slug),
        tab=INSPECTOR_TABS.index(tab) if tab in INSPECTOR_TABS else 0,
    )
    scroll_info: dict[str, int] = {}
    spinner_idx = 0

    def frame() -> RenderableType:
        return build_dashboard(
            snap,
            selected_index=state.selected,
            active_tab=INSPECTOR_TABS[state.tab],
            live_mode=True,
            interactive=True,
            spinner_idx=spinner_idx,
            width=console.size.width,
            height=console.size.height,
            scroll=state.scroll,
            show_help=state.show_help,
            scroll_info=scroll_info,
        )

    with keys, Live(frame(), console=console, screen=True, auto_refresh=False) as live:
        state.clamp(scroll_info)
        last_poll = time.monotonic()
        while True:
            key = keys.read()
            changed = False
            if key is not None:
                if state.apply(key, len(snap.tasks), scroll_info.get("page", 10)):
                    break
                changed = True
                if key in ("r", "R"):
                    snap = load_run_snapshot(run_dir)
                    last_poll = time.monotonic()
            now = time.monotonic()
            if now - last_poll >= refresh_seconds:
                snap = load_run_snapshot(run_dir)
                spinner_idx += 1
                last_poll = now
                changed = True
            if changed:
                live.update(frame(), refresh=True)
                state.clamp(scroll_info)
            time.sleep(0.03)
    return 0


class _LogCapture(io.TextIOBase):
    """Thread-safe stream tee capturing recent lines for the live TUI log view."""

    def __init__(self, maxlen: int = 500) -> None:
        self._lock = threading.Lock()
        self._lines: deque[str] = deque(maxlen=maxlen)
        self._partial = ""

    def write(self, s: str) -> int:
        with self._lock:
            self._partial += s
            while "\n" in self._partial:
                line, self._partial = self._partial.split("\n", 1)
                clean = line.strip()
                if clean:
                    self._lines.append(clean)
        return len(s)

    def flush(self) -> None:
        return None

    def snapshot(self) -> list[str]:
        with self._lock:
            items = list(self._lines)
            if self._partial.strip():
                items.append(self._partial.strip())
            return items


def run_with_tui(run_dir: Path, work_fn: Callable[[], int]) -> int:
    """Execute `work_fn` while driving a live Rich TUI when attached to a TTY."""
    if not sys.stdout.isatty():
        return work_fn()

    orig_stdout = sys.stdout
    tui_console = _make_console(orig_stdout)
    capture = _LogCapture()
    result_box: dict[str, Any] = {"rc": 1, "exc": None}

    def _runner() -> None:
        with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
            try:
                result_box["rc"] = work_fn()
            except BaseException as exc:  # pragma: no cover - surfaced after Live exits
                result_box["exc"] = exc

    worker = threading.Thread(target=_runner, daemon=True)
    worker.start()

    # Start on the log view so live activity is visible immediately.
    state = ViewState(tab=INSPECTOR_TABS.index("log"))
    scroll_info: dict[str, int] = {}
    spinner_idx = 0
    keys = KeyReader()
    has_tty_in = keys.available
    snap = load_run_snapshot(run_dir)

    def frame() -> RenderableType:
        return build_dashboard(
            snap,
            selected_index=state.selected,
            active_tab=INSPECTOR_TABS[state.tab],
            logs=capture.snapshot(),
            live_mode=True,
            interactive=has_tty_in,
            spinner_idx=spinner_idx,
            width=tui_console.size.width,
            height=tui_console.size.height,
            scroll=state.scroll,
            show_help=state.show_help,
            pipeline_running=True,
            scroll_info=scroll_info,
        )

    with keys, Live(frame(), console=tui_console, screen=True, auto_refresh=False) as live:
        while worker.is_alive():
            if has_tty_in:
                key = keys.read()
                while key is not None:
                    state.apply(key, len(snap.tasks), scroll_info.get("page", 10))
                    key = keys.read()
            snap = load_run_snapshot(run_dir)
            spinner_idx += 1
            live.update(frame(), refresh=True)
            state.clamp(scroll_info)
            time.sleep(0.2)

    worker.join()
    if result_box["exc"] is not None:
        raise result_box["exc"]

    render_once(run_dir, tab="spec", logs=capture.snapshot(), console=tui_console)
    return int(result_box["rc"])
