import shutil
import sys
import sysconfig
from pathlib import Path

from task_factory.profile.profiler import profile_repository


def _pytest_bin() -> str:
    # The pytest launcher lives in the interpreter's scripts dir, which is not
    # next to python.exe on a non-venv Windows install (it is <prefix>/Scripts).
    for scripts in (sysconfig.get_path("scripts"), str(Path(sys.executable).parent)):
        found = shutil.which("pytest", path=scripts)
        if found:
            return found
    raise RuntimeError("pytest executable not found next to the running interpreter")


def test_profile_repository_green_and_flaky_quarantine(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    counter_file = tmp_path / "counter.txt"
    counter_file.write_text("0")

    (repo / "tests" / "test_sample.py").write_text(
        f"""from pathlib import Path

def test_stable():
    assert True

def test_flaky():
    p = Path({str(counter_file)!r})
    n = int(p.read_text()) + 1
    p.write_text(str(n))
    assert n != 2
"""
    )

    out_dir = tmp_path / "profile_out"
    report = profile_repository(
        repo_path=repo,
        out_dir=out_dir,
        pytest_bin=_pytest_bin(),
        runs=3,
    )
    assert report.baseline_green is True
    assert any("test_stable" in t for t in report.stable_passing)
    assert any("test_flaky" in t for t in report.flaky_quarantined)
    assert report.failing_tests == []
    assert (out_dir / "profile.json").exists()
    assert (out_dir / "pass_to_pass.json").exists()


def test_profile_repository_fails_when_test_always_fails(tmp_path: Path) -> None:
    repo = tmp_path / "repo_fail"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_fail.py").write_text(
        """def test_ok():
    assert True

def test_broken():
    assert False
"""
    )

    report = profile_repository(
        repo_path=repo,
        out_dir=tmp_path / "profile_fail",
        pytest_bin=_pytest_bin(),
        runs=2,
    )
    assert report.baseline_green is False
    assert any("test_broken" in t for t in report.failing_tests)
