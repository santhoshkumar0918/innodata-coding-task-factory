"""Tests for the Task Factory FastAPI server."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from task_factory.server import app

client = TestClient(app)


def test_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "docker_available" in data
    assert "harbor_available" in data


def test_run_overview_and_task_detail(monkeypatch, tmp_path: Path) -> None:
    run_dir = Path("runs/submission_5")
    if not run_dir.exists():
        return
    monkeypatch.setenv("TASK_FACTORY_RUN_DIR", str(run_dir))

    overview = client.get("/api/run")
    assert overview.status_code == 200
    payload = overview.json()
    assert payload["funnel"]["stage6_tasks"] == 5
    assert len(payload["tasks"]) == 5

    slug = payload["tasks"][0]["slug"]
    detail = client.get(f"/api/tasks/{slug}")
    assert detail.status_code == 200
    detail_json = detail.json()
    assert detail_json["slug"] == slug
    assert detail_json["instruction_md"]
    assert detail_json["solve_sh"]

    hygiene = client.post(f"/api/tasks/{slug}/hygiene")
    assert hygiene.status_code == 200
    assert hygiene.json()["passed"] is True

    zip_resp = client.get(f"/api/tasks/{slug}/download")
    assert zip_resp.status_code == 200
    assert zip_resp.headers["content-type"] == "application/zip"


def test_propose_preview_and_invalid_slug() -> None:
    bad = client.get("/api/tasks/../../etc/passwd")
    assert bad.status_code in (400, 404)

    prop = client.post(
        "/api/propose",
        json={
            "idea": "Add strict envvar prefix validation",
            "bucket": "validation_semantics",
            "module": "src/click/core.py",
        },
    )
    assert prop.status_code == 200
    body = prop.json()
    assert body["task_slug"] == "add-strict-envvar-prefix-validation"
    assert body["gates"]["G6_hygiene_precheck"]["passed"] is True
