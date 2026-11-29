from task_factory.cli import build_parser


def test_cli_parser_run_and_validate() -> None:
    parser = build_parser()
    run_args = parser.parse_args(["run", "--repo", "/tmp/click", "--commit", "a" * 40, "--n", "5", "--seed", "7"])
    assert run_args.command == "run"
    assert run_args.n == 5
    assert run_args.seed == 7

    val_args = parser.parse_args(["validate", "--task", "/tmp/task", "--out", "/tmp/out"])
    assert val_args.command == "validate"
    assert val_args.task == "/tmp/task"
