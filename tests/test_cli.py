from task_factory.cli import main


def test_cli_run_smoke(capsys) -> None:
    rc = main(["run", "--repo", "/tmp/click", "--commit", "abc", "--n", "5", "--seed", "1"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Pipeline not yet implemented" in out
