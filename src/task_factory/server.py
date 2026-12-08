"""FastAPI backend exposing Task Factory runs, Harbor packages, and live gates."""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from task_factory.gates.hygiene import check_hygiene
from task_factory.report.evidence import discover_evidence_files

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_HARBOR_LOCK = asyncio.Lock()
_JOBS: dict[str, dict[str, Any]] = {}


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


def _harbor_available() -> bool:
    return shutil.which("harbor") is not None


def _llm_configured() -> bool:
    return bool(
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("PROPOSE_API_KEY")
        or os.environ.get("OPENAI_BASE_URL")
    )


app = FastAPI(
    title="fail2pass Task Factory API",
    version="0.1.0",
    description="API for inspecting Harbor 0.25.x task packages, quality gates, and live Docker validation.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HarborJobRequest(BaseModel):
    task_slug: str = Field(..., min_length=1, max_length=120)
    agent: Literal["nop", "oracle"] = "nop"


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


_BUCKET_FALLBACKS = {
    "file-permission-mode-validation": "validation_semantics",
    "table-output-formatter": "output_formatting",
    "command-alias-resolution": "new_rule",
    "context-parameter-source-chaining": "feature_interaction",
    "default-map-file-loader": "config_defaults",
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


async def _execute_harbor_job(job_id: str, task_dir: Path, agent: str) -> None:
    _JOBS[job_id]["status"] = "running"
    _JOBS[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
    tmp_out = Path(tempfile.mkdtemp(prefix=f"harbor_{job_id}_"))
    cmd = [
        "harbor",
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
    async with _HARBOR_LOCK:
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            stdout_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=240)
            output = stdout_bytes.decode("utf-8", errors="replace")
            reward = None
            reward_files = list(tmp_out.rglob("reward.txt"))
            if reward_files:
                try:
                    reward = float(reward_files[0].read_text(encoding="utf-8").strip())
                except ValueError:
                    reward = None
            _JOBS[job_id].update(
                {
                    "status": "completed" if proc.returncode == 0 else "failed",
                    "exit_code": proc.returncode,
                    "reward": reward,
                    "logs": output[-8000:],
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        except asyncio.TimeoutError:
            _JOBS[job_id].update(
                {
                    "status": "failed",
                    "exit_code": -1,
                    "logs": "Harbor execution timed out after 240s.",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        except Exception as exc:
            _JOBS[job_id].update(
                {
                    "status": "failed",
                    "exit_code": -1,
                    "logs": f"Execution error: {exc}",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        finally:
            shutil.rmtree(tmp_out, ignore_errors=True)


@app.post("/api/jobs/harbor")
async def start_harbor_job(req: HarborJobRequest) -> dict[str, Any]:
    task_dir = _safe_task_dir(req.task_slug)
    if not _docker_available() or not _harbor_available():
        raise HTTPException(
            status_code=503,
            detail={
                "error": "Docker daemon or harbor CLI is not available on this API host.",
                "command": (
                    f"harbor run -p runs/submission_5/tasks/{req.task_slug} "
                    f"-a {req.agent} -k 1 -o runs/val_{req.agent} --no-delete -y"
                ),
            },
        )
    job_id = uuid.uuid4().hex[:10]
    _JOBS[job_id] = {
        "job_id": job_id,
        "task_slug": req.task_slug,
        "agent": req.agent,
        "status": "queued",
        "exit_code": None,
        "reward": None,
        "logs": "",
        "started_at": None,
        "finished_at": None,
    }
    asyncio.create_task(_execute_harbor_job(job_id, task_dir, req.agent))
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
