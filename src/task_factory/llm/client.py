"""Provider-agnostic OpenAI-compatible LLM client supporting Ollama and API keys."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol, TypeVar

from openai import APIConnectionError, BadRequestError, InternalServerError, OpenAI, RateLimitError
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMConfig:
    """Runtime configuration loaded from environment variables."""

    base_url: str
    api_key: str
    model: str
    num_ctx: int = 65536
    temperature: float = 0.2
    seed: int = 42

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
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=model,
            num_ctx=num_ctx,
            temperature=temperature,
            seed=seed,
        )

    @classmethod
    def judge_from_env(cls, *, seed: int = 42) -> "LLMConfig":
        """Config for the G4 judge model.

        Reads `JUDGE_BASE_URL`, `JUDGE_API_KEY` and `JUDGE_MODEL`, falling back to
        the authoring model's settings for any that are unset. Using a different
        model family from the author is recommended so the judge does not share
        the author's blind spots. Temperature is 0 for a stable verdict.
        """
        author = cls.from_env(seed=seed, temperature=0.0)
        return cls(
            base_url=os.environ.get("JUDGE_BASE_URL") or author.base_url,
            api_key=os.environ.get("JUDGE_API_KEY") or author.api_key,
            model=os.environ.get("JUDGE_MODEL") or author.model,
            num_ctx=author.num_ctx,
            temperature=0.0,
            seed=seed,
        )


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

    Supports comma-separated keys in `OPENAI_API_KEY` (or `OPENAI_API_KEYS`)
    and automatically rotates to the next key on HTTP 429 rate-limit errors.
    """

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        extra_keys = os.environ.get("OPENAI_API_KEYS") or os.environ.get("GEMINI_API_KEYS") or ""
        raw_keys = f"{config.api_key},{extra_keys}" if extra_keys else config.api_key
        self._keys = [k.strip() for k in raw_keys.split(",") if k.strip()] or [config.api_key]
        self._key_idx = 0
        self._client = self._make_client(self._keys[0])

    def _make_client(self, api_key: str) -> OpenAI:
        return OpenAI(
            base_url=self.config.base_url,
            api_key=api_key,
            timeout=120.0,
            max_retries=0,
        )

    def _rotate_key(self) -> bool:
        if len(self._keys) <= 1:
            return False
        self._key_idx = (self._key_idx + 1) % len(self._keys)
        self._client = self._make_client(self._keys[self._key_idx])
        return True

    def complete(self, *, system: str, user: str) -> str:
        kwargs: dict[str, Any] = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if "generativelanguage.googleapis.com" not in self.config.base_url:
            kwargs["seed"] = self.config.seed
        # Ollama defaults to 2k context unless num_ctx is passed explicitly.
        if "11434" in self.config.base_url or "ollama" in self.config.base_url.lower():
            kwargs["extra_body"] = {"options": {"num_ctx": self.config.num_ctx}}
        elif "integrate.api.nvidia.com" in self.config.base_url and "nemotron" in self.config.model.lower():
            kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

        max_attempts = max(3, len(self._keys) + 1)
        for attempt in range(max_attempts):
            try:
                resp = self._client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content
                return content or ""
            except BadRequestError:
                if "response_format" in kwargs:
                    kwargs.pop("response_format", None)
                    continue
                raise
            except RateLimitError:
                if attempt == max_attempts - 1:
                    raise
                if not self._rotate_key():
                    time.sleep(5 * (attempt + 1))
            except (APIConnectionError, InternalServerError):
                if attempt == max_attempts - 1:
                    raise
                time.sleep(5 * (attempt + 1))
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
                on_record(
                    LLMCallRecord(
                        model=config.model,
                        base_url=config.base_url,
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
