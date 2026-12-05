import json
import subprocess
from pathlib import Path

import pytest

from task_factory.cli import main
from task_factory.harbor.package import HarborTaskSpec, write_harbor_package
from task_factory.propose import guards
from task_factory.propose.guards import (
    NoveltyUnavailable,
    build_novelty_corpus,
    check_behavioral_novelty,
    check_novelty,
    resolve_upstream_behavioral_refs,
    select_diverse_proposals,
    symbol_search_terms,
)
from task_factory.propose.proposer import FeatureProposal


def _make_prop(slug: str, bucket: str, symbol: str, summary: str) -> FeatureProposal:
    return FeatureProposal(
        task_slug=slug,
        title=f"Add {slug}",
        bucket=bucket,  # type: ignore[arg-type]
        summary=summary,
        target_files=["src/click/core.py"],
        new_symbols=[symbol],
        requirements=["R1: support new behavior", "R2: raise ValueError on invalid input"],
    )


def test_check_novelty_rejects_existing_and_bugfix(make_repos) -> None:
    repos = make_repos({"src/click/core.py": "def existing_helper():\n    pass\n"})
    corpus = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit)

    existing = _make_prop("dup", "new_rule", "existing_helper", "Add existing_helper")
    ok, reason = check_novelty(proposal=existing, corpus=corpus)
    assert ok is False
    assert "already exists" in reason

    bugfix = FeatureProposal(
        task_slug="bugfix-1",
        title="Bugfix for crash",
        bucket="new_rule",
        summary="Fix crash in parser",
        target_files=["src/click/core.py"],
        new_symbols=["brand_new_sym"],
        requirements=["R1", "R2"],
    )
    ok_bf, reason_bf = check_novelty(proposal=bugfix, corpus=corpus)
    assert ok_bf is False
    assert "bug fix" in reason_bf

    novel = _make_prop("brand-new", "new_rule", "brand_new_sym", "Add brand_new_sym support")
    ok_n, _ = check_novelty(proposal=novel, corpus=corpus)
    assert ok_n is True


def test_novelty_fetches_upstream_and_rejects_features_added_there(make_repos) -> None:
    repos = make_repos({"src/click/core.py": "class Group:\n    pass\n"})
    # Upstream gains features after the clone was made; only a fetch reveals them.
    repos.push_upstream({"src/click/core.py": "class Group:\n    def add_alias(self):\n        pass\n"}, "Refactor")
    repos.push_upstream({"CHANGES.md": "- Add `Option.strict_mode`.\n"}, "Docs")
    repos.push_upstream({"src/click/extra.py": "x = 1\n"}, "Add `deprecated_alias_warning` support")

    prop = _make_prop("alias", "new_rule", "Group.add_alias", "Add aliases")
    stale = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit, fetch=False)
    assert check_novelty(proposal=prop, corpus=stale)[0] is True

    fresh = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit)
    ok, reason = check_novelty(proposal=prop, corpus=fresh)
    assert ok is False
    assert "upstream source" in reason

    ok_doc, reason_doc = check_novelty(
        proposal=_make_prop("strict", "new_rule", "Option.strict_mode", "Add strict"), corpus=fresh
    )
    assert ok_doc is False
    assert "docs/changelog" in reason_doc

    ok_msg, reason_msg = check_novelty(
        proposal=_make_prop("depr", "new_rule", "deprecated_alias_warning", "Add warning"), corpus=fresh
    )
    assert ok_msg is False
    assert "commit messages" in reason_msg


def test_plain_words_in_prose_do_not_reject_but_identifiers_do(make_repos) -> None:
    repos = make_repos(
        {
            "src/click/core.py": "class Group:\n    pass\n",
            "docs/extending.md": "Many tools support aliases for commands. See `make_pass_decorator`.\n",
        }
    )
    corpus = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit)
    ok_alias, _ = check_novelty(proposal=_make_prop("ali", "new_rule", "Group.aliases", "Add aliases"), corpus=corpus)
    assert ok_alias is True
    ok_dec, _ = check_novelty(proposal=_make_prop("dec", "new_rule", "make_pass_decorator", "x"), corpus=corpus)
    assert ok_dec is False


