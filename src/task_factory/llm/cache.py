"""Record/replay cache for LLM calls.

Every `factory run` records each model response under a hash of the request.
`factory run --replay <cache_dir>` serves every call from that cache, so a run
can be reproduced exactly, offline and without an API key. A request missing
from the cache aborts the replay (ReplayMiss) instead of silently calling a model.

The cache stores prompts and responses only, never API keys or base URLs.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from task_factory.llm.client import ChatBackend, LLMConfig

CACHE_FORMAT = 1
MANIFEST_NAME = "manifest.json"

CacheMode = Literal["record", "replay"]


class ReplayMiss(RuntimeError):
    """A replayed run asked for a completion that is not in the cache."""


def request_key(*, config: LLMConfig, system: str, user: str) -> str:
    """Stable hash of everything that determines a completion request."""
    payload = json.dumps(
        {
            "format": CACHE_FORMAT,
            "model": config.model,
            "temperature": config.temperature,
            "seed": config.seed,
            "system": system,
            "user": user,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _write_json_atomic(path: Path, data: object) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_manifest(cache_dir: Path) -> dict[str, object]:
    path = cache_dir / MANIFEST_NAME
    if not path.exists():
        raise ReplayMiss(f"no {MANIFEST_NAME} in {cache_dir}; not an LLM cache directory")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != CACHE_FORMAT:
        raise ReplayMiss(f"unsupported cache format {data.get('format')!r} in {cache_dir}")
    return data


def replay_config(cache_dir: Path) -> LLMConfig:
    """LLMConfig matching the recorded run, so request keys line up. Needs no key or endpoint."""
    manifest = read_manifest(cache_dir)
    return LLMConfig(
        base_url="replay://cache",
        api_key="replay",
        model=str(manifest["model"]),
        temperature=float(manifest["temperature"]),  # type: ignore[arg-type]
        seed=int(manifest["seed"]),  # type: ignore[call-overload]
    )


class CachingBackend:
    """ChatBackend wrapper that records responses to disk or replays them."""

    def __init__(
        self,
        *,
        cache_dir: Path,
        config: LLMConfig,
        mode: CacheMode,
        inner: ChatBackend | None = None,
    ) -> None:
        if mode == "record" and inner is None:
            raise ValueError("record mode needs an inner backend")
        self.cache_dir = cache_dir
        self.config = config
        self.mode = mode
        self.inner = inner
        self.hits = 0
        self.misses = 0
        cache_dir.mkdir(parents=True, exist_ok=True)
        if mode == "replay":
            manifest = read_manifest(cache_dir)
            if manifest.get("model") != config.model:
                raise ReplayMiss(f"cache was recorded with model {manifest.get('model')!r}, not {config.model!r}")
        else:
            self._ensure_manifest()

    def _ensure_manifest(self) -> None:
        path = self.cache_dir / MANIFEST_NAME
        wanted = {
            "format": CACHE_FORMAT,
            "model": self.config.model,
            "temperature": self.config.temperature,
            "seed": self.config.seed,
        }
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if {k: existing.get(k) for k in wanted} != wanted:
                raise ValueError(
                    f"{self.cache_dir} holds a cache for {existing.get('model')!r} with different settings; "
                    "use a different --llm-cache directory"
                )
            return
        _write_json_atomic(path, {**wanted, "created": datetime.now(UTC).isoformat(timespec="seconds")})

    def complete(self, *, system: str, user: str) -> str:
        key = request_key(config=self.config, system=system, user=user)
        entry_path = self.cache_dir / f"{key}.json"
        if entry_path.exists():
            self.hits += 1
            return str(json.loads(entry_path.read_text(encoding="utf-8"))["response"])

        if self.mode == "replay":
            raise ReplayMiss(
                f"request {key[:12]} not in {self.cache_dir}: the replayed run diverged from the recorded one "
                "(different repo commit, code version or prompts)"
            )

        assert self.inner is not None
        response = self.inner.complete(system=system, user=user)
        self.misses += 1
        if not response.strip():
            return response  # do not freeze a transient empty reply into the cache
        _write_json_atomic(
            entry_path,
            {"key": key, "model": self.config.model, "system": system, "user": user, "response": response},
        )
        return response
