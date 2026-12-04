import json
from pathlib import Path

from task_factory.cli import build_parser, main


def test_cli_parser_run_and_validate() -> None:
    parser = build_parser()
    run_args = parser.parse_args(["run", "--repo", "/tmp/click", "--commit", "a" * 40, "--n", "5", "--seed", "7", "--resume"])
    assert run_args.command == "run"
    assert run_args.n == 5
    assert run_args.seed == 7
    assert run_args.resume is True

    val_args = parser.parse_args(["validate", "--task", "/tmp/task", "--out", "/tmp/out"])
    assert val_args.command == "validate"
    assert val_args.task == "/tmp/task"

    rep_args = parser.parse_args(["report", "--out", "/tmp/run"])
    assert rep_args.command == "report"
    assert rep_args.out == "/tmp/run"


def test_cli_report_command(tmp_path: Path) -> None:
    ev_dir = tmp_path / "evidence"
    ev_dir.mkdir(parents=True)
    (ev_dir / "t1.json").write_text(
        json.dumps(
            {
                "task_name": "t1",
                "base_commit": "a" * 40,
                "valid": True,
                "gates": [{"gate": "G1_nop", "passed": True, "detail": "ok", "metrics": {}}],
            }
        )
    )
    dest = tmp_path / "OUT.md"
    rc = main(["report", "--out", str(tmp_path), "--dest", str(dest)])
    assert rc == 0
    assert "t1" in dest.read_text()


def test_cli_run_resume_reuses_persisted_stages(tmp_path: Path, monkeypatch, make_repos) -> None:
    repos = make_repos({"src/click/core.py": "class Command:\n    pass\n"})
    repo = repos.clone

    out = tmp_path / "run"
    (out / "profile").mkdir(parents=True)
    (out / "evidence").mkdir(parents=True)
    (out / "profile" / "pass_to_pass.json").write_text(json.dumps(["tests/test_ok.py::test_a"]))
    prop = {
        "task_slug": "new-opt",
        "title": "New option",
        "bucket": "new_rule",
        "summary": "Add new option",
        "target_files": ["src/click/core.py"],
        "new_symbols": ["new_opt"],
        "requirements": ["R1: add option"],
    }
    (out / "proposals.json").write_text(json.dumps([prop]))
    (out / "selected_proposals.json").write_text(json.dumps([prop]))
    (out / "evidence" / "new-opt.json").write_text(
        json.dumps({"task_name": "new-opt", "base_commit": "a" * 40, "valid": True, "gates": []})
    )

    monkeypatch.setenv("MODEL_NAME", "test-model")
    rc = main(["run", "--repo", str(repo), "--commit", repos.base_commit, "--n", "1", "--out", str(out), "--resume"])
    assert rc == 0
    summary = json.loads((out / "run_summary.json").read_text())
    assert summary["validated"] == ["new-opt"]
    assert summary["model"] == "test-model"
    assert summary["llm_calls"] == []
    assert (out / "REPORT.md").exists()
    corpus_meta = json.loads((out / "novelty_corpus.json").read_text())
    assert corpus_meta["upstream_ref"] == "origin/main"
    assert corpus_meta["base_commit"] == repos.base_commit


def test_cli_run_aborts_when_novelty_corpus_unavailable(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "plain"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "core.py").write_text("x = 1\n")
    out = tmp_path / "run"
    (out / "profile").mkdir(parents=True)
    (out / "profile" / "pass_to_pass.json").write_text("[]")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    rc = main(["run", "--repo", str(repo), "--commit", "a" * 40, "--n", "1", "--out", str(out), "--resume"])
    assert rc == 1
    assert not (out / "proposals.json").exists()
