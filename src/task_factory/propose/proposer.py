"""Stage 3: Propose new feature candidates grounded in the AST repo map."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Callable, Literal

from pydantic import BaseModel, Field, field_validator

from task_factory.llm.client import ChatBackend, LLMCallRecord, LLMConfig, generate_structured
from task_factory.map.mapper import RepoMap

VariationBucket = Literal[
    "new_rule",
    "feature_interaction",
    "output_formatting",
    "validation_semantics",
    "config_defaults",
]

VARIATION_BUCKETS: tuple[VariationBucket, ...] = (
    "new_rule",
    "feature_interaction",
    "output_formatting",
    "validation_semantics",
    "config_defaults",
)

PROPOSE_PROMPT_VERSION = "propose-v1"


class FeatureProposal(BaseModel):
    """A single candidate new-feature task."""

    task_slug: str = Field(min_length=3, max_length=60)
    title: str
    bucket: VariationBucket
    summary: str
    target_files: list[str] = Field(min_length=1)
    new_symbols: list[str] = Field(min_length=1)
    requirements: list[str] = Field(min_length=1)

    @field_validator("requirements", mode="before")
    @classmethod
    def _coerce_requirements(cls, v: object) -> list[str]:
        if isinstance(v, str):
            parts = [p.strip() for p in re.split(r"[\n;]+", v) if p.strip()]
            return parts or [v]
        return v  # type: ignore[return-value]

    @field_validator("task_slug")
    @classmethod
    def _sanitize_ascii_slug(cls, v: str) -> str:
        cleaned = re.sub(r"[^a-z0-9-]+", "-", v.lower()).strip("-")
        if len(cleaned) < 3:
            raise ValueError(f"task_slug {v!r} sanitized to <3 chars")
        return cleaned[:60]


class ProposalBatch(BaseModel):
    """Structured list of candidate feature proposals."""

    proposals: list[FeatureProposal] = Field(min_length=1)


def propose_features(
    *,
    repo_map: RepoMap,
    backend: ChatBackend,
    config: LLMConfig,
    count: int = 8,
    on_record: Callable[[LLMCallRecord], None] | None = None,
    target_buckets: Sequence[VariationBucket] | None = None,
    avoid_slugs: Sequence[str] = (),
) -> list[FeatureProposal]:
    """Ask the LLM to propose `count` distinct new-feature candidates."""
    sample_symbols = [
        f"{s.module}.{s.qualname}{s.signature}" for s in repo_map.symbols[:120]
    ]
    system = (
        "You are a senior Python library architect designing brand-new feature tasks "
        "for an evaluation benchmark. Propose ONLY new features or behaviour additions "
        "(NEVER bug fixes). Use ONLY Python standard library and existing `click` code "
        "(NEVER require new third-party packages like orjson, rich, yaml, pydantic). "
        "Return strictly valid JSON matching the schema."
    )
    bucket_line = (
        f"Spread proposals evenly across all 5 buckets: {', '.join(VARIATION_BUCKETS)}.\n"
        if not target_buckets
        else f"Every proposal MUST use one of these specific buckets: {', '.join(target_buckets)}.\n"
    )
    avoid_line = (
        f"Do NOT reuse any of these already-tried task_slugs or symbols: {', '.join(avoid_slugs)}.\n"
        if avoid_slugs
        else ""
    )
    user = (
        f"Propose {count} candidate new features for this Python package.\n"
        f"Modules: {', '.join(repo_map.modules)}\n"
        f"Sample public API:\n" + "\n".join(f"- {s}" for s in sample_symbols) + "\n\n"
        + bucket_line
        + avoid_line
        + "Use full repo-relative paths in `target_files` (e.g. `src/click/core.py`, `src/click/formatting.py`).\n"
        "Return JSON with top-level key `proposals`, each having: "
        "`task_slug` (str), `title` (str), `bucket` (one of the 5 buckets), `summary` (str), "
        "`target_files` (non-empty list of paths), `new_symbols` (non-empty list of new symbol names), "
        "`requirements` (non-empty list of 3-5 concrete behavioral requirement strings)."
    )
    prompt_ver = PROPOSE_PROMPT_VERSION if not (target_buckets or avoid_slugs) else f"{PROPOSE_PROMPT_VERSION}:refill"
    batch = generate_structured(
        backend=backend,
        config=config,
        system=system,
        user=user,
        schema=ProposalBatch,
        prompt_version=prompt_ver,
        on_record=on_record,
    )
    return batch.proposals
