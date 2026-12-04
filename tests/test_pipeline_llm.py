import pytest
from pydantic import BaseModel

from task_factory.llm.client import (
    LLMCallRecord,
    LLMConfig,
    OpenAIChatBackend,
    generate_structured,
    model_family,
)


class _DemoSchema(BaseModel):
    answer: int


class _FakeBackend:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)

    def complete(self, *, system: str, user: str) -> str:
        return self._responses.pop(0)


def test_llm_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-val")
    monkeypatch.setenv("MODEL_NAME", "qwen2.5-coder:14b")
    monkeypatch.setenv("OLLAMA_NUM_CTX", "32768")
    cfg = LLMConfig.from_env(seed=9)
    assert cfg.base_url == "http://localhost:11434/v1"
    assert cfg.model == "qwen2.5-coder:14b"
    assert cfg.num_ctx == 32768
    assert cfg.seed == 9


def test_generate_structured_retries_and_logs_without_key() -> None:
    cfg = LLMConfig(base_url="http://localhost:11434/v1", api_key="do-not-log", model="m1")
    backend = _FakeBackend(["not json", '```json\n{"answer": 42}\n```'])
    records: list[LLMCallRecord] = []

    res = generate_structured(
        backend=backend,
        config=cfg,
        system="sys",
        user="usr",
        schema=_DemoSchema,
        prompt_version="v1",
        max_retries=3,
        on_record=records.append,
    )
    assert res.answer == 42
    assert len(records) == 1
    assert records[0].attempts == 2
    assert "do-not-log" not in repr(records[0])


def test_generate_structured_fails_closed_after_max_retries() -> None:
    cfg = LLMConfig(base_url="http://localhost:11434/v1", api_key="x", model="m1")
    backend = _FakeBackend(["bad", "still bad"])
    with pytest.raises(RuntimeError, match="failed schema validation"):
        generate_structured(
            backend=backend,
            config=cfg,
            system="sys",
            user="usr",
            schema=_DemoSchema,
            prompt_version="v1",
            max_retries=2,
        )


def test_openai_chat_backend_key_rotation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEYS", "k2,k3")
    cfg = LLMConfig(base_url="https://api.groq.com/openai/v1", api_key="k1", model="m1")
    backend = OpenAIChatBackend(cfg)
    assert backend._keys == ["k1", "k2", "k3"]
    assert backend._rotate_key() is True
    assert backend._key_idx == 1
    assert backend._rotate_key() is True
    assert backend._key_idx == 2


def test_llm_config_gemini_env_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    monkeypatch.setenv("GEMINI_API_KEY", "g1,g2")
    monkeypatch.setenv("MODEL_NAME", "gemini-flash-lite-latest")
    cfg = LLMConfig.from_env(seed=42)
    assert cfg.base_url == "https://generativelanguage.googleapis.com/v1beta/openai/"
    assert cfg.model == "gemini-flash-lite-latest"
    backend = OpenAIChatBackend(cfg)
    assert backend._keys == ["g1", "g2"]


def test_openai_chat_backend_rotates_and_retries_on_503(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import httpx
    from openai import InternalServerError

    monkeypatch.setenv("OPENAI_API_KEYS", "k2")
    monkeypatch.setattr("task_factory.llm.client.time.sleep", lambda _s: None)
    cfg = LLMConfig(base_url="https://generativelanguage.googleapis.com/v1beta/openai/", api_key="k1", model="m1")
    backend = OpenAIChatBackend(cfg, fallbacks=[])

    calls: list[int] = []
    fake_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))])

    def _fake_create(**_kwargs):
        calls.append(backend._key_idx)
        if len(calls) < 3:
            req = httpx.Request("POST", "https://example.com")
            resp = httpx.Response(503, request=req)
            raise InternalServerError("503", response=resp, body=None)
        return fake_resp

    monkeypatch.setattr(backend._client.chat.completions, "create", _fake_create)
    monkeypatch.setattr(
        backend,
        "_make_client",
        lambda _k, _cfg=None: SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=_fake_create))
        ),
    )
    out = backend.complete(system="s", user="u")
    assert out == '{"ok": true}'
    assert calls == [0, 1, 0]


def test_openai_chat_backend_429_timeout_and_provider_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import httpx
    from openai import APITimeoutError, RateLimitError

    monkeypatch.setattr("task_factory.llm.client.time.sleep", lambda _s: None)
    primary = LLMConfig(base_url="https://primary.example/v1", api_key="p1", model="m-primary", timeout_sec=15.0)
    fallback = LLMConfig(base_url="https://fallback.example/v1", api_key="f1", model="m-fallback", timeout_sec=30.0)
    backend = OpenAIChatBackend(primary, fallbacks=[fallback])

    seen_urls: list[str] = []

    def _make_stub_client(api_key: str, cfg: LLMConfig | None = None):
        target = cfg or primary

        def _create(**_kwargs):
            seen_urls.append(target.base_url)
            req = httpx.Request("POST", target.base_url)
            if target.base_url == primary.base_url:
                if len(seen_urls) <= 3:
                    raise RateLimitError("429", response=httpx.Response(429, request=req), body=None)
                raise APITimeoutError(request=req)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"answer": 7}'))])

        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_create)))

    monkeypatch.setattr(backend, "_make_client", _make_stub_client)
    backend._client = _make_stub_client(primary.api_key, primary)

    records: list[LLMCallRecord] = []
    res = generate_structured(
        backend=backend,
        config=primary,
        system="sys",
        user="usr",
        schema=_DemoSchema,
        prompt_version="v1",
        on_record=records.append,
    )
    assert res.answer == 7
    assert backend.last_provider == "https://fallback.example/v1"
    assert backend.last_model == "m-fallback"
    assert records[0].base_url == "https://fallback.example/v1"
    assert records[0].model == "m-fallback"
    assert len([u for u in seen_urls if u == primary.base_url]) == 6


def test_role_configs_and_model_family(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_NAME", "gemini-flash-lite-latest")
    monkeypatch.setenv("PROPOSE_MODEL", "cheap-proposer")
    monkeypatch.setenv("AUTHOR_MODEL", "strong-author")
    monkeypatch.setenv("JUDGE_MODEL", "qwen2.5-coder:14b")
    assert LLMConfig.for_role("propose").model == "cheap-proposer"
    assert LLMConfig.for_role("author").model == "strong-author"
    assert LLMConfig.for_role("judge").model == "qwen2.5-coder:14b"
    assert LLMConfig.for_role("judge").temperature == 0.0
    assert model_family("gemini-flash-lite-latest") == "gemini"
    assert model_family("qwen2.5-coder:14b") == "qwen"
    assert model_family("nvidia/nemotron-3.5-super-vl-120b-a12b") == "nemotron"
