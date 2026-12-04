"""Stage 4: Fail-closed novelty (not-upstream) and variation guards."""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path

from task_factory.propose.proposer import FeatureProposal
from task_factory.report.evidence import GateRecord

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


_RELEASE_TAG_RE = re.compile(r"^v?\d+\.\d+(?:\.\d+)?$")


def resolve_upstream_behavioral_refs(
    repo_path: Path,
    upstream_ref: str = "origin/main",
) -> list[tuple[str, str]]:
    """Resolve `(label, sha)` pairs for upstream main and latest release tag."""
    refs: list[tuple[str, str]] = []
    up = _git(repo_path, "rev-parse", "--verify", upstream_ref)
    if up.returncode == 0 and up.stdout.strip():
        refs.append((upstream_ref, up.stdout.strip()))

    tags_proc = _git(repo_path, "tag", "--sort=-v:refname")
    if tags_proc.returncode == 0:
        tags = [t.strip() for t in tags_proc.stdout.splitlines() if t.strip()]
        release_tag = next((t for t in tags if _RELEASE_TAG_RE.match(t)), tags[0] if tags else None)
        if release_tag:
            tag_sha = _git(repo_path, "rev-parse", "--verify", f"{release_tag}^{{commit}}")
            if tag_sha.returncode == 0 and tag_sha.stdout.strip():
                refs.append((f"release:{release_tag}", tag_sha.stdout.strip()))
    return refs


def _parse_junit_summary(xml_text: str) -> tuple[int, int, int, int] | None:
    """Return `(tests, passed, failures, errors)` from pytest JUnit XML."""
    if not xml_text.strip():
        return None
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None
    suite = root.find("testsuite") if root.tag != "testsuite" else root
    if suite is None:
        return None
    total = int(suite.attrib.get("tests", 0))
    failures = int(suite.attrib.get("failures", 0))
    errors = int(suite.attrib.get("errors", 0))
    skipped = int(suite.attrib.get("skipped", 0))
    passed = max(0, total - failures - errors - skipped)
    return total, passed, failures, errors


def check_behavioral_novelty(
    *,
    task_dir: Path,
    repo_path: Path | None = None,
    upstream_ref: str = "origin/main",
    docker_bin: str = "docker",
    timeout_sec: int = 300,
) -> GateRecord:
    """G7 behavioral check: reject if `fail_to_pass` tests pass on upstream main or latest release."""
    tests_dir = task_dir / "tests"
    if not (tests_dir / "test_feature.py").exists():
        return GateRecord(gate="G7_behavioral", passed=False, detail="Missing tests/test_feature.py")

    toml_path = task_dir / "task.toml"
    repo_url = ""
    if toml_path.exists():
        meta = tomllib.loads(toml_path.read_text(encoding="utf-8")).get("metadata", {})
        repo_url = str(meta.get("repository", "")).strip()

    resolved_repo = repo_path
    if resolved_repo is None and repo_url:
        guess = Path("repos") / repo_url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
        if (guess / ".git").exists():
            resolved_repo = guess

    if resolved_repo is None or not (resolved_repo / ".git").exists():
        return GateRecord(
            gate="G7_behavioral",
            passed=False,
            detail="fail_closed: local git repository required for behavioral novelty check (--repo)",
        )

    refs = resolve_upstream_behavioral_refs(resolved_repo, upstream_ref=upstream_ref)
    if not refs:
        return GateRecord(
            gate="G7_behavioral",
            passed=False,
            detail=f"fail_closed: could not resolve {upstream_ref} or release tag in {resolved_repo}",
        )

    tag = f"tf-beh-{task_dir.name.lower()}"
    build_proc = subprocess.run(
        [docker_bin, "build", "-q", "-t", tag, str(task_dir / "environment")],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if build_proc.returncode != 0:
        return GateRecord(
            gate="G7_behavioral",
            passed=False,
            detail=f"Docker build failed: {build_proc.stderr.strip()}",
        )

    inner_py = """
import json, subprocess, sys
from pathlib import Path

refs = json.loads(sys.argv[1])
results = []
for label, sha in refs:
    dest = Path("/tmp/up_ref")
    subprocess.run(["rm", "-rf", str(dest)], check=True)
    dest.mkdir(parents=True, exist_ok=True)
    arch = subprocess.run(
        f"git --git-dir=/upstream_repo/.git archive {sha} | tar -x -C /tmp/up_ref",
        shell=True,
        capture_output=True,
        text=True,
    )
    if arch.returncode != 0:
        results.append({"label": label, "sha": sha, "extract_error": arch.stderr.strip()})
        continue
    junit = Path("/tmp/beh_junit.xml")
    if junit.exists():
        junit.unlink()
    env = dict(**__import__("os").environ)
    env["PYTHONPATH"] = "/tmp/up_ref/src:/tmp/up_ref"
    proc = subprocess.run(
        ["pytest", "-p", "no:cacheprovider", "-q", "--junitxml=/tmp/beh_junit.xml", "/tests/test_feature.py"],
        cwd="/tmp/up_ref",
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    xml_text = junit.read_text(encoding="utf-8", errors="ignore") if junit.exists() else ""
    results.append({"label": label, "sha": sha, "exit_code": proc.returncode, "junit_xml": xml_text})
print("BEH_RESULTS=" + json.dumps(results))
"""
    proc = subprocess.run(
        [
            docker_bin,
            "run",
            "--rm",
            "-v",
            f"{resolved_repo.resolve()}:/upstream_repo:ro",
            "-v",
            f"{tests_dir.resolve()}:/tests:ro",
            tag,
            "python3",
            "-c",
            inner_py,
            json.dumps(refs),
        ],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    m = re.search(r"BEH_RESULTS=(\[.*\])", proc.stdout)
    if proc.returncode != 0 or not m:
        return GateRecord(
            gate="G7_behavioral",
            passed=False,
            detail=f"Behavioral container failed (exit={proc.returncode}): {proc.stderr.strip()}",
        )

    raw_results: list[dict[str, object]] = json.loads(m.group(1))
    checked: list[dict[str, object]] = []
    already_present: list[str] = []
    for item in raw_results:
        label = str(item["label"])
        sha = str(item["sha"])
        if "extract_error" in item:
            return GateRecord(
                gate="G7_behavioral",
                passed=False,
                detail=f"fail_closed: extract failed for {label}: {item['extract_error']}",
            )
        parsed = _parse_junit_summary(str(item.get("junit_xml", "")))
        total, passed, failures, errors = parsed if parsed else (0, 0, 0, 1)
        exit_code = int(str(item.get("exit_code", 1)))
        checked.append(
            {
                "ref": label,
                "sha": sha[:12],
                "exit_code": exit_code,
                "passed": passed,
                "total": total,
                "failures": failures,
                "errors": errors,
            }
        )
        if exit_code == 0 and total > 0 and failures == 0 and errors == 0:
            already_present.append(label)

    if already_present:
        return GateRecord(
            gate="G7_behavioral",
            passed=False,
            detail=f"fail_to_pass tests already pass on {', '.join(already_present)}",
            metrics={"checked_refs": checked, "already_present_on": already_present},
        )
    return GateRecord(
        gate="G7_behavioral",
        passed=True,
        detail=f"fail_to_pass fails as expected across {len(checked)} upstream ref(s)",
        metrics={"checked_refs": checked, "already_present_on": []},
    )