def test_novelty_fails_closed_when_upstream_unavailable(make_repos, tmp_path: Path) -> None:
    repos = make_repos({"src/click/core.py": "x = 1\n"})

    with pytest.raises(NoveltyUnavailable, match="base commit"):
        build_novelty_corpus(repo_path=repos.clone, base_commit="b" * 40)
    with pytest.raises(NoveltyUnavailable, match="upstream ref"):
        build_novelty_corpus(
            repo_path=repos.clone, base_commit=repos.base_commit, upstream_ref="origin/nope", fetch=False
        )
    with pytest.raises(NoveltyUnavailable, match="could not fetch"):
        build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit, upstream_ref="origin/nope")

    plain = tmp_path / "plain"
    (plain / "src").mkdir(parents=True)
    with pytest.raises(NoveltyUnavailable, match="not a git repository"):
        build_novelty_corpus(repo_path=plain, base_commit=repos.base_commit)


def test_symbol_search_terms() -> None:
    assert symbol_search_terms("Option.conflicts_with()") == ["Option.conflicts_with", "conflicts_with"]
    assert symbol_search_terms("`--strict`") == ["--strict"]
    assert symbol_search_terms("  ") == []


def test_cli_flag_symbols_match_on_flag_boundaries(make_repos) -> None:
    repos = make_repos({"src/click/core.py": "OPTS = ['--strict-mode']\n"})
    corpus = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit)
    assert check_novelty(proposal=_make_prop("flag-1", "new_rule", "--strict", "x"), corpus=corpus)[0] is True
    assert check_novelty(proposal=_make_prop("flag-2", "new_rule", "--strict-mode", "x"), corpus=corpus)[0] is False


def test_select_diverse_proposals_enforces_buckets_and_logs_rejections(make_repos, tmp_path: Path) -> None:
    repos = make_repos({"src/click/core.py": "class Group:\n    pass\n"})
    corpus = build_novelty_corpus(repo_path=repos.clone, base_commit=repos.base_commit)

    proposals = [
        _make_prop("prop-1", "new_rule", "sym_one", "Add alias support for CLI commands"),
        _make_prop("prop-2", "new_rule", "sym_two", "Duplicate bucket should be rejected"),
        _make_prop("prop-3", "output_formatting", "sym_three", "Render markdown table help output"),
        _make_prop("prop-4", "validation_semantics", "Group", "Existing symbol should fail G7"),
    ]
    rej_path = tmp_path / "rejected.json"
    selected, rejected = select_diverse_proposals(
        proposals=proposals,
        corpus=corpus,
        target_count=5,
        rejected_out_path=rej_path,
    )

    assert [p.task_slug for p in selected] == ["prop-1", "prop-3"]
    assert len(rejected) == 2
    logged = json.loads(rej_path.read_text())
    assert {r["gate"] for r in logged} == {"G7_novelty", "G8_variation"}


def test_cli_run_aborts_when_novelty_corpus_unavailable(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "plain"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "core.py").write_text("x = 1\n")
    out = tmp_path / "run"
    (out / "profile").mkdir(parents=True)
    (out / "profile" / "pass_to_pass.json").write_text("[]")
    monkeypatch.setenv("MODEL_NAME", "test-model")
    rc = main(["run", "--repo", str(repo), "--commit", "a" * 40, "--n", "1", "--out", str(out), "--resume"])
    assert rc == 1
    assert not (out / "proposals.json").exists()


def test_cli_run_writes_novelty_corpus_metadata(make_repos, tmp_path: Path, monkeypatch) -> None:
    repos = make_repos({"src/click/core.py": "class Command:\n    pass\n"})
    prop = _make_prop("new-opt", "new_rule", "new_opt", "Add new option").model_dump()
    out = tmp_path / "run"
    (out / "profile").mkdir(parents=True)
    (out / "evidence").mkdir(parents=True)
    (out / "profile" / "pass_to_pass.json").write_text("[]")
    (out / "proposals.json").write_text(json.dumps([prop]))
    (out / "selected_proposals.json").write_text(json.dumps([prop]))
    (out / "evidence" / "new-opt.json").write_text(
        json.dumps({"task_name": "new-opt", "base_commit": repos.base_commit, "valid": True, "gates": []})
    )
    monkeypatch.setenv("MODEL_NAME", "test-model")
    argv = ["run", "--repo", str(repos.clone), "--commit", repos.base_commit, "--n", "1", "--out", str(out)]
    assert main([*argv, "--resume"]) == 0
    meta = json.loads((out / "novelty_corpus.json").read_text())
    assert meta["upstream_ref"] == "origin/main"
    assert meta["base_commit"] == repos.base_commit
    assert meta["upstream_sha"] == repos.base_commit


