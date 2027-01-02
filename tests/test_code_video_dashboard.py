"""Dashboard API do Code Video Generator (IMP-0037)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.dashboard.app import app
from src.video import code_video_routes
from src.video.code_video_contracts import CodeVideoSceneResult


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_scripts_endpoint_lists_nolan_and_shotlist(client: TestClient) -> None:
    res = client.get("/api/v1/code-video/scripts")
    assert res.status_code == 200
    scripts = res.json()["scripts"]
    assert isinstance(scripts, list)
    assert any("ep001" in item["filename"].lower() for item in scripts)


def test_generate_requires_source(client: TestClient) -> None:
    res = client.post("/api/v1/code-video/generate", json={})
    assert res.status_code == 422


def test_generate_rejects_path_traversal_script(client: TestClient) -> None:
    res = client.post(
        "/api/v1/code-video/generate",
        json={"script_filename": "../run_pilot_pipeline.py", "scene_id": 1},
    )
    assert res.status_code == 400


def _wait_job(client: TestClient, job_id: str, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/api/v1/code-video/jobs/{job_id}").json()
        if data["status"] in ("success", "error"):
            return data
        time.sleep(0.05)
    raise AssertionError("job não finalizou a tempo")


def test_generate_script_scene_job_and_artifact(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_root = tmp_path / "code_videos"
    monkeypatch.setattr(code_video_routes, "DEFAULT_OUTPUT_ROOT", output_root)

    scene_dir = output_root / "ep001" / "scene_01"
    scene_dir.mkdir(parents=True)
    video_file = scene_dir / "scene.mp4"
    video_file.write_bytes(b"FAKE-MP4")

    def fake_generate(request):
        return CodeVideoSceneResult(
            status="success",
            scene_id=1,
            episode_slug="ep001",
            output_dir=str(scene_dir),
            video_path=str(video_file),
            visual_path=str(scene_dir / "scene_visual.mp4"),
            html_path=str(scene_dir / "scene.html"),
            manifest_path=str(output_root / "ep001" / "manifest.json"),
            llm_attempts=1,
        )

    monkeypatch.setattr(code_video_routes, "generate_scene", fake_generate)

    res = client.post(
        "/api/v1/code-video/generate",
        json={
            "script_filename": "ep001_chernobyl_ptbr_shotlist.json",
            "scene_id": 1,
            "profile": "draft",
        },
    )
    assert res.status_code == 202
    job_id = res.json()["job_id"]

    job = _wait_job(client, job_id)
    assert job["status"] == "success", job.get("error")
    assert job["result"]["artifact_url"].endswith("scene.mp4")

    artifact = client.get(job["result"]["artifact_url"])
    assert artifact.status_code == 200
    assert artifact.headers["content-type"].startswith("video/mp4")


def test_generate_prompt_mode(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_root = tmp_path / "code_videos"
    monkeypatch.setattr(code_video_routes, "DEFAULT_OUTPUT_ROOT", output_root)

    def fake_generate(request):
        assert request.prompt
        return CodeVideoSceneResult(
            status="success",
            scene_id=1,
            episode_slug="prompt-avulso",
            output_dir=str(output_root / "prompt"),
        )

    monkeypatch.setattr(code_video_routes, "generate_scene", fake_generate)
    res = client.post(
        "/api/v1/code-video/generate",
        json={"prompt": "Cena com grafico de barras animado", "narration": "Teste."},
    )
    assert res.status_code == 202
    job = _wait_job(client, res.json()["job_id"])
    assert job["status"] == "success", job.get("error")


def test_artifact_path_traversal_blocked(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(code_video_routes, "DEFAULT_OUTPUT_ROOT", tmp_path)
    res = client.get("/api/v1/code-video/artifact", params={"path": "../../../../Windows/win.ini"})
    assert res.status_code in (403, 404)
