from pathlib import Path

import pytest
from harbor.models.task.config import TaskConfig

from task_factory.harbor.package import HarborTaskSpec, write_harbor_package
from task_factory.harbor.reward import compute_reward
from task_factory.harness.runner import classify_nop_failure_reasons, parse_harbor_run_logs


def test_compute_reward_matrix() -> None:
    assert compute_reward(p2p_exit=1, total_feature=5, failures=0, errors=0).reward == 0.0
    assert compute_reward(p2p_exit=1, total_feature=5, failures=0, errors=0).reason == "regression_failed"

    r_all = compute_reward(p2p_exit=0, total_feature=6, failures=0, errors=0)
    assert r_all.reward == 1.0
    assert r_all.reason == "all_feature_and_regression_passed"

    r_partial = compute_reward(p2p_exit=0, total_feature=6, failures=2, errors=0)
    assert r_partial.reward == 0.6667
    assert r_partial.reason == "feature_partial_4_of_6"

    r_empty = compute_reward(p2p_exit=0, total_feature=0, failures=0, errors=0)
    assert r_empty.reward is None
    assert r_empty.reason == "no_feature_tests"


def test_write_harbor_package_valid_and_hygienic(tmp_path: Path) -> None:
    spec = HarborTaskSpec(
        name="innodata/sample-feature",
        description="Sample feature",
        instruction_md="# Req\nAdd feature X.\n",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        repository="https://github.com/pallets/click",
        license_spdx="BSD-3-Clause",
        patch_diff="diff --git a/a.py b/a.py\n",
        feature_test_code="def test_x():\n    assert True\n",
        fail_to_pass=["test_feature.py::test_x"],
        pass_to_pass=["tests/test_basic.py::test_ok"],
    )
    out = write_harbor_package(spec, tmp_path / "pkg")

    assert (out / "instruction.md").exists()
    assert (out / "task.toml").exists()
    assert (out / "environment" / "Dockerfile").exists()
    assert (out / "solution" / "solve.sh").exists()
    assert (out / "tests" / "test.sh").exists()
    assert (out / "tests" / "fail_to_pass.json").exists()
    assert (out / "tests" / "pass_to_pass.json").exists()

    # Validate against Harbor 0.25.0 TaskConfig schema
    cfg = TaskConfig.model_validate_toml((out / "task.toml").read_text())
    assert cfg.metadata["base_commit"] == spec.base_commit
    assert cfg.metadata["difficulty"] == spec.difficulty
    assert cfg.metadata["category"] == spec.category
    assert cfg.metadata["tags"] == spec.tags
    assert set(spec.tags).issubset(set(cfg.task.keywords))

    dockerfile_text = (out / "environment" / "Dockerfile").read_text()
    assert "tests/" not in dockerfile_text
    assert "solution/" not in dockerfile_text
    assert "less" in dockerfile_text


def test_write_harbor_package_rejects_bad_inputs(tmp_path: Path) -> None:
    bad_commit = HarborTaskSpec(
        name="innodata/bad",
        description="Bad",
        instruction_md="x",
        base_commit="short",
        repository="https://github.com/pallets/click",
        license_spdx="BSD-3-Clause",
        patch_diff="",
        feature_test_code="",
        fail_to_pass=["t::a"],
        pass_to_pass=[],
    )
    with pytest.raises(ValueError, match="40-char"):
        write_harbor_package(bad_commit, tmp_path / "bad1")

    no_f2p = HarborTaskSpec(
        name="innodata/bad2",
        description="Bad2",
        instruction_md="x",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        repository="https://github.com/pallets/click",
        license_spdx="BSD-3-Clause",
        patch_diff="",
        feature_test_code="",
        fail_to_pass=[],
        pass_to_pass=[],
    )
    with pytest.raises(ValueError, match="fail_to_pass"):
        write_harbor_package(no_f2p, tmp_path / "bad2")


def _write_fake_run(base: Path, reward: str | None, stdout: str) -> Path:
    vdir = base / "trial_1" / "verifier"
    vdir.mkdir(parents=True, exist_ok=True)
    if reward is not None:
        (vdir / "reward.txt").write_text(reward)
    (vdir / "test-stdout.txt").write_text(stdout)
    return base


