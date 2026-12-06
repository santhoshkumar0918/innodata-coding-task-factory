import json
from pathlib import Path

from task_factory.gates import solvability
from task_factory.gates.solvability import (
    DockerTestOutcome,
    check_alternative_solution_gate,
    check_solvability_gate,
)
from task_factory.harbor.package import HarborTaskSpec, write_harbor_package
from task_factory.llm.client import LLMConfig


def _seed_task(tmp_path: Path) -> Path:
    return write_harbor_package(
        HarborTaskSpec(
            name="innodata/solv-test",
            description="Sample",
            instruction_md="# Feature\n1. Add helper behavior in core.py.\n",
            base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
            repository="https://github.com/pallets/click",
            license_spdx="BSD-3-Clause",
            patch_diff="diff --git a/src/click/core.py b/src/click/core.py\n",
            feature_test_code="def test_x():\n    assert True\n",
            fail_to_pass=["test_feature.py::test_x"],
            pass_to_pass=[],
        ),
        tmp_path / "task",
    )


class _SolverBackend:
    def __init__(self, payloads: list[dict]) -> None:
        self.payloads = list(payloads)
        self.seen_users: list[str] = []

    def complete(self, *, system: str, user: str) -> str:
        self.seen_users.append(user)
        return json.dumps(self.payloads.pop(0))


def test_solvability_gate_balanced_trivial_and_unsolvable(tmp_path: Path, monkeypatch) -> None:
    tdir = _seed_task(tmp_path)
    monkeypatch.setattr(solvability, "_build_docker_image", lambda *a, **kw: None)
    monkeypatch.setattr(solvability, "_load_repo_context_from_image", lambda **kw: {"src/click/core.py": "class Command:\n    pass\n"})
    monkeypatch.setenv("MODEL_NAME", "gemini-flash-lite-latest")
    cfg = LLMConfig(base_url="http://x", api_key="k", model="other-family-model")

    edit_payload = {"edits": [{"path": "src/click/core.py", "search": "pass", "replace": "x = 1"}]}

    # 1. Balanced (2/3 solve) -> always passes
    outcomes = [
        DockerTestOutcome(True, 12, 0, 0, True, []),
        DockerTestOutcome(True, 15, 0, 0, True, []),
        DockerTestOutcome(True, 10, 0, 1, False, [{"test": "test_x", "reason": "AssertionError"}]),
    ]
    monkeypatch.setattr(solvability, "apply_edits_and_run_tests_in_docker", lambda **kw: outcomes.pop(0))
    backend = _SolverBackend([edit_payload, edit_payload, edit_payload])
    res_bal = check_solvability_gate(task_dir=tdir, k=3, backend=backend, config=cfg)
    assert res_bal.passed is True
    assert res_bal.metrics["flag"] == "balanced"
    assert res_bal.metrics["pass_rate"] == 0.6667
    assert res_bal.metrics["solver_independent_of_author"] is True
    # Must NEVER leak test_feature or solve.sh content to solver prompt
    assert all("def test_x" not in u and "solve.sh" not in u for u in backend.seen_users)

    # 2. Unsolvable (0/3) -> warning by default, fails with strict=True
    monkeypatch.setattr(
        solvability,
        "apply_edits_and_run_tests_in_docker",
        lambda **kw: DockerTestOutcome(True, 8, 0, 1, False, [{"test": "test_x", "reason": "AssertionError"}]),
    )
    res_unsolv_warn = check_solvability_gate(task_dir=tdir, k=2, strict=False, backend=_SolverBackend([edit_payload, edit_payload]), config=cfg)
    assert res_unsolv_warn.passed is True and res_unsolv_warn.metrics["flag"] == "unsolvable"
    assert "WARNING" in res_unsolv_warn.detail

    res_unsolv_strict = check_solvability_gate(task_dir=tdir, k=2, strict=True, backend=_SolverBackend([edit_payload, edit_payload]), config=cfg)
    assert res_unsolv_strict.passed is False and res_unsolv_strict.metrics["flag"] == "unsolvable"

    # 3. Trivial (K/K within <= 6 lines) -> flagged trivial, fails with strict=True
    monkeypatch.setattr(
        solvability,
        "apply_edits_and_run_tests_in_docker",
        lambda **kw: DockerTestOutcome(True, 2, 0, 0, True, []),
    )
    res_triv = check_solvability_gate(task_dir=tdir, k=2, strict=True, backend=_SolverBackend([edit_payload, edit_payload]), config=cfg)
    assert res_triv.passed is False and res_triv.metrics["flag"] == "trivial"


def test_alternative_solution_gate_passes_and_flags_overspecified(tmp_path: Path, monkeypatch) -> None:
    tdir = _seed_task(tmp_path)
    monkeypatch.setattr(solvability, "_build_docker_image", lambda *a, **kw: None)
    monkeypatch.setattr(solvability, "_load_repo_context_from_image", lambda **kw: {"src/click/core.py": "class Command:\n    pass\n"})
    cfg = LLMConfig(base_url="http://x", api_key="k", model="other-model")
    alt_payload = {
        "primary_approach": "Use a direct flag attribute on Command",
        "alternative_approach": "Store rules on a context dict and validate lazily",
        "edits": [{"file": "src/click/core.py", "search": "pass", "new_text": "rules = []"}],
    }

    monkeypatch.setattr(
        solvability,
        "apply_edits_and_run_tests_in_docker",
        lambda **kw: DockerTestOutcome(True, 10, 0, 0, True, []),
    )
    ok = check_alternative_solution_gate(task_dir=tdir, backend=_SolverBackend([alt_payload]), config=cfg)
    assert ok.passed is True and ok.metrics["over_specified_likely"] is False

    monkeypatch.setattr(
        solvability,
        "apply_edits_and_run_tests_in_docker",
        lambda **kw: DockerTestOutcome(
            True, 10, 0, 1, False, [{"test": "test_x", "reason": "AttributeError: '_rules' private attr expected"}]
        ),
    )
    warn = check_alternative_solution_gate(task_dir=tdir, strict=False, backend=_SolverBackend([alt_payload]), config=cfg)
    assert warn.passed is True and warn.metrics["over_specified_likely"] is True
    assert "test_x" in warn.detail
    assert check_alternative_solution_gate(task_dir=tdir, strict=True, backend=_SolverBackend([alt_payload]), config=cfg).passed is False
