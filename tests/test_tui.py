"""Tests for the Rich TUI dashboard, snapshot loader, and CLI integration."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

from rich.console import Console

from task_factory import tui
from task_factory.cli import build_parser, main
from task_factory.harbor.package import HarborTaskSpec, write_harbor_package
from task_factory.tui import (
    INSPECTOR_TABS,
    KeyReader,
    _apply_key,
    _display_path,
    _make_console,
    build_dashboard,
    extract_patch_from_solve_sh,
    load_run_snapshot,
    render_once,
)


def _seed_rich_run(run_dir: Path) -> Path:
    (run_dir / "profile").mkdir(parents=True)
    (run_dir / "evidence").mkdir(parents=True)
    (run_dir / "profile" / "pass_to_pass.json").write_text(json.dumps(["tests/test_ok.py::test_a", "tests/test_ok.py::test_b"]))
    (run_dir / "repo_map.json").write_text(json.dumps({"modules": [{"name": "core"}, {"name": "formatting"}], "symbols": ["Command", "Option", "HelpFormatter"]}))
    (run_dir / "novelty_corpus.json").write_text(
        json.dumps({"base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "upstream_ref": "origin/main", "upstream_sha": "08b803cf32ceb2ae6a772c62d5da42757a897d44"})
    )

    selected = [
        {
            "task_slug": "add-strict-option-conflict-rule",
            "title": "Strict option conflicts",
            "bucket": "new_rule",
            "summary": "Reject mutually exclusive CLI options.",
            "target_files": ["src/click/core.py"],
            "new_symbols": ["conflicts_with"],
            "requirements": ["1. Add conflicts_with option parameter."],
        },
        {
            "task_slug": "markdown-help-formatter",
            "title": "Markdown help formatting",
            "bucket": "output_formatting",
            "summary": "Render CLI help as Markdown.",
            "target_files": ["src/click/formatting.py"],
            "new_symbols": ["MarkdownHelpFormatter"],
            "requirements": ["1. Support MarkdownHelpFormatter."],
        },
    ]
    rejected = [
        {"task_slug": "dup-rule", "bucket": "new_rule", "gate": "G8_variation", "reason": "Bucket new_rule already covered"},
        {"task_slug": "existing-envvar", "bucket": "config_defaults", "gate": "G7_novelty", "reason": "Symbol already in src/click/core.py"},
    ]
    (run_dir / "proposals.json").write_text(json.dumps(selected + [{"task_slug": "dup-rule", "title": "Dup", "bucket": "new_rule", "summary": "Dup", "target_files": ["src/click/core.py"], "new_symbols": ["dup"], "requirements": ["1. Dup"]}]))
    (run_dir / "selected_proposals.json").write_text(json.dumps(selected))
    (run_dir / "rejected_candidates.json").write_text(json.dumps(rejected))

    write_harbor_package(
        HarborTaskSpec(
            name="innodata/add-strict-option-conflict-rule",
            description="Reject mutually exclusive CLI options.",
            instruction_md="# Strict Option Conflicts\n\n1. Support `conflicts_with` on `click.Option`.\n2. Raise `UsageError` when conflicting options are passed.\n",
            base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
            repository="https://github.com/pallets/click",
            license_spdx="BSD-3-Clause",
            patch_diff="diff --git a/src/click/core.py b/src/click/core.py\n--- a/src/click/core.py\n+++ b/src/click/core.py\n@@ -1,1 +1,2 @@\n+# strict conflict check\n",
            feature_test_code="def test_conflict_rule():\n    assert True\n",
            fail_to_pass=["test_feature.py::test_conflict_rule"],
            pass_to_pass=["tests/test_ok.py::test_a"],
        ),
        run_dir / "tasks" / "add-strict-option-conflict-rule",
    )

    (run_dir / "evidence" / "add-strict-option-conflict-rule.json").write_text(
        json.dumps(
            {
                "task_name": "add-strict-option-conflict-rule",
                "base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
                "valid": True,
                "gates": [
                    {"gate": "G1_nop", "passed": True, "detail": "reward=0.0", "metrics": {"reward": 0.0, "p2p_exit": 0}},
                    {"gate": "G2_oracle", "passed": True, "detail": "reward=1.0", "metrics": {"reward": 1.0, "f2p_passed": 6, "f2p_total": 6}},
                    {"gate": "G3_mutation", "passed": True, "detail": "13/15", "metrics": {"score": 0.8667, "killed": 13, "total": 15}},
                    {"gate": "G4_spec_alignment", "passed": True, "detail": "ok", "metrics": {"llm_judged": True, "judge_model": "judge-m"}},
                    {"gate": "G5_flakiness", "passed": True, "detail": "3/3 identical", "metrics": {"runs": 3}},
                    {"gate": "G6_hygiene", "passed": True, "detail": "clean", "metrics": {}},
                ],
            }
        )
    )
    (run_dir / "evidence" / "markdown-help-formatter.json").write_text(
        json.dumps(
            {
                "task_name": "markdown-help-formatter",
                "base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
                "valid": False,
                "gates": [
                    {"gate": "G1_nop", "passed": True, "detail": "reward=0.0", "metrics": {"reward": 0.0}},
                    {"gate": "G2_oracle", "passed": False, "detail": "reward=0.5", "metrics": {"reward": 0.5, "f2p_passed": 3, "f2p_total": 6}},
                ],
            }
        )
    )
    (run_dir / "run_summary.json").write_text(
        json.dumps(
            {
                "base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
                "model": "gemini-flash-lite-latest",
                "requested": 5,
                "selected": 2,
                "rejected": 2,
                "author_failures": [],
                "validated": ["add-strict-option-conflict-rule"],
                "llm_calls": [{"model": "gemini-flash-lite-latest", "prompt_version": "author-v1:spec"}],
                "llm_cache": {"mode": "record", "dir": str(run_dir / "llm_cache"), "hits": 1, "misses": 0},
            }
        )
    )
    return run_dir


def test_load_run_snapshot_handles_empty_and_complete_runs(tmp_path: Path) -> None:
    empty = load_run_snapshot(tmp_path / "missing")
    assert empty.p2p_count == 0
    assert empty.tasks == []
    assert empty.status == "waiting"

    run_dir = _seed_rich_run(tmp_path / "run")
    snap = load_run_snapshot(run_dir)
    assert snap.model == "gemini-flash-lite-latest"
    assert snap.p2p_count == 2
    assert snap.map_modules == 2
    assert snap.map_symbols == 3
    assert snap.proposed_count == 3
    assert len(snap.rejected) == 2
    assert snap.cache_mode == "record"
    assert len(snap.tasks) == 2
    first, second = snap.tasks
    assert first.slug == "add-strict-option-conflict-rule"
    assert first.valid is True
    assert first.bucket == "new_rule"
    assert "G3_mutation" in first.gates
    assert second.slug == "markdown-help-formatter"
    assert second.valid is False


def test_extract_patch_from_solve_sh_unwraps_heredoc() -> None:
    solve = "#!/usr/bin/env bash\nset -euo pipefail\ngit apply -p1 << 'EOF'\ndiff --git a/x.py b/x.py\n+x = 1\nEOF\n"
    assert extract_patch_from_solve_sh(solve) == "diff --git a/x.py b/x.py\n+x = 1"


def test_build_dashboard_renders_all_tabs_cleanly(tmp_path: Path) -> None:
    run_dir = _seed_rich_run(tmp_path / "run")
    snap = load_run_snapshot(run_dir)

    for tab in INSPECTOR_TABS:
        buf = io.StringIO()
        console = Console(file=buf, width=140, height=40, force_terminal=False, color_system=None)
        renderable = build_dashboard(
            snap,
            selected_index=0,
            active_tab=tab,
            logs=["[Stage 5] Authoring add-strict-option-conflict-rule...", "[Stage 6] Validating in Docker..."],
        )
        console.print(renderable)
        rendered = buf.getvalue()
        assert "INNODATA" in rendered
        assert "add-strict-option-conflict-rule" in rendered
        assert "gemini-flash-lite-latest" in rendered
        if tab == "guards":
            assert "dup-rule" in rendered
            assert "G8_variation" in rendered


def test_cli_tui_subcommand_and_run_tui_flag(tmp_path: Path, monkeypatch, make_repos) -> None:
    parser = build_parser()
    tui_args = parser.parse_args(["tui", "--out", "/tmp/run", "--once", "--tab", "diff", "--task", "slug-1"])
    assert tui_args.command == "tui"
    assert tui_args.once is True
    assert tui_args.tab == "diff"
    assert tui_args.task == "slug-1"

    run_args = parser.parse_args(["run", "--repo", "/tmp/r", "--commit", "a" * 40, "--tui"])
    assert run_args.tui is True

    run_dir = _seed_rich_run(tmp_path / "run")
    out_buf = io.StringIO()
    console = Console(file=out_buf, width=130, height=38, force_terminal=False, color_system=None)
    render_once(run_dir, tab="spec", task_slug="add-strict-option-conflict-rule", console=console)
    assert "Strict Option Conflicts" in out_buf.getvalue()

    assert main(["tui", "--out", str(run_dir), "--once"]) == 0
    assert main(["tui", "--out", str(tmp_path / "nonexistent"), "--once"]) == 0

    # Verify `factory run --tui` executes pipeline cleanly and preserves exit code.
    repos = make_repos({"src/click/core.py": "class Command:\n    pass\n"})
    resumed = tmp_path / "resumed"
    (resumed / "profile").mkdir(parents=True)
    (resumed / "evidence").mkdir(parents=True)
    (resumed / "profile" / "pass_to_pass.json").write_text(json.dumps(["tests/test_ok.py::test_a"]))
    prop = {
        "task_slug": "new-opt",
        "title": "New option",
        "bucket": "new_rule",
        "summary": "Add new option",
        "target_files": ["src/click/core.py"],
        "new_symbols": ["new_opt"],
        "requirements": ["R1: add option"],
    }
    (resumed / "proposals.json").write_text(json.dumps([prop]))
    (resumed / "selected_proposals.json").write_text(json.dumps([prop]))
    (resumed / "evidence" / "new-opt.json").write_text(
        json.dumps({"task_name": "new-opt", "base_commit": repos.base_commit, "valid": True, "gates": []})
    )
    monkeypatch.setenv("MODEL_NAME", "test-model")
    rc = main(["run", "--repo", str(repos.clone), "--commit", repos.base_commit, "--n", "1", "--out", str(resumed), "--resume", "--tui"])
    assert rc == 0
    assert json.loads((resumed / "run_summary.json").read_text())["validated"] == ["new-opt"]


class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True


class _FakeMsvcrt:
    """Stand-in for Windows `msvcrt` that replays a queue of wide characters."""

    def __init__(self, chars: str) -> None:
        self._chars = list(chars)

    def kbhit(self) -> bool:
        return bool(self._chars)

    def getwch(self) -> str:
        return self._chars.pop(0)


def test_key_reader_unavailable_when_stdin_is_not_a_tty() -> None:
    reader = KeyReader(stdin=io.StringIO("j"))
    assert reader.available is False
    with reader:
        assert reader.read() is None


def test_key_reader_windows_maps_plain_keys_and_arrows(monkeypatch) -> None:
    # 'j', Tab, then Up/Down/Right/Left as Windows console scan codes ('\xe0' / '\x00' prefixes).
    fake = _FakeMsvcrt("j\t\xe0H\xe0P\x00M\x00K")
    monkeypatch.setattr(tui, "msvcrt", fake)
    reader = KeyReader(stdin=_FakeTTY())
    assert reader.backend == "msvcrt"
    with reader:
        keys = [reader.read() for _ in range(6)]
        assert reader.read() is None  # queue drained, non-blocking
    assert keys == ["j", "\t", "UP", "DOWN", "RIGHT", "LEFT"]
    # The mapped keys drive the same navigation as on POSIX.
    sel, tab, quit_now = _apply_key("DOWN", 0, 0, 3)
    assert (sel, tab, quit_now) == (1, 0, False)


def test_key_reader_windows_vt_escape_sequence(monkeypatch) -> None:
    monkeypatch.setattr(tui, "msvcrt", _FakeMsvcrt("\x1b[A"))
    with KeyReader(stdin=_FakeTTY()) as reader:
        assert reader.read() == "UP"


def test_key_reader_prefers_termios_on_posix(monkeypatch) -> None:
    monkeypatch.setattr(tui, "msvcrt", None)
    monkeypatch.setattr(tui, "termios", object())
    monkeypatch.setattr(tui, "tty", object())
    assert KeyReader(stdin=_FakeTTY()).backend == "termios"


def test_make_console_survives_legacy_codepage_pipe(tmp_path: Path) -> None:
    # A non-UTF-8 pipe/file (e.g. cp1252 on Windows) used to raise UnicodeEncodeError.
    target = tmp_path / "out.txt"
    with open(target, "w", encoding="cp1252") as stream:
        console = _make_console(stream)
        console.print("⚡ ✓ █ snapshot")
    assert "⚡" in target.read_text(encoding="utf-8")


def test_make_console_replaces_glyphs_on_legacy_codepage_tty(tmp_path: Path) -> None:
    class _Cp1252TTY(io.TextIOWrapper):
        def isatty(self) -> bool:
            return True

    raw = open(tmp_path / "tty.txt", "wb")
    stream = _Cp1252TTY(raw, encoding="cp1252")
    _make_console(stream)
    assert stream.errors == "replace"
    stream.write("⚡ ok\n")  # must not raise
    stream.close()


def test_display_path_relative_inside_cwd_and_shortened_outside(tmp_path: Path) -> None:
    inside = tmp_path / "runs" / "latest"
    inside.mkdir(parents=True)
    assert _display_path(inside, cwd=tmp_path) == str(Path("runs", "latest"))
    outside = Path("/very/long/temp/root/scratchpad/tui_demo")
    assert _display_path(outside, cwd=tmp_path) == str(Path("…", "scratchpad", "tui_demo"))


def test_dashboard_labels_are_readable_and_clock_is_not_truncated(tmp_path: Path) -> None:
    run_dir = _seed_rich_run(tmp_path / "a" / "deeply" / "nested" / "run" / "directory" / "that" / "is" / "long")
    snap = load_run_snapshot(run_dir)
    buf = io.StringIO()
    console = Console(file=buf, width=150, height=60, force_terminal=False, color_system=None)
    render_once(run_dir, console=console)
    text = buf.getvalue()
    assert "regression tests" in text and "modules /" in text and "symbols" in text
    assert "p2p" not in text
    assert f"{len(snap.validated_slugs)}/{len(snap.tasks)} pass" in text
    assert f"target ({len(snap.tasks)} built)" in text
    footer = [line for line in text.splitlines() if "out:" in line][0]
    assert re.search(r"\d\d:\d\d:\d\d", footer), footer
