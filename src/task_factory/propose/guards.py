"""Stage 4: Fail-closed novelty (not-upstream) and variation guards."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from task_factory.propose.proposer import FeatureProposal


@dataclass(frozen=True)
class RejectedCandidate:
    """Audit record for a rejected feature candidate."""

    task_slug: str
    bucket: str
    gate: str
    reason: str


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def check_novelty(
    *,
    proposal: FeatureProposal,
    repo_path: Path,
    base_commit: str,
) -> tuple[bool, str]:
    """Fail-closed check that proposed symbols/features are absent at base_commit and upstream."""
    src_dir = repo_path / "src"
    if not src_dir.exists():
        return False, "fail_closed: missing src/ directory in repository"

    corpus_parts: list[str] = []
    for py_file in src_dir.rglob("*.py"):
        corpus_parts.append(py_file.read_text(encoding="utf-8", errors="ignore"))

    changes_file = repo_path / "CHANGES.md"
    if changes_file.exists():
        corpus_parts.append(changes_file.read_text(encoding="utf-8", errors="ignore"))

    # Check upstream commits after base_commit if origin/main is available locally
    upstream = subprocess.run(
        ["git", "-C", str(repo_path), "log", f"{base_commit}..origin/main", "--oneline"],
        capture_output=True,
        text=True,
        check=False,
    )
    if upstream.returncode == 0 and upstream.stdout:
        corpus_parts.append(upstream.stdout)

    corpus = "\n".join(corpus_parts)

    for sym in proposal.new_symbols:
        sym_clean = sym.strip()
        if not sym_clean:
            return False, "empty symbol in proposal.new_symbols"
        # Exact word-boundary match in source, changelog, or upstream commits
        if re.search(rf"\b{re.escape(sym_clean)}\b", corpus):
            return False, f"symbol {sym_clean!r} already exists in repo or upstream"

    # Reject bug-fix language
    combined = f"{proposal.title} {proposal.summary}".lower()
    if any(word in combined for word in ("bugfix", "bug fix", "fix crash", "regression fix")):
        return False, "proposal looks like a bug fix, not a new feature"

    return True, "novel"


def select_diverse_proposals(
    *,
    proposals: list[FeatureProposal],
    repo_path: Path,
    base_commit: str,
    target_count: int = 5,
    max_similarity: float = 0.55,
    rejected_out_path: Path | None = None,
) -> tuple[list[FeatureProposal], list[RejectedCandidate]]:
    """Filter proposals through G7 (novelty) and G8 (variation) gates."""
    selected: list[FeatureProposal] = []
    rejected: list[RejectedCandidate] = []
    used_buckets: set[str] = set()
    used_symbols: set[str] = set()

    for prop in proposals:
        is_novel, reason = check_novelty(
            proposal=prop, repo_path=repo_path, base_commit=base_commit
        )
        if not is_novel:
            rejected.append(
                RejectedCandidate(
                    task_slug=prop.task_slug,
                    bucket=prop.bucket,
                    gate="G7_novelty",
                    reason=reason,
                )
            )
            continue

        if prop.bucket in used_buckets:
            rejected.append(
                RejectedCandidate(
                    task_slug=prop.task_slug,
                    bucket=prop.bucket,
                    gate="G8_variation",
                    reason=f"bucket {prop.bucket!r} already covered",
                )
            )
            continue

        sym_overlap = used_symbols & set(prop.new_symbols)
        if sym_overlap:
            rejected.append(
                RejectedCandidate(
                    task_slug=prop.task_slug,
                    bucket=prop.bucket,
                    gate="G8_variation",
                    reason=f"overlapping symbols {sorted(sym_overlap)}",
                )
            )
            continue

        prop_tokens = _tokenize(f"{prop.title} {prop.summary} {' '.join(prop.requirements)}")
        too_similar = False
        for existing in selected:
            ex_tokens = _tokenize(
                f"{existing.title} {existing.summary} {' '.join(existing.requirements)}"
            )
            sim = _jaccard(prop_tokens, ex_tokens)
            if sim >= max_similarity:
                rejected.append(
                    RejectedCandidate(
                        task_slug=prop.task_slug,
                        bucket=prop.bucket,
                        gate="G8_variation",
                        reason=f"too similar ({sim:.2f}) to {existing.task_slug}",
                    )
                )
                too_similar = True
                break

        if too_similar:
            continue

        selected.append(prop)
        used_buckets.add(prop.bucket)
        used_symbols.update(prop.new_symbols)
        if len(selected) >= target_count:
            break

    if rejected_out_path is not None:
        rejected_out_path.parent.mkdir(parents=True, exist_ok=True)
        rejected_out_path.write_text(
            json.dumps([asdict(r) for r in rejected], indent=2) + "\n"
        )

    return selected, rejected
