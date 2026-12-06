"""CLI entry point for the task factory pipeline."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from dataclasses import asdict, replace
from pathlib import Path
from typing import Sequence

from dotenv import load_dotenv

from task_factory.author.author import author_task_spec_first, regenerate_patch_from_feedback
from task_factory.gates.alignment import check_spec_alignment
from task_factory.gates.flakiness import check_flakiness
from task_factory.gates.hygiene import check_hygiene
from task_factory.gates.mutation import run_mutation_gate
from task_factory.gates.solvability import check_alternative_solution_gate, check_solvability_gate
from task_factory.harbor.package import HarborTaskSpec, infer_difficulty, render_solve_sh, write_harbor_package
from task_factory.harness.runner import validate_task_package
from task_factory.llm.cache import CachingBackend, ReplayMiss, replay_config
from task_factory.llm.client import ChatBackend, LLMCallRecord, LLMConfig, OpenAIChatBackend, model_family
from task_factory.map.mapper import map_python_package
from task_factory.profile.profiler import profile_repository
from task_factory.propose.guards import (
    NoveltyUnavailable,
    build_novelty_corpus,
    check_behavioral_novelty,
    check_novelty,
    select_diverse_proposals,
)
from task_factory.propose.proposer import VARIATION_BUCKETS, FeatureProposal, propose_features
from task_factory.report.evidence import (
    GateRecord,
    TaskEvidence,
    write_evidence_report,
    write_task_evidence,
)
from task_factory.tui import INSPECTOR_TABS, render_once, run_with_tui, watch_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="factory",
        description="Automated coding task factory for Harbor 0.25.x task packages.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser(
        "run",
        help="Run the task factory pipeline on a pinned repository.",
    )
    run_parser.add_argument("--repo", required=True, help="Path to local repo clone.")
    run_parser.add_argument("--commit", required=True, help="40-char base commit SHA.")
    run_parser.add_argument("--n", type=int, default=5, help="Number of tasks to produce.")
    run_parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    run_parser.add_argument("--out", default="runs/latest", help="Output run directory.")
    cache_group = run_parser.add_mutually_exclusive_group()
    cache_group.add_argument(
        "--llm-cache",
        default=None,
        help="Directory to record LLM responses in (default: <out>/llm_cache). Cached responses are reused.",
    )
    cache_group.add_argument(
        "--replay",
        default=None,
        metavar="CACHE_DIR",
        help="Serve every LLM call from a recorded cache: no API key or network; aborts if a call is not cached.",
    )
    cache_group.add_argument("--no-llm-cache", action="store_true", help="Call the model directly without recording.")
    run_parser.add_argument("--pytest-bin", default="pytest", help="Pytest executable for baseline.")
    run_parser.add_argument("--harbor-bin", default="harbor", help="Harbor executable.")
    run_parser.add_argument("--skip-profile", action="store_true", help="Reuse existing profile/pass_to_pass.json.")
    run_parser.add_argument("--resume", action="store_true", help="Reuse persisted stage outputs in --out when available.")
    run_parser.add_argument(
        "--upstream-ref",
        default="origin/main",
        help="Upstream '<remote>/<branch>' that features must not already exist in (G7).",
    )
    run_parser.add_argument(
        "--no-fetch",
        action="store_true",
        help="Do not fetch --upstream-ref before the novelty check; use the existing local ref (must exist).",
    )
    run_parser.add_argument(
        "--tui",
        action="store_true",
        help="Display live Rich TUI dashboard while running (when attached to a TTY).",
    )

    val_parser = subparsers.add_parser(
        "validate",
        help="Validate a Harbor task package with nop, oracle, and quality gates.",
    )
    val_parser.add_argument("--task", required=True, help="Path to Harbor task directory.")
    val_parser.add_argument("--out", required=True, help="Output directory for logs and evidence.")
    val_parser.add_argument("--harbor-bin", default="harbor", help="Path to harbor executable.")
    val_parser.add_argument("--with-mutation", action="store_true", help="Run G3 diff-scoped Docker mutation gate.")
    val_parser.add_argument("--with-flakiness", action="store_true", help="Run G5 3x nop/oracle repeatability gate.")
    val_parser.add_argument(
        "--skip-llm-judge",
        action="store_true",
        help="Run G4 as a structural check only (no LLM judge). The evidence records llm_judged=false.",
    )
    val_parser.add_argument(
        "--strict-judge",
        action="store_true",
        help="Fail G4 if the judge model shares the same model family as the authoring model.",
    )
    val_parser.add_argument(
        "--repo",
        default=None,
        help="Local git repository for G7 behavioral novelty check (auto-detected from repos/ if omitted).",
    )
    val_parser.add_argument(
        "--skip-behavioral-novelty",
        action="store_true",
        help="Skip G7 behavioral check against upstream main and latest release tag.",
    )
    val_parser.add_argument("--with-solvability", action="store_true", help="Run G8b independent solver K-attempt gate.")
    val_parser.add_argument("--solvability-k", type=int, default=3, help="Number of solver attempts for G8b (default: 3).")
    val_parser.add_argument(
        "--strict-solvability",
        action="store_true",
        help="Fail G8b if task is flagged unsolvable (0/K) or trivial (K/K tiny diff).",
    )
    val_parser.add_argument(
        "--with-alt-solution",
        action="store_true",
        help="Run G8c alternative-solution gate to detect over-specified tests.",
    )
    val_parser.add_argument(
        "--strict-alt-solution",
        action="store_true",
        help="Fail G8c if the alternative spec-only implementation fails hidden tests.",
    )

    rep_parser = subparsers.add_parser(
        "report",
        help="Render a Markdown evidence report from a factory run directory.",
    )
    rep_parser.add_argument("--out", required=True, help="Run directory containing evidence/*.json.")
    rep_parser.add_argument("--dest", default=None, help="Optional destination Markdown path (defaults to <out>/REPORT.md).")

    tui_parser = subparsers.add_parser(
        "tui",
        help="Open an interactive Rich TUI dashboard for a factory run directory.",
    )
    tui_parser.add_argument("--out", default="runs/latest", help="Run directory to inspect.")
    tui_parser.add_argument("--once", action="store_true", help="Render a single snapshot and exit.")
    tui_parser.add_argument("--tab", choices=INSPECTOR_TABS, default="spec", help="Initial inspector tab.")
    tui_parser.add_argument("--task", default=None, help="Optional task slug to focus initially.")

    return parser


def _run_alignment_gate(
    task_dir: Path,
    *,
    skip_llm_judge: bool,
    strict_judge: bool = False,
) -> GateRecord:
    """G4 with the LLM judge (default) or structural-only when explicitly skipped."""
    if skip_llm_judge:
        return check_spec_alignment(task_dir=task_dir)
    judge_cfg = LLMConfig.judge_from_env()
    author_model = LLMConfig.for_role("author").model
    same_family = model_family(judge_cfg.model) == model_family(author_model)
    if same_family:
        msg = (
            f"[G4] WARNING: judge model {judge_cfg.model!r} (family={model_family(judge_cfg.model)}) "
            f"matches author model {author_model!r}; set JUDGE_MODEL to a different family."
        )
        print(msg, file=sys.stderr, flush=True)
        if strict_judge:
            return GateRecord(
                gate="G4_spec_alignment",
                passed=False,
                detail=f"fail_closed: --strict-judge forbids same-family judge ({judge_cfg.model} vs {author_model})",
                metrics={
                    "judge_model": judge_cfg.model,
                    "author_model": author_model,
                    "judge_independent_of_author": False,
                    "llm_judged": False,
                },
            )
    print(f"[G4] Judging spec/test alignment with {judge_cfg.model}...", flush=True)
    record = check_spec_alignment(task_dir=task_dir, backend=OpenAIChatBackend(judge_cfg), config=judge_cfg)
    return replace(
        record,
        metrics={**record.metrics, "judge_independent_of_author": not same_family},
    )


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "tui":
            if args.once:
                render_once(Path(args.out), tab=args.tab, task_slug=args.task)
                return 0
            return watch_run(Path(args.out), tab=args.tab, task_slug=args.task)
        if args.command == "run" and args.tui:
            return run_with_tui(Path(args.out), lambda: _dispatch(args))
        return _dispatch(args)
    except ReplayMiss as exc:
        print(f"Replay aborted: {exc}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "run":
        repo_path = Path(args.repo)
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)

        # Stage 1: Profile
        p2p_path = out_dir / "profile" / "pass_to_pass.json"
        if (args.skip_profile or args.resume) and p2p_path.exists():
            pass_to_pass = json.loads(p2p_path.read_text())
        else:
            prof = profile_repository(
                repo_path=repo_path,
                out_dir=out_dir / "profile",
                pytest_bin=args.pytest_bin,
                runs=3,
            )
            if not prof.baseline_green:
                print(f"Baseline is not green at {args.commit}: {prof.failing_tests}", file=sys.stderr)
                return 1
            pass_to_pass = prof.stable_passing

        # Stage 2: Map
        pkg_dir = repo_path / "src" / "click"
        if not pkg_dir.exists():
            pkg_dir = repo_path / "src"
        print("[Stage 2] Mapping repository AST...", flush=True)
        repo_map = map_python_package(pkg_dir, out_path=out_dir / "repo_map.json")

        # Stage 4 prerequisite: novelty corpus (fail closed if upstream cannot be read)
        print(f"[Stage 4] Building novelty corpus (base + {args.upstream_ref})...", flush=True)
        try:
            corpus = build_novelty_corpus(
                repo_path=repo_path,
                base_commit=args.commit,
                upstream_ref=args.upstream_ref,
                fetch=not args.no_fetch,
            )
        except NoveltyUnavailable as exc:
            print(f"[Stage 4] Novelty check unavailable, aborting (fail closed): {exc}", file=sys.stderr)
            return 1
        (out_dir / "novelty_corpus.json").write_text(json.dumps(corpus.summary(), indent=2) + "\n")

        # Stage 3 & 4: Propose + Novelty & Variation Guards
        propose_cfg, propose_backend, propose_cache, llm_cfg, backend, llm_cache = _make_role_llms(args, out_dir)
        llm_records: list[LLMCallRecord] = []

        proposals_path = out_dir / "proposals.json"
        selected_path = out_dir / "selected_proposals.json"
        rej_path = out_dir / "rejected_candidates.json"

        if args.resume and proposals_path.exists():
            proposals = [FeatureProposal(**d) for d in json.loads(proposals_path.read_text())]
            print(f"[Stage 3] Resumed {len(proposals)} proposals from {proposals_path}", flush=True)
        else:
            print(f"[Stage 3] Proposing candidates via {propose_cfg.model}...", flush=True)
            proposals = propose_features(
                repo_map=repo_map,
                backend=propose_backend,
                config=propose_cfg,
                count=max(args.n * 4, 16),
                on_record=llm_records.append,
            )
            proposals_path.write_text(
                json.dumps([p.model_dump() for p in proposals], indent=2) + "\n"
            )

        if args.resume and selected_path.exists():
            selected = [FeatureProposal(**d) for d in json.loads(selected_path.read_text())]
            rejected = json.loads(rej_path.read_text()) if rej_path.exists() else []
            print(f"[Stage 4] Resumed {len(selected)} selected proposals from {selected_path}", flush=True)
        else:
            selected, rejected = select_diverse_proposals(
                proposals=proposals,
                corpus=corpus,
                target_count=args.n,
                rejected_out_path=rej_path,
            )
            selected_path.write_text(
                json.dumps([p.model_dump() for p in selected], indent=2) + "\n"
            )
            print(f"[Stage 4] Selected {len(selected)} proposals ({len(rejected)} rejected).", flush=True)

        # Stage 5 & 6: Author + Package + Validate (with per-bucket fallback)
        selected_slugs = {p.task_slug for p in selected}
        fallbacks_by_bucket: dict[str, list[FeatureProposal]] = {}
        for p in proposals:
            if p.task_slug not in selected_slugs:
                ok_novel, _ = check_novelty(proposal=p, corpus=corpus)
                if ok_novel:
                    fallbacks_by_bucket.setdefault(p.bucket, []).append(p)

        validated_tasks: list[str] = []
        covered_buckets: set[str] = set()
        author_failures: list[dict[str, str]] = []
        queue = list(selected)
        bucket_fallback_counts: dict[str, int] = {}
        refill_rounds = 0

        def _maybe_queue_fallback(stage: str, bucket: str) -> None:
            used = bucket_fallback_counts.get(bucket, 0)
            if used < 6 and fallbacks_by_bucket.get(bucket):
                bucket_fallback_counts[bucket] = used + 1
                fb = fallbacks_by_bucket[bucket].pop(0)
                print(f"[{stage}] Queuing fallback {fb.task_slug} for bucket {bucket}...", flush=True)
                queue.append(fb)

        idx = 0
        while len(validated_tasks) < args.n:
            if idx >= len(queue):
                if refill_rounds >= 3 or args.n <= 0:
                    break
                refill_rounds += 1
                bucket_fallback_counts.clear()
                missing_buckets = [b for b in VARIATION_BUCKETS if b not in covered_buckets]
                if not missing_buckets:
                    break
                tried_slugs = sorted(
                    {
                        p.task_slug
                        for p in [*proposals, *queue, *(fb for lst in fallbacks_by_bucket.values() for fb in lst)]
                    }
                )
                print(
                    f"[Stage 3] Proposing refill batch {refill_rounds} for uncovered bucket(s): {', '.join(missing_buckets)}...",
                    flush=True,
                )
                refill_props = propose_features(
                    repo_map=repo_map,
                    backend=propose_backend,
                    config=propose_cfg,
                    count=max(len(missing_buckets) * 5, 6),
                    on_record=llm_records.append,
                    target_buckets=missing_buckets,
                    avoid_slugs=tried_slugs,
                )
                queued_refill_buckets: set[str] = set()
                for rp in refill_props:
                    if rp.bucket not in missing_buckets or rp.task_slug in tried_slugs:
                        continue
                    ok_novel, _ = check_novelty(proposal=rp, corpus=corpus)
                    if ok_novel:
                        if rp.bucket not in queued_refill_buckets:
                            queue.append(rp)
                            queued_refill_buckets.add(rp.bucket)
                        else:
                            fallbacks_by_bucket.setdefault(rp.bucket, []).append(rp)
                        tried_slugs.append(rp.task_slug)
                if idx >= len(queue):
                    break

            prop = queue[idx]
            idx += 1
            task_dir = out_dir / "tasks" / prop.task_slug
            ev_path = out_dir / "evidence" / f"{prop.task_slug}.json"
            if args.resume and ev_path.exists():
                ev_data = json.loads(ev_path.read_text(encoding="utf-8"))
                if ev_data.get("valid"):
                    print(f"[Stage 6] ({idx}/{len(queue)}) Reusing validated {prop.task_slug}", flush=True)
                    validated_tasks.append(prop.task_slug)
                    covered_buckets.add(prop.bucket)
                    continue
                print(f"[Stage 6] ({idx}/{len(queue)}) Skipping previously invalid {prop.task_slug}", flush=True)
                _maybe_queue_fallback("Stage 6", prop.bucket)
                continue

            if args.resume and (task_dir / "solution" / "solve.sh").exists() and (task_dir / "tests" / "test_feature.py").exists():
                print(f"[Stage 5] ({idx}/{len(queue)}) Reusing authored package {prop.task_slug}", flush=True)
                instruction_md = (task_dir / "instruction.md").read_text(encoding="utf-8")
                feature_test_code = (task_dir / "tests" / "test_feature.py").read_text(encoding="utf-8")
                current_diff = (task_dir / "solution" / "solve.sh").read_text(encoding="utf-8")
            else:
                print(f"[Stage 5] ({idx}/{len(queue)}) Authoring {prop.task_slug}...", flush=True)
                try:
                    authored = author_task_spec_first(
                        proposal=prop,
                        repo_path=repo_path,
                        base_commit=args.commit,
                        backend=backend,
                        config=llm_cfg,
                        on_record=llm_records.append,
                    )
                except ReplayMiss:
                    raise
                except Exception as exc:
                    print(f"[Stage 5] Authoring failed for {prop.task_slug}: {exc}", flush=True)
                    author_failures.append({"task_slug": prop.task_slug, "reason": str(exc)})
                    _maybe_queue_fallback("Stage 5", prop.bucket)
                    continue
                write_harbor_package(
                    HarborTaskSpec(
                        name=f"innodata/{prop.task_slug}",
                        description=prop.summary,
                        instruction_md=authored.instruction_md,
                        base_commit=args.commit,
                        repository="https://github.com/pallets/click",
                        license_spdx="BSD-3-Clause",
                        patch_diff=authored.patch_diff,
                        feature_test_code=authored.feature_test_code,
                        fail_to_pass=authored.fail_to_pass,
                        pass_to_pass=pass_to_pass,
                        difficulty=infer_difficulty(authored.patch_diff, len(authored.fail_to_pass)),
                        category=prop.bucket,
                        tags=["python", "click", prop.bucket],
                    ),
                    task_dir,
                )
                instruction_md = authored.instruction_md
                feature_test_code = authored.feature_test_code
                current_diff = authored.patch_diff

            print(f"[Stage 6] ({idx}/{len(queue)}) Validating {prop.task_slug} in Docker...", flush=True)
            nop_res, oracle_res = validate_task_package(
                task_dir=task_dir,
                out_dir=out_dir / "validation" / prop.task_slug,
                harbor_bin=args.harbor_bin,
            )
            for retry_idx in range(1, 3):
                if oracle_res.valid or oracle_res.reward is None:
                    break
                stdout_files = sorted((out_dir / "validation" / prop.task_slug / "oracle").rglob("verifier/test-stdout.txt"))
                fail_log = stdout_files[-1].read_text(errors="ignore") if stdout_files else (oracle_res.failure_detail or "")
                print(f"[Stage 6] ({idx}/{len(queue)}) Oracle={oracle_res.reward}; retrying patch ({retry_idx}/2)...", flush=True)
                try:
                    current_diff = regenerate_patch_from_feedback(
                        proposal=prop,
                        instruction_md=instruction_md,
                        feature_test_code=feature_test_code,
                        previous_diff=current_diff,
                        failure_log=fail_log,
                        repo_path=repo_path,
                        base_commit=args.commit,
                        backend=backend,
                        config=llm_cfg,
                        on_record=llm_records.append,
                    )
                    (task_dir / "solution" / "solve.sh").write_text(render_solve_sh(current_diff))
                    nop_res, oracle_res = validate_task_package(
                        task_dir=task_dir,
                        out_dir=out_dir / "validation" / prop.task_slug,
                        harbor_bin=args.harbor_bin,
                    )
                except ReplayMiss:
                    raise
                except Exception as exc:
                    print(f"[Stage 6] Patch retry {retry_idx} failed for {prop.task_slug}: {exc}", flush=True)
                    break
            stage6_gates = [
                GateRecord(
                    gate="G1_nop",
                    passed=nop_res.valid,
                    detail=nop_res.failure_detail or f"reward={nop_res.reward}",
                    metrics={
                        "reward": nop_res.reward,
                        "p2p_exit": nop_res.p2p_exit,
                        "failure_classification": nop_res.failure_classification,
                        "failure_reasons": nop_res.failure_reasons,
                    },
                ),
                GateRecord(
                    gate="G2_oracle",
                    passed=oracle_res.valid,
                    detail=oracle_res.failure_detail or f"reward={oracle_res.reward}",
                    metrics={"reward": oracle_res.reward, "p2p_exit": oracle_res.p2p_exit},
                ),
            ]
            is_valid = nop_res.valid and oracle_res.valid
            if is_valid:
                beh_gate = check_behavioral_novelty(
                    task_dir=task_dir,
                    repo_path=repo_path,
                    upstream_ref=args.upstream_ref,
                )
                stage6_gates.append(beh_gate)
                is_valid = is_valid and beh_gate.passed
            print(f"[Stage 6] {prop.task_slug}: valid={is_valid} nop={nop_res.reward} oracle={oracle_res.reward}", flush=True)
            write_task_evidence(
                TaskEvidence(
                    task_name=prop.task_slug,
                    base_commit=args.commit,
                    valid=is_valid,
                    gates=stage6_gates,
                ),
                out_dir / "evidence" / f"{prop.task_slug}.json",
            )
            if is_valid:
                validated_tasks.append(prop.task_slug)
                covered_buckets.add(prop.bucket)
            else:
                _maybe_queue_fallback("Stage 6", prop.bucket)

        summary = {
            "base_commit": args.commit,
            "model": llm_cfg.model,
            "models": {
                "propose": propose_cfg.model,
                "author": llm_cfg.model,
                "judge": LLMConfig.judge_from_env().model,
                "solver": LLMConfig.for_role("solver").model,
            },
            "requested": args.n,
            "selected": len(selected),
            "rejected": len(rejected),
            "author_failures": author_failures,
            "validated": validated_tasks,
            "llm_calls": [asdict(r) for r in llm_records],
            "llm_cache": (
                None
                if llm_cache is None
                else {
                    "mode": llm_cache.mode,
                    "dir": str(llm_cache.cache_dir),
                    "hits": llm_cache.hits + (propose_cache.hits if propose_cache and propose_cache is not llm_cache else 0),
                    "misses": llm_cache.misses + (propose_cache.misses if propose_cache and propose_cache is not llm_cache else 0),
                }
            ),
        }
        (out_dir / "run_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        write_evidence_report(out_dir)
        print(f"Run complete: {len(validated_tasks)}/{args.n} validated tasks -> {out_dir}")
        return 0 if len(validated_tasks) == args.n else 1

    if args.command == "validate":
        task_dir = Path(args.task)
        out_dir = Path(args.out)
        base_commit = "unknown"
        toml_path = task_dir / "task.toml"
        if toml_path.exists():
            base_commit = str(
                tomllib.loads(toml_path.read_text(encoding="utf-8"))
                .get("metadata", {})
                .get("base_commit", "unknown")
            )

        nop_res, oracle_res = validate_task_package(
            task_dir=task_dir,
            out_dir=out_dir,
            harbor_bin=args.harbor_bin,
        )
        gates = [
            GateRecord(
                gate="G1_nop",
                passed=nop_res.valid,
                detail=nop_res.failure_detail or f"reward={nop_res.reward} ({nop_res.reward_reason})",
                metrics={
                    "reward": nop_res.reward,
                    "p2p_exit": nop_res.p2p_exit,
                    "f2p_passed": nop_res.f2p_passed,
                    "f2p_total": nop_res.f2p_total,
                    "failure_classification": nop_res.failure_classification,
                    "failure_reasons": nop_res.failure_reasons,
                },
            ),
            GateRecord(
                gate="G2_oracle",
                passed=oracle_res.valid,
                detail=oracle_res.failure_detail or f"reward={oracle_res.reward} ({oracle_res.reward_reason})",
                metrics={
                    "reward": oracle_res.reward,
                    "p2p_exit": oracle_res.p2p_exit,
                    "f2p_passed": oracle_res.f2p_passed,
                    "f2p_total": oracle_res.f2p_total,
                },
            ),
            _run_alignment_gate(
                task_dir,
                skip_llm_judge=args.skip_llm_judge,
                strict_judge=args.strict_judge,
            ),
            check_hygiene(task_dir),
        ]
        if not args.skip_behavioral_novelty:
            gates.append(
                check_behavioral_novelty(
                    task_dir=task_dir,
                    repo_path=Path(args.repo) if args.repo else None,
                )
            )
        if args.with_mutation:
            gates.append(run_mutation_gate(task_dir=task_dir))
        if args.with_flakiness:
            gates.append(
                check_flakiness(
                    task_dir=task_dir,
                    out_dir=out_dir / "flakiness",
                    harbor_bin=args.harbor_bin,
                )
            )
        if args.with_solvability:
            gates.append(
                check_solvability_gate(
                    task_dir=task_dir,
                    k=args.solvability_k,
                    strict=args.strict_solvability,
                )
            )
        if args.with_alt_solution:
            gates.append(
                check_alternative_solution_gate(
                    task_dir=task_dir,
                    strict=args.strict_alt_solution,
                )
            )

        overall_valid = all(g.passed for g in gates)
        evidence = TaskEvidence(
            task_name=task_dir.name,
            base_commit=base_commit,
            valid=overall_valid,
            gates=gates,
        )
        ev_path = write_task_evidence(evidence, out_dir / "evidence.json")
        print(f"valid={overall_valid} nop={nop_res.reward} oracle={oracle_res.reward} evidence={ev_path}")
        return 0 if overall_valid else 1

    if args.command == "report":
        run_dir = Path(args.out)
        dest = Path(args.dest) if args.dest else None
        report_path = write_evidence_report(run_dir, out_path=dest)
        print(f"Report written -> {report_path}")
        return 0

    return 1


def _make_llm(args: argparse.Namespace, out_dir: Path) -> tuple[LLMConfig, ChatBackend, CachingBackend | None]:
    """Model config + backend for `factory run`: replay, record (default), or direct."""
    if args.replay:
        cache_dir = Path(args.replay)
        cfg = replay_config(cache_dir)
        cache = CachingBackend(cache_dir=cache_dir, config=cfg, mode="replay")
        print(f"[LLM] Replaying {cfg.model} responses from {cache_dir} (no model calls)", flush=True)
        return cfg, cache, cache
    cfg = LLMConfig.for_role("author", seed=args.seed)
    direct = OpenAIChatBackend(cfg)
    if args.no_llm_cache:
        return cfg, direct, None
    cache_dir = Path(args.llm_cache) if args.llm_cache else out_dir / "llm_cache"
    cache = CachingBackend(cache_dir=cache_dir, config=cfg, mode="record", inner=direct)
    return cfg, cache, cache


def _make_role_llms(
    args: argparse.Namespace,
    out_dir: Path,
) -> tuple[LLMConfig, ChatBackend, CachingBackend | None, LLMConfig, ChatBackend, CachingBackend | None]:
    """Return `(propose_cfg, propose_backend, propose_cache, author_cfg, author_backend, author_cache)`."""
    author_cfg, author_backend, author_cache = _make_llm(args, out_dir)
    if args.replay:
        cache_dir = Path(args.replay)
        propose_dir = cache_dir / "propose"
        if (propose_dir / "manifest.json").exists():
            propose_cfg = replay_config(propose_dir)
            propose_cache = CachingBackend(cache_dir=propose_dir, config=propose_cfg, mode="replay")
            return propose_cfg, propose_cache, propose_cache, author_cfg, author_backend, author_cache
        return author_cfg, author_backend, author_cache, author_cfg, author_backend, author_cache

    propose_cfg = LLMConfig.for_role("propose", seed=args.seed)
    if propose_cfg.model == author_cfg.model and propose_cfg.base_url == author_cfg.base_url:
        return author_cfg, author_backend, author_cache, author_cfg, author_backend, author_cache
    direct_propose = OpenAIChatBackend(propose_cfg)
    if args.no_llm_cache:
        return propose_cfg, direct_propose, None, author_cfg, author_backend, author_cache
    cache_dir = Path(args.llm_cache) if args.llm_cache else out_dir / "llm_cache"
    propose_cache = CachingBackend(cache_dir=cache_dir / "propose", config=propose_cfg, mode="record", inner=direct_propose)
    return propose_cfg, propose_cache, propose_cache, author_cfg, author_backend, author_cache


if __name__ == "__main__":
    sys.exit(main())
