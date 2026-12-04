"""Shared fixtures: tiny git repos that stand in for a click clone and its upstream."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

_GIT_ID = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *_GIT_ID, *args], cwd=cwd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def _write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


@dataclass
class GitRepos:
    upstream: Path
    clone: Path
    base_commit: str

    def push_upstream(self, files: dict[str, str], message: str) -> str:
        """Add a commit to the upstream repo (not yet fetched by the clone)."""
        _write(self.upstream, files)
        git(self.upstream, "add", "-A")
        git(self.upstream, "commit", "-q", "-m", message)
        return git(self.upstream, "rev-parse", "HEAD")


@pytest.fixture
def make_repos(tmp_path: Path) -> Callable[[dict[str, str]], GitRepos]:
    """Factory: upstream repo with one base commit, plus a clone whose origin is that upstream."""

    def _make(base_files: dict[str, str]) -> GitRepos:
        upstream = tmp_path / "upstream"
        upstream.mkdir()
        git(upstream, "init", "-q", "-b", "main")
        _write(upstream, base_files)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-q", "-m", "base")
        base = git(upstream, "rev-parse", "HEAD")
        clone = tmp_path / "repo"
        git(tmp_path, "clone", "-q", str(upstream), str(clone))
        return GitRepos(upstream=upstream, clone=clone, base_commit=base)

    return _make
