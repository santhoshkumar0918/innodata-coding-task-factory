import json
from pathlib import Path

from task_factory.propose.guards import check_novelty, select_diverse_proposals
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


def test_check_novelty_rejects_existing_and_bugfix(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "core.py").write_text("def existing_helper():\n    pass\n")

    existing = _make_prop("dup", "new_rule", "existing_helper", "Add existing_helper")
    ok, reason = check_novelty(proposal=existing, repo_path=repo, base_commit="a" * 40)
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
    ok_bf, reason_bf = check_novelty(proposal=bugfix, repo_path=repo, base_commit="a" * 40)
    assert ok_bf is False
    assert "bug fix" in reason_bf

    novel = _make_prop("brand-new", "new_rule", "brand_new_sym", "Add brand_new_sym support")
    ok_n, _ = check_novelty(proposal=novel, repo_path=repo, base_commit="a" * 40)
    assert ok_n is True


def test_select_diverse_proposals_enforces_buckets_and_logs_rejections(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "core.py").write_text("class Group:\n    pass\n")

    proposals = [
        _make_prop("prop-1", "new_rule", "sym_one", "Add alias support for CLI commands"),
        _make_prop("prop-2", "new_rule", "sym_two", "Duplicate bucket should be rejected"),
        _make_prop("prop-3", "output_formatting", "sym_three", "Render markdown table help output"),
        _make_prop("prop-4", "validation_semantics", "Group", "Existing symbol should fail G7"),
    ]
    rej_path = tmp_path / "rejected.json"
    selected, rejected = select_diverse_proposals(
        proposals=proposals,
        repo_path=repo,
        base_commit="a" * 40,
        target_count=5,
        rejected_out_path=rej_path,
    )

    assert [p.task_slug for p in selected] == ["prop-1", "prop-3"]
    assert len(rejected) == 2
    logged = json.loads(rej_path.read_text())
    assert {r["gate"] for r in logged} == {"G7_novelty", "G8_variation"}
