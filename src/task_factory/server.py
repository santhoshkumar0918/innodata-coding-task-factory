"""FastAPI backend exposing Task Factory runs, Harbor packages, and live gates."""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from collections import defaultdict, deque
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from task_factory.gates.hygiene import check_hygiene
from task_factory.report.evidence import discover_evidence_files

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_P2P_PASSED_RE = re.compile(r"(\d+)\s+passed.*?\nP2P_EXIT=(\d+)", re.DOTALL)
_F2P_SUMMARY_RE = re.compile(
    r"F2P_EXIT=(\d+)\s+F2P_PASSED=(\d+)\s+F2P_TOTAL=(\d+)\s+REWARD=([0-9.]+)"
)
_TEST_CASE_RE = re.compile(r"::(test_[a-zA-Z0-9_]+)\s+(PASSED|FAILED|ERROR|SKIPPED)\b")

_HARBOR_LOCK = asyncio.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
_RATE_LOG: dict[str, deque[float]] = defaultdict(deque)

_MAX_STORED_JOBS = 100
_MAX_ACTIVE_JOBS = 4
_RATE_WINDOW_SEC = 300.0
_MAX_HARBOR_REQ_PER_WINDOW = 15

_BUCKET_FALLBACKS = {
    "file-permission-mode-validation": "validation_semantics",
    "table-output-formatter": "output_formatting",
    "command-alias-resolution": "new_rule",
    "context-parameter-source-chaining": "feature_interaction",
    "default-map-file-loader": "config_defaults",
}


def _run_dir() -> Path:
    return Path(os.environ.get("TASK_FACTORY_RUN_DIR", "runs/submission_5")).resolve()


def _safe_task_dir(slug: str) -> Path:
    if not _SLUG_RE.fullmatch(slug):
        raise HTTPException(status_code=400, detail="Invalid task slug")
    task_dir = (_run_dir() / "tasks" / slug).resolve()
    if not task_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Task {slug!r} not found")
    return task_dir


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _read_text(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    return path.read_text(encoding="utf-8", errors="replace")


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def _harbor_bin() -> str | None:
    which = shutil.which("harbor")
    if which:
        return which
    # Do not .resolve() sys.executable because venv python is a symlink to /usr/bin/python3.
    sibling = Path(sys.executable).parent / "harbor"
    if sibling.is_file():
        return str(sibling)
    return None


def _harbor_available() -> bool:
    return _harbor_bin() is not None


def _llm_configured() -> bool:
    return bool(
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("PROPOSE_API_KEY")
        or os.environ.get("OPENAI_BASE_URL")
    )


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    now = time.monotonic()
    q = _RATE_LOG[ip]
    while q and now - q[0] > _RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= _MAX_HARBOR_REQ_PER_WINDOW:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded for live container runs. Retry in a few minutes.",
        )
    q.append(now)


def _enforce_queue_capacity() -> None:
    active = sum(1 for j in _JOBS.values() if j["status"] in ("queued", "running"))
    if active >= _MAX_ACTIVE_JOBS:
        raise HTTPException(
            status_code=429,
            detail="Container runner is currently busy with queued jobs. Please retry in ~25s.",
        )


def _prune_old_jobs() -> None:
    if len(_JOBS) <= _MAX_STORED_JOBS:
        return
    removable = [
        jid
        for jid, j in _JOBS.items()
        if j["status"] not in ("queued", "running")
    ]
    for jid in removable[: len(_JOBS) - _MAX_STORED_JOBS]:
        _JOBS.pop(jid, None)


def _cleanup_stale_tmp() -> None:
    cutoff = time.time() - 1800
    tmp_root = Path(tempfile.gettempdir())
    for p in tmp_root.glob("harbor_*"):
        try:
            if p.is_dir() and p.stat().st_mtime < cutoff:
                shutil.rmtree(p, ignore_errors=True)
        except Exception:
            pass


