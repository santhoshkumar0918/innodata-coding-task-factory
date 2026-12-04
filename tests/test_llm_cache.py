import json
import subprocess
from pathlib import Path

import pytest
from pydantic import BaseModel

from task_factory import cli
from task_factory.cli import main
from task_factory.llm.cache import CachingBackend, ReplayMiss, replay_config, request_key
from task_factory.llm.client import LLMConfig, generate_structured

CFG = LLMConfig(base_url="http://localhost:11434/v1", api_key="secret-key", model="m1", seed=7)

PROPOSAL = {
    "task_slug": "new-opt",
    "title": "New option",
    "bucket": "new_rule",
    "summary": "Add new option",
    "target_files": ["src/click/core.py"],
    "new_symbols": ["new_opt"],
    "requirements": ["R1: add option"],
}


class _Counting:
    def __init__(self, reply: str = '{"ok": true}') -> None:
        self.reply = reply
        self.calls = 0

    def complete(self, *, system: str, user: str) -> str:
        self.calls += 1
        return self.reply


def test_request_key_is_stable_and_sensitive() -> None:
    k = request_key(config=CFG, system="s", user="u")
    assert k == request_key(config=CFG, system="s", user="u")
    assert k != request_key(config=CFG, system="s", user="u2")
    assert k != request_key(config=LLMConfig(base_url="x", api_key="y", model="m2", seed=7), system="s", user="u")
    assert k != request_key(config=LLMConfig(base_url="x", api_key="y", model="m1", seed=8), system="s", user="u")
    # Endpoint and key are not part of the request identity.
    other_endpoint = LLMConfig(base_url="other", api_key="other", model="m1", seed=7)
    assert k == request_key(config=other_endpoint, system="s", user="u")


def test_record_then_replay_without_model(tmp_path: Path) -> None:
    inner = _Counting()
    rec = CachingBackend(cache_dir=tmp_path, config=CFG, mode="record", inner=inner)
    assert rec.complete(system="s", user="u") == '{"ok": true}'
    assert rec.complete(system="s", user="u") == '{"ok": true}'
    assert inner.calls == 1
    assert (rec.hits, rec.misses) == (1, 1)

    stored = "".join(p.read_text() for p in tmp_path.glob("*.json"))
    assert "secret-key" not in stored
    assert "localhost" not in stored

    cfg = replay_config(tmp_path)
    assert (cfg.model, cfg.seed, cfg.temperature) == ("m1", 7, CFG.temperature)
    rep = CachingBackend(cache_dir=tmp_path, config=cfg, mode="replay")
    assert rep.complete(system="s", user="u") == '{"ok": true}'
    with pytest.raises(ReplayMiss, match="diverged"):
        rep.complete(system="s", user="different")


def test_replay_rejects_wrong_model_and_non_cache_dir(tmp_path: Path) -> None:
    CachingBackend(cache_dir=tmp_path / "c", config=CFG, mode="record", inner=_Counting())
    other = LLMConfig(base_url="x", api_key="y", model="m2")
    with pytest.raises(ReplayMiss, match="recorded with model"):
        CachingBackend(cache_dir=tmp_path / "c", config=other, mode="replay")
    with pytest.raises(ReplayMiss, match="not an LLM cache"):
        replay_config(tmp_path / "empty")


def test_record_refuses_cache_with_different_settings(tmp_path: Path) -> None:
    CachingBackend(cache_dir=tmp_path, config=CFG, mode="record", inner=_Counting())
    other = LLMConfig(base_url="x", api_key="y", model="m2")
    with pytest.raises(ValueError, match="different settings"):
        CachingBackend(cache_dir=tmp_path, config=other, mode="record", inner=_Counting())


def test_empty_replies_are_not_cached(tmp_path: Path) -> None:
    inner = _Counting(reply="  ")
    rec = CachingBackend(cache_dir=tmp_path, config=CFG, mode="record", inner=inner)
    rec.complete(system="s", user="u")
    rec.complete(system="s", user="u")
    assert inner.calls == 2
    assert [p.name for p in tmp_path.glob("*.json")] == ["manifest.json"]


