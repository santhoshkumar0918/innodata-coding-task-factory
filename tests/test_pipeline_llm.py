import pytest
from pydantic import BaseModel

from task_factory.llm.client import LLMCallRecord, LLMConfig, OpenAIChatBackend, generate_structured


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