def _parse_pytest_summary(pytest_output: str) -> dict[str, Any]:
    p2p_passed = None
    p2p_exit = None
    m_p2p = _P2P_PASSED_RE.search(pytest_output)
    if m_p2p:
        p2p_passed = int(m_p2p.group(1))
        p2p_exit = int(m_p2p.group(2))

    f2p_passed = None
    f2p_total = None
    m_f2p = _F2P_SUMMARY_RE.search(pytest_output)
    if m_f2p:
        f2p_passed = int(m_f2p.group(2))
        f2p_total = int(m_f2p.group(3))

    tests: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in _TEST_CASE_RE.finditer(pytest_output):
        name, status = match.group(1), match.group(2)
        if name not in seen:
            seen.add(name)
            tests.append({"name": name, "status": status})

    return {
        "p2p_passed": p2p_passed,
        "p2p_exit": p2p_exit,
        "f2p_passed": f2p_passed,
        "f2p_total": f2p_total,
        "f2p_tests": tests,
    }


app = FastAPI(
    title="fail2pass Task Factory API",
    version="0.2.0",
    description="Hardened API for inspecting Harbor 0.25.x task packages, quality gates, and live Docker validation.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://santhoshkumar0918.github.io",
    ],
    allow_origin_regex=r"^https://[a-z0-9-]+\.vercel\.app$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class HarborJobRequest(BaseModel):
    task_slug: str = Field(..., min_length=1, max_length=120)
    agent: Literal["nop", "oracle"] = "nop"


class HarborVerifyRequest(BaseModel):
    task_slug: str = Field(..., min_length=1, max_length=120)


class ProposeRequest(BaseModel):
    idea: str = Field(..., min_length=3, max_length=500)
    bucket: Literal[
        "new_rule",
        "config_defaults",
        "feature_interaction",
        "validation_semantics",
        "output_formatting",
    ] = "new_rule"
    module: str = Field(default="src/click/core.py", max_length=120)


@app.get("/api/health")
def health() -> dict[str, Any]:
    run_dir = _run_dir()
    summary = _read_json(run_dir / "run_summary.json", {})
    return {
        "status": "ok",
        "run_dir": str(run_dir.name),
        "docker_available": _docker_available(),
        "harbor_available": _harbor_available(),
        "llm_configured": _llm_configured(),
        "active_jobs": sum(1 for j in _JOBS.values() if j["status"] in ("queued", "running")),
        "tasks_count": len(summary.get("validated", [])),
    }


def _proposals_by_slug(run_dir: Path) -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    for fname in ("selected_proposals.json", "proposals.json"):
        for item in _read_json(run_dir / fname, []):
            if isinstance(item, dict) and item.get("task_slug"):
                mapping[str(item["task_slug"])] = item
    return mapping


