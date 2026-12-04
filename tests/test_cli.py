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


def test_validate_alignment_gate_uses_judge_unless_skipped(tmp_path: Path, monkeypatch) -> None:
    from task_factory import cli
    from task_factory.harbor.package import HarborTaskSpec, write_harbor_package

    tdir = write_harbor_package(
        HarborTaskSpec(
            name="innodata/sample",
            description="Sample",
            instruction_md="# Feature\n1. Support new_flag.\n",
            base_commit="a" * 40,
            repository="https://github.com/pallets/click",
            license_spdx="BSD-3-Clause",
            patch_diff="diff --git a/x.py b/x.py\n",
            feature_test_code="def test_new_flag():\n    assert True\n",
            fail_to_pass=["test_feature.py::test_new_flag"],
            pass_to_pass=[],
        ),
        tmp_path / "task",
    )
    monkeypatch.setenv("MODEL_NAME", "author-m")
    monkeypatch.setenv("JUDGE_MODEL", "judge-m")

    class _FakeBackend:
        def __init__(self, config) -> None:
            self.config = config

        def complete(self, *, system: str, user: str) -> str:
            return json.dumps(
                {"aligned": True, "unmapped_requirements": [], "under_specified_assertions": [], "reason": "ok"}
            )

    monkeypatch.setattr(cli, "OpenAIChatBackend", _FakeBackend)
    judged = cli._run_alignment_gate(tdir, skip_llm_judge=False)
    assert judged.passed is True
    assert judged.metrics["llm_judged"] is True
    assert judged.metrics["judge_model"] == "judge-m"
    assert judged.metrics["judge_independent_of_author"] is True

    skipped = cli._run_alignment_gate(tdir, skip_llm_judge=True)
    assert skipped.passed is True
    assert skipped.metrics["llm_judged"] is False

    # Same model family warns by default and fails closed with strict_judge=True.
    monkeypatch.setenv("MODEL_NAME", "gemini-flash-lite-latest")
    monkeypatch.setenv("JUDGE_MODEL", "gemini-2.5-pro")
    warned = cli._run_alignment_gate(tdir, skip_llm_judge=False, strict_judge=False)
    assert warned.passed is True
    assert warned.metrics["judge_independent_of_author"] is False

    strict_fail = cli._run_alignment_gate(tdir, skip_llm_judge=False, strict_judge=True)
    assert strict_fail.passed is False
    assert strict_fail.metrics["judge_independent_of_author"] is False
    assert "strict-judge" in strict_fail.detail