def test_behavioral_novelty_refs_and_rejection(make_repos, tmp_path: Path, monkeypatch) -> None:
    repos = make_repos({"src/click/core.py": "class Command:\n    pass\n"})
    subprocess.run(["git", "-C", str(repos.clone), "tag", "8.5.1"], check=True, capture_output=True)
    refs = resolve_upstream_behavioral_refs(repos.clone)
    labels = [r[0] for r in refs]
    assert "origin/main" in labels and "release:8.5.1" in labels

    tdir = write_harbor_package(
        HarborTaskSpec(
            name="innodata/beh-test",
            description="Sample",
            instruction_md="# Req\n1. Add feature.\n",
            base_commit=repos.base_commit,
            repository="https://github.com/pallets/click",
            license_spdx="BSD-3-Clause",
            patch_diff="diff --git a/a.py b/a.py\n",
            feature_test_code="def test_x():\n    assert True\n",
            fail_to_pass=["test_feature.py::test_x"],
            pass_to_pass=[],
        ),
        tmp_path / "task",
    )

    def _fake_docker_run_pass(cmd, **kwargs):
        if cmd[:2] == ["docker", "build"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        payload = [
            {
                "label": "origin/main",
                "sha": repos.base_commit,
                "exit_code": 0,
                "junit_xml": '<testsuite tests="2" failures="0" errors="0" skipped="0"></testsuite>',
            },
            {
                "label": "release:8.5.1",
                "sha": repos.base_commit,
                "exit_code": 1,
                "junit_xml": '<testsuite tests="2" failures="2" errors="0" skipped="0"></testsuite>',
            },
        ]
        return subprocess.CompletedProcess(cmd, 0, stdout="BEH_RESULTS=" + json.dumps(payload), stderr="")

    monkeypatch.setattr(guards.subprocess, "run", _fake_docker_run_pass)
    rejected = check_behavioral_novelty(task_dir=tdir, repo_path=repos.clone)
    assert rejected.passed is False
    assert "origin/main" in rejected.detail

    def _fake_docker_run_fail(cmd, **kwargs):
        if cmd[:2] == ["docker", "build"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        payload = [
            {
                "label": "origin/main",
                "sha": repos.base_commit,
                "exit_code": 1,
                "junit_xml": '<testsuite tests="2" failures="2" errors="0" skipped="0"></testsuite>',
            },
            {
                "label": "release:8.5.1",
                "sha": repos.base_commit,
                "exit_code": 1,
                "junit_xml": '<testsuite tests="2" failures="2" errors="0" skipped="0"></testsuite>',
            },
        ]
        return subprocess.CompletedProcess(cmd, 0, stdout="BEH_RESULTS=" + json.dumps(payload), stderr="")

    monkeypatch.setattr(guards.subprocess, "run", _fake_docker_run_fail)
    accepted = check_behavioral_novelty(task_dir=tdir, repo_path=repos.clone)
    assert accepted.passed is True
    assert accepted.metrics["already_present_on"] == []


def test_propose_features_refill_targets_missing_buckets(tmp_path: Path) -> None:
    from task_factory.llm.client import LLMConfig
    from task_factory.map.mapper import RepoMap, SymbolInfo
    from task_factory.propose.proposer import propose_features

    seen_prompts: list[str] = []

    class _FakeBackend:
        def complete(self, *, system: str, user: str) -> str:
            seen_prompts.append(user)
            return json.dumps({"proposals": [_make_prop("val-fresh", "validation_semantics", "check_fmt", "New validator").model_dump()]})

    rm = RepoMap(
        package_root=str(tmp_path),
        modules=["click.core"],
        symbols=[SymbolInfo(module="click.core", kind="class", name="Command", qualname="Command", signature="(self)", docstring="", lineno=1)],
    )
    out = propose_features(
        repo_map=rm,
        backend=_FakeBackend(),
        config=LLMConfig(base_url="http://x", api_key="k", model="m1"),
        count=3,
        target_buckets=["validation_semantics"],
        avoid_slugs=["old-slug"],
    )
    assert [p.task_slug for p in out] == ["val-fresh"]
    assert "validation_semantics" in seen_prompts[0]
    assert "old-slug" in seen_prompts[0]