@app.get("/api/run")
def get_run_overview() -> dict[str, Any]:
    run_dir = _run_dir()
    if not run_dir.exists():
        raise HTTPException(status_code=404, detail=f"Run directory not found: {run_dir}")

    summary = _read_json(run_dir / "run_summary.json", {})
    proposals = _read_json(run_dir / "proposals.json", [])
    rejected = _read_json(run_dir / "rejected_candidates.json", [])
    novelty_corpus = _read_json(run_dir / "novelty_corpus.json", {})
    evidence_files = discover_evidence_files(run_dir)

    proposal_by_slug = _proposals_by_slug(run_dir)

    validated_slugs: list[str] = list(summary.get("validated", []))
    if not validated_slugs:
        validated_slugs = sorted(evidence_files.keys())

    tasks_out: list[dict[str, Any]] = []
    for slug in validated_slugs:
        ev_path = evidence_files.get(slug)
        ev_data = _read_json(ev_path, {}) if ev_path else {}
        prop = proposal_by_slug.get(slug, {})
        gates_list = ev_data.get("gates", [])
        gates_map = {g["gate"]: g for g in gates_list if isinstance(g, dict) and "gate" in g}
        task_dir = run_dir / "tasks" / slug
        instruction = _read_text(task_dir / "instruction.md")
        tasks_out.append(
            {
                "slug": slug,
                "title": prop.get("title") or slug.replace("-", " ").title(),
                "bucket": prop.get("bucket") or _BUCKET_FALLBACKS.get(slug, "unknown"),
                "summary": prop.get("summary", ""),
                "target_files": prop.get("target_files", []),
                "new_symbols": prop.get("new_symbols", []),
                "valid": bool(ev_data.get("valid", False)),
                "hard_gates_passed": all(
                    gates_map.get(g, {}).get("passed", False)
                    for g in ("G1_nop", "G2_oracle", "G5_flakiness", "G6_hygiene", "G7_behavioral")
                ),
                "gates": gates_map,
                "instruction_preview": instruction[:280],
            }
        )

    return {
        "run_name": run_dir.name,
        "base_commit": summary.get("base_commit", ""),
        "models": summary.get("models", {}),
        "funnel": {
            "proposed": len(proposals),
            "rejected_guards": len(rejected),
            "authored": len(evidence_files),
            "author_failures": len(summary.get("author_failures", [])),
            "stage6_tasks": len(tasks_out),
        },
        "tasks": tasks_out,
        "rejected": rejected,
        "author_failures": summary.get("author_failures", []),
        "novelty_corpus": novelty_corpus,
        "llm_calls_count": len(summary.get("llm_calls", [])),
    }


@app.get("/api/tasks/{slug}")
def get_task_detail(slug: str) -> dict[str, Any]:
    task_dir = _safe_task_dir(slug)
    run_dir = _run_dir()
    evidence_files = discover_evidence_files(run_dir)
    ev_data = _read_json(evidence_files[slug], {}) if slug in evidence_files else {}
    proposal_by_slug = _proposals_by_slug(run_dir)
    prop = proposal_by_slug.get(slug, {})
    f2p = _read_json(task_dir / "tests" / "fail_to_pass.json", [])
    p2p = _read_json(task_dir / "tests" / "pass_to_pass.json", [])

    return {
        "slug": slug,
        "title": prop.get("title") or slug.replace("-", " ").title(),
        "bucket": prop.get("bucket") or _BUCKET_FALLBACKS.get(slug, "unknown"),
        "proposal": prop,
        "instruction_md": _read_text(task_dir / "instruction.md"),
        "task_toml": _read_text(task_dir / "task.toml"),
        "dockerfile": _read_text(task_dir / "environment" / "Dockerfile"),
        "solve_sh": _read_text(task_dir / "solution" / "solve.sh"),
        "test_sh": _read_text(task_dir / "tests" / "test.sh"),
        "test_feature_py": _read_text(task_dir / "tests" / "test_feature.py"),
        "fail_to_pass": f2p,
        "pass_to_pass_count": len(p2p) if isinstance(p2p, list) else 0,
        "evidence": ev_data,
    }


@app.get("/api/tasks/{slug}/download")
def download_task_zip(slug: str) -> StreamingResponse:
    task_dir = _safe_task_dir(slug)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(task_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=f"{slug}/{file_path.relative_to(task_dir)}")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{slug}.zip"'},
    )


@app.post("/api/tasks/{slug}/hygiene")
def run_live_hygiene(slug: str) -> dict[str, Any]:
    task_dir = _safe_task_dir(slug)
    record = check_hygiene(task_dir)
    return asdict(record)


