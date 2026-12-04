"""Harbor 0.25.x task package writer."""

from __future__ import annotations

import json
import stat
from dataclasses import dataclass, field
from pathlib import Path

from task_factory.harbor.reward import render_test_sh


@dataclass(frozen=True)
class HarborTaskSpec:
    """All inputs needed to materialize a Harbor 0.25.x task package."""

    name: str
    description: str
    instruction_md: str
    base_commit: str
    repository: str
    license_spdx: str
    patch_diff: str
    feature_test_code: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    keywords: list[str] = field(default_factory=lambda: ["python", "click", "feature"])
    author_name: str = "Innodata Task Factory"
    python_version: str = "3.13"
    difficulty: str = "medium"
    category: str = "feature"
    tags: list[str] = field(default_factory=lambda: ["python", "feature"])


def infer_difficulty(patch_diff: str, f2p_count: int = 0) -> str:
    """Heuristically classify task difficulty from diff size and test count."""
    changed = sum(
        1
        for line in patch_diff.splitlines()
        if (line.startswith("+") or line.startswith("-")) and not line.startswith(("+++", "---"))
    )
    if changed <= 15 and f2p_count <= 5:
        return "easy"
    if changed >= 45:
        return "hard"
    return "medium"


def render_task_toml(spec: HarborTaskSpec) -> str:
    """Render a Harbor schema_version 1.4 task.toml."""
    merged_keywords = list(dict.fromkeys([*spec.keywords, spec.category, *spec.tags]))
    kw_json = json.dumps(merged_keywords)
    tags_json = json.dumps(list(dict.fromkeys(spec.tags)))
    desc_escaped = json.dumps(spec.description)
    return f"""schema_version = "1.4"
artifacts = []

[task]
name = {json.dumps(spec.name)}
version = "1.0.0"
description = {desc_escaped}
keywords = {kw_json}

[[task.authors]]
name = {json.dumps(spec.author_name)}

[metadata]
repository = {json.dumps(spec.repository)}
base_commit = {json.dumps(spec.base_commit)}
license = {json.dumps(spec.license_spdx)}
difficulty = {json.dumps(spec.difficulty)}
category = {json.dumps(spec.category)}
tags = {tags_json}

[verifier]
timeout_sec = 600.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 600.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""


def render_dockerfile(spec: HarborTaskSpec) -> str:
    """Render a pinned, history-stripped Dockerfile for the target repo."""
    return f"""FROM python:{spec.python_version}-slim

RUN apt-get update && apt-get install -y --no-install-recommends git bash less \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Shallow single-commit checkout so no future upstream history is present
RUN git init \\
    && git remote add origin {spec.repository}.git \\
    && git fetch --depth 1 origin {spec.base_commit} \\
    && git checkout FETCH_HEAD \\
    && git remote remove origin

RUN pip install --no-cache-dir -e . pytest==9.2.0
"""


def render_solve_sh(patch_diff: str) -> str:
    """Render solution/solve.sh applying the reference diff via git apply."""
    normalized = patch_diff if patch_diff.endswith("\n") else patch_diff + "\n"
    return (
        "#!/bin/bash\n"
        "set -euo pipefail\n"
        "cd /app\n"
        "git apply - <<'PATCH'\n"
        f"{normalized}"
        "PATCH\n"
    )


def _make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def write_harbor_package(spec: HarborTaskSpec, output_dir: Path) -> Path:
    """Write a complete 5-part Harbor 0.25.x task package to output_dir."""
    if len(spec.base_commit) != 40:
        raise ValueError(f"base_commit must be a 40-char SHA, got {spec.base_commit!r}")
    if not spec.fail_to_pass:
        raise ValueError("fail_to_pass must contain at least one feature test")

    env_dir = output_dir / "environment"
    sol_dir = output_dir / "solution"
    tests_dir = output_dir / "tests"
    for d in (env_dir, sol_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)

    (output_dir / "instruction.md").write_text(spec.instruction_md)
    (output_dir / "task.toml").write_text(render_task_toml(spec))
    (env_dir / "Dockerfile").write_text(render_dockerfile(spec))

    solve_path = sol_dir / "solve.sh"
    solve_path.write_text(render_solve_sh(spec.patch_diff))
    _make_executable(solve_path)

    (tests_dir / "test_feature.py").write_text(spec.feature_test_code)
    (tests_dir / "fail_to_pass.json").write_text(json.dumps(spec.fail_to_pass, indent=2) + "\n")
    (tests_dir / "pass_to_pass.json").write_text(json.dumps(spec.pass_to_pass, indent=2) + "\n")

    test_sh_path = tests_dir / "test.sh"
    test_sh_path.write_text(render_test_sh("test_feature.py"))
    _make_executable(test_sh_path)

    return output_dir
