"""Provider-agnostic OpenAI-compatible LLM client supporting Ollama and API keys."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol, TypeVar

from openai import (
    APIConnectionError,
    APITimeoutError,
    BadRequestError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def model_family(model_name: str) -> str:
    """Return a coarse model-family identifier for independence checks."""
    tail = model_name.strip().lower().rsplit("/", 1)[-1]
    base = tail.split(":", 1)[0]
    for fam in ("gemini", "claude", "gpt", "o1", "o3", "o4", "qwen", "llama", "deepseek", "nemotron", "mistral", "gemma"):
        if fam in base:
            return fam
    return base.split("-", 1)[0] or base


@dataclass(frozen=True)
class LLMConfig:
    """Runtime configuration loaded from environment variables."""

    base_url: str
    api_key: str
    model: str
    num_ctx: int = 65536
    temperature: float = 0.2
    seed: int = 42
    timeout_sec: float = 120.0
    extra_keys: str = ""

    @classmethod
    def from_env(cls, *, seed: int = 42, temperature: float = 0.2) -> "LLMConfig":
        base_url = (
            os.environ.get("OPENAI_BASE_URL")
            or os.environ.get("GEMINI_BASE_URL")
            or "http://localhost:11434/v1"
        )
        api_key = (
            os.environ.get("OPENAI_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or "ollama"
        )
        model = os.environ.get("MODEL_NAME", "qwen2.5-coder:14b")
        num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "65536"))
        timeout_sec = float(os.environ.get("LLM_TIMEOUT_SEC", "120.0"))
        extra_keys = os.environ.get("OPENAI_API_KEYS") or os.environ.get("GEMINI_API_KEYS") or ""
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=model,
            num_ctx=num_ctx,
            temperature=temperature,
            seed=seed,
            timeout_sec=timeout_sec,
            extra_keys=extra_keys,
        )

    @classmethod
    def for_role(
        cls,
        role: str,
        *,
        seed: int = 42,
        temperature: float | None = None,
    ) -> "LLMConfig":
        """Load role-specific config (`PROPOSE_*`, `AUTHOR_*`, `JUDGE_*`, `SOLVER_*`)."""
        prefix = role.strip().upper()
        default_temp = 0.0 if prefix == "JUDGE" else 0.2
        temp = default_temp if temperature is None else temperature
        base = cls.from_env(seed=seed, temperature=temp)
        return cls(
            base_url=os.environ.get(f"{prefix}_BASE_URL") or base.base_url,
            api_key=os.environ.get(f"{prefix}_API_KEY") or base.api_key,
            model=os.environ.get(f"{prefix}_MODEL") or base.model,
            num_ctx=int(os.environ.get(f"{prefix}_NUM_CTX") or base.num_ctx),
            temperature=temp,
            seed=seed,
            timeout_sec=float(os.environ.get(f"{prefix}_TIMEOUT_SEC") or base.timeout_sec),
            extra_keys=os.environ.get(f"{prefix}_API_KEYS") or base.extra_keys,
        )

    @classmethod
    def fallback_from_env(cls, primary: "LLMConfig") -> "LLMConfig | None":
        """Optional secondary provider config via `FALLBACK_*` env vars."""
        fb_url = os.environ.get("FALLBACK_BASE_URL", "").strip()
        fb_key = os.environ.get("FALLBACK_API_KEY", "").strip()
        fb_model = os.environ.get("FALLBACK_MODEL", "").strip()
        if not (fb_url or fb_key or fb_model):
            return None
        return cls(
            base_url=fb_url or primary.base_url,
            api_key=fb_key or primary.api_key,
            model=fb_model or primary.model,
            num_ctx=int(os.environ.get("FALLBACK_NUM_CTX") or primary.num_ctx),
            temperature=primary.temperature,
            seed=primary.seed,
            timeout_sec=float(os.environ.get("FALLBACK_TIMEOUT_SEC") or primary.timeout_sec),
            extra_keys=os.environ.get("FALLBACK_API_KEYS", ""),
        )

    @classmethod
    def judge_from_env(cls, *, seed: int = 42) -> "LLMConfig":
        """Config for the G4 judge model (`JUDGE_*` env vars, temperature 0)."""
        return cls.for_role("judge", seed=seed, temperature=0.0)


@dataclass(frozen=True)
class LLMCallRecord:
    """Audit record for a single LLM call (never stores API keys)."""

    model: str
    base_url: str
    prompt_version: str
    num_ctx: int
    attempts: int


class ChatBackend(Protocol):
    """Minimal protocol for dependency-injected chat completions."""

    def complete(self, *, system: str, user: str) -> str: ...


class OpenAIChatBackend:
    """OpenAI-compatible backend (works with Ollama /v1 and hosted endpoints).

    Supports comma-separated keys in `OPENAI_API_KEY` (or `OPENAI_API_KEYS`),
    automatic rotation on HTTP 429/503/connection errors, per-call timeouts,
    and an optional fallback provider configured via `FALLBACK_*` env vars.
    """

    def __init__(self, config: LLMConfig, *, fallbacks: list[LLMConfig] | None = None) -> None:
        self.config = config
        if fallbacks is not None:
            self._providers = [config, *fallbacks]
        else:
            fb = LLMConfig.fallback_from_env(config)
            self._providers = [config, fb] if fb is not None else [config]

        extra_keys = config.extra_keys or os.environ.get("OPENAI_API_KEYS") or os.environ.get("GEMINI_API_KEYS") or ""
        raw_keys = f"{config.api_key},{extra_keys}" if extra_keys else config.api_key
        self._keys = [k.strip() for k in raw_keys.split(",") if k.strip()] or [config.api_key]
        self._key_idx = 0
        self._client = self._make_client(self._keys[0], config)
        self.last_provider: str = config.base_url
        self.last_model: str = config.model

    @staticmethod
    def _split_keys(cfg: LLMConfig) -> list[str]:
        raw = f"{cfg.api_key},{cfg.extra_keys}" if cfg.extra_keys else cfg.api_key
        return [k.strip() for k in raw.split(",") if k.strip()] or [cfg.api_key]

    def _make_client(self, api_key: str, cfg: LLMConfig | None = None) -> OpenAI:
        target = cfg or self.config
        return OpenAI(
            base_url=target.base_url,
            api_key=api_key,
            timeout=target.timeout_sec,
            max_retries=0,
        )

    def _rotate_key(self) -> bool:
        if len(self._keys) <= 1:
            return False
        self._key_idx = (self._key_idx + 1) % len(self._keys)
        self._client = self._make_client(self._keys[self._key_idx], self.config)
        return True

    def _complete_with_provider(
        self,
        *,
        cfg: LLMConfig,
        keys: list[str],
        client_override: OpenAI | None,
        system: str,
        user: str,
    ) -> str:
        kwargs: dict[str, Any] = {
            "model": cfg.model,
            "temperature": cfg.temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if "generativelanguage.googleapis.com" not in cfg.base_url:
            kwargs["seed"] = cfg.seed
        if "11434" in cfg.base_url or "ollama" in cfg.base_url.lower():
            kwargs["extra_body"] = {"options": {"num_ctx": cfg.num_ctx}}
        elif "integrate.api.nvidia.com" in cfg.base_url and "nemotron" in cfg.model.lower():
            kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

        key_idx = self._key_idx if cfg == self.config else 0
        client = client_override or self._make_client(keys[key_idx % len(keys)], cfg)
        max_attempts = max(6, len(keys) * 3)
        for attempt in range(max_attempts):
            try:
                resp = client.chat.completions.create(**kwargs)
                self.last_provider = cfg.base_url
                self.last_model = cfg.model
                if cfg == self.config:
                    self._key_idx = key_idx
                    self._client = client
                content = resp.choices[0].message.content
                return content or ""
            except BadRequestError:
                if "response_format" in kwargs:
                    kwargs.pop("response_format", None)
                    continue
                raise
            except (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError):
                if attempt == max_attempts - 1:
                    raise
                if len(keys) > 1:
                    key_idx = (key_idx + 1) % len(keys)
                    client = self._make_client(keys[key_idx], cfg)
                    if cfg == self.config:
                        self._key_idx = key_idx
                        self._client = client
                time.sleep(min(25, 4 * (attempt + 1)))
        return ""

    def complete(self, *, system: str, user: str) -> str:
        last_exc: Exception | None = None
        for idx, cfg in enumerate(self._providers):
            keys = self._keys if idx == 0 else self._split_keys(cfg)
            client_override = self._client if idx == 0 else None
            try:
                out = self._complete_with_provider(
                    cfg=cfg,
                    keys=keys,
                    client_override=client_override,
                    system=system,
                    user=user,
                )
                if idx > 0:
                    print(
                        f"[LLM] Primary failed ({last_exc}); answered by fallback provider={cfg.base_url} model={cfg.model}",
                        flush=True,
                    )
                return out
            except (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError) as exc:
                last_exc = exc
                continue
        if last_exc is not None:
            raise last_exc
        return ""


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def generate_structured(
    *,
    backend: ChatBackend,
    config: LLMConfig,
    system: str,
    user: str,
    schema: type[T],
    prompt_version: str,
    max_retries: int = 3,
    on_record: Callable[[LLMCallRecord], None] | None = None,
) -> T:
    """Call `backend` and validate JSON output against a Pydantic `schema`."""
    last_err: Exception | None = None
    prompt = user

    for attempt in range(1, max_retries + 1):
        raw = backend.complete(system=system, user=prompt)
        try:
            cleaned = _strip_json_fences(raw)
            data = json.loads(cleaned)
            parsed = schema.model_validate(data)
            if on_record is not None:
                used_model = getattr(backend, "last_model", config.model)
                used_base_url = getattr(backend, "last_provider", config.base_url)
                on_record(
                    LLMCallRecord(
                        model=used_model,
                        base_url=used_base_url,
                        prompt_version=prompt_version,
                        num_ctx=config.num_ctx,
                        attempts=attempt,
                    )
                )
            return parsed
        except Exception as exc:
            last_err = exc
            prompt = (
                f"{user}\n\n"
                f"Your previous output was invalid JSON/schema ({exc}). "
                f"Return ONLY valid JSON matching the schema. "
                f"Ensure all newlines are escaped as \\n and any double quotes inside code strings are escaped as \\\" (prefer single quotes in Python snippets)."
            )

    raise RuntimeError(
        f"LLM output failed schema validation after {max_retries} attempts: {last_err}"
    )