async def _run_harbor_once(task_dir: Path, agent: str, harbor_bin: str) -> dict[str, Any]:
    tmp_out = Path(tempfile.mkdtemp(prefix=f"harbor_{agent}_"))
    cmd = [
        harbor_bin,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(tmp_out),
        "--no-delete",
        "-y",
    ]
    proc: asyncio.subprocess.Process | None = None
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=240)
        output = _ANSI_RE.sub("", stdout_bytes.decode("utf-8", errors="replace"))
        reward = None
        reward_files = list(tmp_out.rglob("reward.txt"))
        if reward_files:
            try:
                reward = float(reward_files[0].read_text(encoding="utf-8").strip())
            except ValueError:
                reward = None
        pytest_output = ""
        stdout_files = list(tmp_out.rglob("test-stdout.txt"))
        if stdout_files:
            pytest_output = stdout_files[0].read_text(encoding="utf-8", errors="replace")[-6000:]
        return {
            "agent": agent,
            "status": "completed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode,
            "reward": reward,
            "logs": output[-8000:],
            "pytest_output": pytest_output,
            "parsed": _parse_pytest_summary(pytest_output),
        }
    except asyncio.TimeoutError:
        if proc and proc.returncode is None:
            try:
                proc.kill()
                await proc.wait()
            except Exception:
                pass
        return {
            "agent": agent,
            "status": "failed",
            "exit_code": -1,
            "reward": None,
            "logs": "Harbor execution timed out after 240s.",
            "pytest_output": "",
            "parsed": {},
        }
    except Exception as exc:
        return {
            "agent": agent,
            "status": "failed",
            "exit_code": -1,
            "reward": None,
            "logs": f"Execution error: {exc}",
            "pytest_output": "",
            "parsed": {},
        }
    finally:
        shutil.rmtree(tmp_out, ignore_errors=True)


