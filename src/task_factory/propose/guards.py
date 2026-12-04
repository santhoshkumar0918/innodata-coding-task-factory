"""Stage 4: Fail-closed novelty (not-upstream) and variation guards."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from task_factory.propose.proposer import FeatureProposal

# Tracked paths whose text counts as "already in click". Code is matched for every
# term; prose (docs, changelog, README, commit messages) only for identifier-like
# terms, because plain English words such as "aliases" or "strict" appear in prose
# without meaning the feature exists. `examples/` is excluded: it shows user-land
# recipes, not click features.
CODE_PATHS: tuple[str, ...] = ("src",)
PROSE_PATHS: tuple[str, ...] = ("docs", "CHANGES.md", "CHANGES.rst", "README.md", "README.rst")

_BUGFIX_WORDS: tuple[str, ...] = ("bugfix", "bug fix", "fix crash", "regression fix")


class NoveltyUnavailable(RuntimeError):
    """The novelty corpus could not be built, so novelty cannot be verified (fail closed)."""


@dataclass(frozen=True)
class RejectedCandidate:
    """Audit record for a rejected feature candidate."""

    task_slug: str
    bucket: str
    gate: str
    reason: str


@dataclass(frozen=True)
class NoveltyCorpus:
    """Text a proposed feature must not already appear in.

    Built from git objects, not the working tree, so local edits in the clone
    cannot hide or fake a match.
    """

    base_commit: str
    upstream_ref: str
    upstream_sha: str
    base_code: str
    base_prose: str
    upstream_code: str
    upstream_prose: str
    upstream_log: str

    def summary(self) -> dict[str, object]:
        """Metadata for the run directory (no corpus text)."""
        return {
            "base_commit": self.base_commit,
            "upstream_ref": self.upstream_ref,
            "upstream_sha": self.upstream_sha,
            "code_paths": list(CODE_PATHS),
            "prose_paths": list(PROSE_PATHS),
            "base_code_chars": len(self.base_code),
            "base_prose_chars": len(self.base_prose),
            "upstream_code_chars": len(self.upstream_code),
            "upstream_prose_chars": len(self.upstream_prose),
            "upstream_log_chars": len(self.upstream_log),
        }


def _git(repo_path: Path, *args: str, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_path), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=timeout,
    )


def _tree_text(repo_path: Path, rev: str, paths: tuple[str, ...]) -> str:
    """Concatenated text of tracked `paths` at `rev` (binary files skipped)."""
    res = _git(repo_path, "grep", "--no-color", "-h", "-I", "-e", "", rev, "--", *paths)
    if res.returncode not in (0, 1):  # 1 = no lines matched
        raise NoveltyUnavailable(f"git grep failed at {rev}: {res.stderr.strip()}")
    return res.stdout


def build_novelty_corpus(
    *,
    repo_path: Path,
    base_commit: str,
    upstream_ref: str = "origin/main",
    fetch: bool = True,
) -> NoveltyCorpus:
    """Collect base-commit text, latest upstream text and upstream commit messages.

    Raises NoveltyUnavailable when any part cannot be read: a missing base
    commit, a failed fetch, an unresolvable upstream ref, or an empty base tree.
    With ``fetch=False`` the existing local ``upstream_ref`` is used as-is.
    """
    if _git(repo_path, "rev-parse", "--is-inside-work-tree").returncode != 0:
        raise NoveltyUnavailable(f"{repo_path} is not a git repository")
    if _git(repo_path, "rev-parse", "--verify", "--quiet", f"{base_commit}^{{commit}}").returncode != 0:
        raise NoveltyUnavailable(f"base commit {base_commit} not found in {repo_path}")

    if fetch:
        remote, sep, branch = upstream_ref.partition("/")
        if not sep or not branch:
            raise NoveltyUnavailable(f"cannot fetch {upstream_ref!r}: expected '<remote>/<branch>'")
        res = _git(
            repo_path,
            "fetch",
            "--quiet",
            "--no-tags",
            remote,
            f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}",
        )
        if res.returncode != 0:
            raise NoveltyUnavailable(f"could not fetch {upstream_ref}: {res.stderr.strip()}")

    sha_res = _git(repo_path, "rev-parse", "--verify", "--quiet", f"{upstream_ref}^{{commit}}")
    if sha_res.returncode != 0:
        raise NoveltyUnavailable(f"upstream ref {upstream_ref!r} not found in {repo_path}")
    upstream_sha = sha_res.stdout.strip()

    base_code = _tree_text(repo_path, base_commit, CODE_PATHS)
    if not base_code.strip():
        raise NoveltyUnavailable(f"no source found under {CODE_PATHS} at {base_commit}")

    log_res = _git(repo_path, "log", "--format=%B", f"{base_commit}..{upstream_sha}")
    if log_res.returncode != 0:
        raise NoveltyUnavailable(f"git log failed: {log_res.stderr.strip()}")

    return NoveltyCorpus(
        base_commit=base_commit,
        upstream_ref=upstream_ref,
        upstream_sha=upstream_sha,
        base_code=base_code,
        base_prose=_tree_text(repo_path, base_commit, PROSE_PATHS),
        upstream_code=_tree_text(repo_path, upstream_sha, CODE_PATHS),
        upstream_prose=_tree_text(repo_path, upstream_sha, PROSE_PATHS),
        upstream_log=log_res.stdout,
    )


def symbol_search_terms(symbol: str) -> list[str]:
    """Terms to search for a proposed symbol.

    ``Option.conflicts_with()`` -> ``["Option.conflicts_with", "conflicts_with"]``:
    the full dotted name and its leaf, since source code rarely spells the
    qualified name. CLI flags such as ``--strict`` are kept as-is.
    """
    cleaned = symbol.strip().strip("`").removesuffix("()").strip()
    if not cleaned:
        return []
    terms = [cleaned]
    if "." in cleaned and not cleaned.startswith("-"):
        leaf = cleaned.rsplit(".", 1)[1]
        if leaf and leaf not in terms:
            terms.append(leaf)
    return terms


def _is_identifier_like(term: str) -> bool:
    """True for names unlikely to be ordinary English: snake_case, dotted, CamelCase, or a CLI flag."""
    return term.startswith("-") or "_" in term or "." in term or any(c.isupper() for c in term)


def _contains_term(text: str, term: str) -> bool:
    # Identifier/flag boundary: not preceded or followed by a word char or hyphen.
    return re.search(rf"(?<![\w-]){re.escape(term)}(?![\w-])", text) is not None


def check_novelty(*, proposal: FeatureProposal, corpus: NoveltyCorpus) -> tuple[bool, str]:
    """Reject proposals whose new symbols already appear at base, upstream, or in upstream commits."""
    combined = f"{proposal.title} {proposal.summary}".lower()
    if any(word in combined for word in _BUGFIX_WORDS):
        return False, "proposal looks like a bug fix, not a new feature"

    upstream = f"{corpus.upstream_ref} {corpus.upstream_sha[:12]}"
    code_sources = (
        ("base_commit source", corpus.base_code),
        (f"upstream source ({upstream})", corpus.upstream_code),
    )
    prose_sources = (
        ("base_commit docs/changelog", corpus.base_prose),
        (f"upstream docs/changelog ({upstream})", corpus.upstream_prose),
        ("upstream commit messages", corpus.upstream_log),
    )
    for sym in proposal.new_symbols:
        terms = symbol_search_terms(sym)
        if not terms:
            return False, "empty symbol in proposal.new_symbols"
        for term in terms:
            sources = code_sources + prose_sources if _is_identifier_like(term) else code_sources
            for where, text in sources:
                if _contains_term(text, term):
                    return False, f"symbol {sym!r} already exists ({term!r} found in {where})"

    return True, "novel"


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def select_diverse_proposals(
    *,
    proposals: list[FeatureProposal],
    corpus: NoveltyCorpus,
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
        is_novel, reason = check_novelty(proposal=prop, corpus=corpus)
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