def test_parse_harbor_run_logs_distinguishes_valid_and_invalid_nop(tmp_path: Path) -> None:
    valid_nop = _write_fake_run(
        tmp_path / "nop_ok",
        "0.0\n",
        "P2P_EXIT=0\nF2P_PASSED=0 F2P_TOTAL=6 REWARD=0.0 REWARD_REASON=feature_partial_0_of_6\n",
    )
    res_ok = parse_harbor_run_logs(agent="nop", exit_code=0, output_dir=valid_nop)
    assert res_ok.valid is True
    assert res_ok.reward == 0.0

    # Regression failure gives reward 0.0, which MUST be rejected by G1!
    reg_fail_nop = _write_fake_run(
        tmp_path / "nop_reg_fail",
        "0.0\n",
        "P2P_EXIT=1\nREWARD_REASON=regression_failed\n",
    )
    res_bad = parse_harbor_run_logs(agent="nop", exit_code=0, output_dir=reg_fail_nop)
    assert res_bad.valid is False
    assert res_bad.reward == 0.0

    # Missing reward.txt (crash) must be rejected
    crashed = _write_fake_run(tmp_path / "nop_crash", None, "")
    res_crash = parse_harbor_run_logs(agent="nop", exit_code=1, output_dir=crashed)
    assert res_crash.valid is False
    assert res_crash.reward is None


def test_parse_harbor_run_logs_oracle(tmp_path: Path) -> None:
    valid_oracle = _write_fake_run(
        tmp_path / "oracle_ok",
        "1.0\n",
        "P2P_EXIT=0\nF2P_PASSED=6 F2P_TOTAL=6 REWARD=1.0 REWARD_REASON=all_feature_and_regression_passed\n",
    )
    res_ok = parse_harbor_run_logs(agent="oracle", exit_code=0, output_dir=valid_oracle)
    assert res_ok.valid is True
    assert res_ok.reward == 1.0

    partial_oracle = _write_fake_run(
        tmp_path / "oracle_partial",
        "0.8333\n",
        "P2P_EXIT=0\nF2P_PASSED=5 F2P_TOTAL=6 REWARD=0.8333 REWARD_REASON=feature_partial_5_of_6\n",
    )
    res_partial = parse_harbor_run_logs(agent="oracle", exit_code=0, output_dir=partial_oracle)
    assert res_partial.valid is False


def test_nop_failure_reason_classification(tmp_path: Path) -> None:
    good_xml = (
        '<testsuite tests="4" failures="4" errors="0">'
        '<testcase name="t1"><failure message="AssertionError">E   assert 1 == 2</failure></testcase>'
        '<testcase name="t2"><failure message="AttributeError: no attr foo">E   AttributeError</failure></testcase>'
        '<testcase name="t3"><failure message="ImportError: cannot import name \'PagedWriter\' from \'click._termui_impl\'">E   ImportError</failure></testcase>'
        '<testcase name="t4"><failure message="json.decoder.JSONDecodeError: Expecting value">E   JSONDecodeError</failure></testcase>'
        "</testsuite>"
    )
    ok, summary, counts = classify_nop_failure_reasons("P2P_EXIT=0\n", good_xml)
    assert ok is True
    assert counts == {"assertion_error": 1, "missing_attribute_or_option": 3}
    assert "assertion_error=1" in summary

    for label, err_msg in (
        ("import_error", "ImportError: cannot import name 'Foo'"),
        ("syntax_error", "SyntaxError: invalid syntax"),
        ("fixture_error", "fixture 'runner' not found"),
    ):
        bad_dir = _write_fake_run(
            tmp_path / f"bad_{label}",
            "0.0\n",
            "P2P_EXIT=0\nF2P_PASSED=0 F2P_TOTAL=1 REWARD=0.0 REWARD_REASON=feature_partial_0_of_1\n",
        )
        (bad_dir / "trial_1" / "verifier" / "feature_junit.xml").write_text(
            f'<testsuite tests="1" errors="1" failures="0"><testcase name="t"><error message="err">{err_msg}</error></testcase></testsuite>'
        )
        res = parse_harbor_run_logs(agent="nop", exit_code=0, output_dir=bad_dir)
        assert res.valid is False
        assert res.failure_reasons == {label: 1}
        assert label in (res.failure_detail or "")