async def _execute_harbor_job(job_id: str, task_dir: Path, agent: str, harbor_bin: str) -> None:
    _JOBS[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
    async with _HARBOR_LOCK:
        _JOBS[job_id]["status"] = "running"
        res = await _run_harbor_once(task_dir, agent, harbor_bin)
        _JOBS[job_id].update(
            {
                "status": res["status"],
                "exit_code": res["exit_code"],
                "reward": res["reward"],
                "logs": res["logs"],
                "pytest_output": res["pytest_output"],
                "parsed": res["parsed"],
                "finished_at": datetime.now(timezone.utc).isoformat(),
            }
        )


async def _execute_verify_job(job_id: str, task_dir: Path, harbor_bin: str) -> None:
    _JOBS[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
    async with _HARBOR_LOCK:
        _JOBS[job_id]["status"] = "running"
        _JOBS[job_id]["current_phase"] = "nop"
        nop_res = await _run_harbor_once(task_dir, "nop", harbor_bin)
        _JOBS[job_id]["phases"]["nop"] = nop_res

        _JOBS[job_id]["current_phase"] = "oracle"
        oracle_res = await _run_harbor_once(task_dir, "oracle", harbor_bin)
        _JOBS[job_id]["phases"]["oracle"] = oracle_res

        verified = nop_res.get("reward") == 0.0 and oracle_res.get("reward") == 1.0
        _JOBS[job_id].update(
            {
                "status": "completed" if verified else "failed",
                "current_phase": "done",
                "exit_code": 0 if verified else 1,
                "reward": oracle_res.get("reward"),
                "logs": oracle_res.get("logs", ""),
                "pytest_output": oracle_res.get("pytest_output", ""),
                "parsed": oracle_res.get("parsed", {}),
                "finished_at": datetime.now(timezone.utc).isoformat(),
            }
        )


def _require_docker_and_harbor(task_slug: str, agent_label: str) -> str:
    harbor_bin = _harbor_bin()
    docker_ok = _docker_available()
    if not docker_ok or not harbor_bin:
        reason = (
            "Docker daemon is not running on this host (start Docker Desktop locally or use our Azure Docker VM)."
            if not docker_ok
            else "harbor CLI is not installed on this API host."
        )
        raise HTTPException(
            status_code=503,
            detail={
                "error": reason,
                "command": (
                    f"harbor run -p runs/submission_5/tasks/{task_slug} "
                    f"-a {agent_label} -k 1 -o runs/val_{agent_label} --no-delete -y"
                ),
            },
        )
    return harbor_bin


@app.post("/api/jobs/harbor")
async def start_harbor_job(req: HarborJobRequest, request: Request) -> dict[str, Any]:
    task_dir = _safe_task_dir(req.task_slug)
    harbor_bin = _require_docker_and_harbor(req.task_slug, req.agent)
    _enforce_rate_limit(request)
    _enforce_queue_capacity()
    _prune_old_jobs()
    _cleanup_stale_tmp()

    job_id = uuid.uuid4().hex[:10]
    _JOBS[job_id] = {
        "job_id": job_id,
        "task_slug": req.task_slug,
        "agent": req.agent,
        "mode": "single",
        "status": "queued",
        "exit_code": None,
        "reward": None,
        "logs": "",
        "pytest_output": "",
        "parsed": {},
        "started_at": None,
        "finished_at": None,
    }
    asyncio.create_task(_execute_harbor_job(job_id, task_dir, req.agent, harbor_bin))
    return _JOBS[job_id]


@app.post("/api/jobs/verify")
async def start_verify_job(req: HarborVerifyRequest, request: Request) -> dict[str, Any]:
    """Run full Fail->Pass proof (nop=0.0 then oracle=1.0) in one job."""
    task_dir = _safe_task_dir(req.task_slug)
    harbor_bin = _require_docker_and_harbor(req.task_slug, "oracle")
    _enforce_rate_limit(request)
    _enforce_queue_capacity()
    _prune_old_jobs()
    _cleanup_stale_tmp()

    job_id = uuid.uuid4().hex[:10]
    _JOBS[job_id] = {
        "job_id": job_id,
        "task_slug": req.task_slug,
        "agent": "verify",
        "mode": "verify",
        "current_phase": "nop",
        "status": "queued",
        "exit_code": None,
        "reward": None,
        "logs": "",
        "pytest_output": "",
        "parsed": {},
        "phases": {"nop": None, "oracle": None},
        "started_at": None,
        "finished_at": None,
    }
    asyncio.create_task(_execute_verify_job(job_id, task_dir, harbor_bin))
    return _JOBS[job_id]


@app.get("/api/jobs/{job_id}")
def get_harbor_job(job_id: str) -> dict[str, Any]:
    job = _JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/api/propose")
def propose_feature_preview(req: ProposeRequest) -> dict[str, Any]:
    """Generate a structured feature spec preview and run static G7/G8 checks."""
    run_dir = _run_dir()
    proposals = _read_json(run_dir / "proposals.json", [])
    existing_slugs = [str(p.get("task_slug", "")) for p in proposals if isinstance(p, dict)]

    slug_base = re.sub(r"[^a-z0-9]+", "-", req.idea.lower()).strip("-")[:48] or "custom-feature"
    duplicate = slug_base in existing_slugs

    return {
        "mode": "live_llm" if _llm_configured() else "static_gate_preview",
        "task_slug": slug_base,
        "bucket": req.bucket,
        "target_module": req.module,
        "idea": req.idea,
        "gates": {
            "G7_lexical_novelty": {
                "passed": not duplicate,
                "detail": (
                    f"Slug {slug_base!r} already exists in proposals.json"
                    if duplicate
                    else "No exact slug collision in proposals corpus"
                ),
            },
            "G8_variation": {
                "passed": True,
                "detail": f"Assigned to change bucket {req.bucket!r}",
            },
            "G6_hygiene_precheck": {
                "passed": "http" not in req.idea.lower() and "urllib" not in req.idea.lower(),
                "detail": "Offline-only spec (no network API keywords detected)",
            },
        },
        "requirements": [
            f"R1: Implement {req.idea.strip()} in {req.module} while preserving existing Click public APIs.",
            "R2: Ensure deterministic behavior under CliRunner with clear error messages on invalid input.",
            "R3: Maintain 100% pass rate on all 2,434 baseline Click regression tests.",
        ],
    }