def test_generate_structured_replays_including_retries(tmp_path: Path) -> None:
    class _BadThenGood:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, *, system: str, user: str) -> str:
            self.calls += 1
            return "not json" if self.calls == 1 else '{"items": ["a"]}'

    class Out(BaseModel):
        items: list[str]

    rec = CachingBackend(cache_dir=tmp_path, config=CFG, mode="record", inner=_BadThenGood())
    first = generate_structured(backend=rec, config=CFG, system="s", user="u", schema=Out, prompt_version="v")
    rep = CachingBackend(cache_dir=tmp_path, config=replay_config(tmp_path), mode="replay")
    again = generate_structured(backend=rep, config=CFG, system="s", user="u", schema=Out, prompt_version="v")
    assert first == again == Out(items=["a"])
    assert rep.hits == 2  # the invalid first reply and the retry are both replayed


def _seed_run_dir(out: Path, *, with_evidence: bool = True) -> None:
    (out / "profile").mkdir(parents=True)
    (out / "profile" / "pass_to_pass.json").write_text(json.dumps(["tests/test_ok.py::test_a"]))
    (out / "selected_proposals.json").write_text(json.dumps([PROPOSAL]))
    if with_evidence:
        (out / "evidence").mkdir(parents=True)
        (out / "evidence" / "new-opt.json").write_text(
            json.dumps({"task_name": "new-opt", "base_commit": "a" * 40, "valid": True, "gates": []})
        )


def _git(cwd: Path, *args: str) -> str:
    ident = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", *ident, *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def _click_like_clone(tmp_path: Path) -> tuple[Path, str]:
    """A git clone (with an `origin` upstream) containing a tiny src/click package."""
    upstream = tmp_path / "upstream"
    (upstream / "src" / "click").mkdir(parents=True)
    (upstream / "src" / "click" / "core.py").write_text("class Command:\n    pass\n")
    _git(upstream, "init", "-q", "-b", "main")
    _git(upstream, "add", "-A")
    _git(upstream, "commit", "-q", "-m", "base")
    base = _git(upstream, "rev-parse", "HEAD")
    _git(tmp_path, "clone", "-q", str(upstream), str(tmp_path / "repo"))
    return tmp_path / "repo", base


def test_cli_run_records_then_replays_without_api(tmp_path: Path, monkeypatch) -> None:
    repo, base = _click_like_clone(tmp_path)

    def _run(out: Path, *extra: str) -> int:
        return main(["run", "--repo", str(repo), "--commit", base, "--n", "1", "--out", str(out), "--resume", *extra])

    calls = {"n": 0}

    class _FakeOpenAI:
        def __init__(self, config: LLMConfig) -> None:
            self.config = config

        def complete(self, *, system: str, user: str) -> str:
            calls["n"] += 1
            return json.dumps({"proposals": [PROPOSAL]})

    monkeypatch.setattr(cli, "OpenAIChatBackend", _FakeOpenAI)
    monkeypatch.setenv("MODEL_NAME", "rec-model")

    # Record (default): the proposal call goes to the model and into <out>/llm_cache.
    rec_out = tmp_path / "rec"
    _seed_run_dir(rec_out)
    assert _run(rec_out) == 0
    assert calls["n"] == 1
    assert json.loads((rec_out / "run_summary.json").read_text())["llm_cache"]["mode"] == "record"

    # Replay into a fresh run dir with no model configured and no usable client.
    class _Boom:
        def __init__(self, config: LLMConfig) -> None:
            raise AssertionError("replay must not construct a model client")

    monkeypatch.setattr(cli, "OpenAIChatBackend", _Boom)
    monkeypatch.delenv("MODEL_NAME")
    cache = rec_out / "llm_cache"
    rep_out = tmp_path / "rep"
    _seed_run_dir(rep_out)
    assert _run(rep_out, "--replay", str(cache)) == 0
    assert json.loads((rep_out / "proposals.json").read_text()) == json.loads((rec_out / "proposals.json").read_text())
    summary = json.loads((rep_out / "run_summary.json").read_text())
    assert summary["model"] == "rec-model"
    assert summary["llm_cache"] == {"mode": "replay", "dir": str(cache), "hits": 1, "misses": 0}

    # A diverged run (different repo content -> different prompt) aborts with exit code 2.
    (repo / "src" / "click" / "core.py").write_text("class Command:\n    pass\n\n\ndef extra():\n    pass\n")
    div_out = tmp_path / "div"
    _seed_run_dir(div_out)
    assert _run(div_out, "--replay", str(cache)) == 2
