"""Rotas FastAPI do Code Video Generator no Cinema Dashboard (IMP-0037).

Jobs em thread (o gerador é síncrono e pesado), registry em memória com lock,
confinamento de path para roteiros e artefatos. Os logs continuam no SSE
existente via ``dashboard.runner.broadcast_log``.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.dashboard import runner as dashboard_runner
from src.video.code_video_contracts import (
    DEFAULT_KOKORO_VOICE,
    AspectRatio,
    CodeVideoRequest,
    VideoProfile,
)
from src.video.code_video_generator import (
    DEFAULT_OUTPUT_ROOT,
    SCRIPTS_DIR,
    CodeVideoGeneratorError,
    SceneGenerationInProgress,
    generate_scene,
    list_script_summaries,
)

router = APIRouter(prefix="/api/v1/code-video", tags=["code-video"])

_JOBS_LOCK = threading.RLock()
_JOBS: dict[str, dict[str, Any]] = {}
_ACTIVE_KEYS: dict[str, str] = {}
_MAX_JOBS_KEPT = 50

_ALLOWED_ARTIFACT_SUFFIX = {".mp4", ".html", ".json", ".wav", ".mp3", ".jpg", ".png"}


class CodeVideoGenerateBody(BaseModel):
    """Payload do dashboard para gerar uma cena por código."""

    script_filename: str | None = Field(default=None, description="Basename em data/scripts.")
    scene_id: int | None = None
    prompt: str = ""
    narration: str = ""
    duration_sec: float = 15.0
    episode_slug: str = ""
    profile: str = VideoProfile.DRAFT.value
    aspect: str = AspectRatio.WIDESCREEN.value
    voice: str = DEFAULT_KOKORO_VOICE
    tts_engine: str = "kokoro"
    audio_enabled: bool = True


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _resolve_script_filename(filename: str) -> Path:
    """Confinamento: apenas basename dentro de data/scripts."""
    if not filename or Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Use apenas o nome do arquivo do roteiro.")
    scripts_root = SCRIPTS_DIR.resolve()
    path = (scripts_root / filename).resolve()
    try:
        path.relative_to(scripts_root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Roteiro fora do diretório permitido.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Roteiro não encontrado: {filename}")
    return path


def _artifact_url_for(video_path: str | None) -> str | None:
    if not video_path:
        return None
    try:
        relative = Path(video_path).resolve().relative_to(DEFAULT_OUTPUT_ROOT.resolve())
    except (OSError, ValueError):
        return None
    return f"/api/v1/code-video/artifact?path={relative.as_posix()}"


def _run_job(job_id: str, request: CodeVideoRequest, dedupe_key: str) -> None:
    with _JOBS_LOCK:
        if job_id in _JOBS:
            _JOBS[job_id]["status"] = "running"
    dashboard_runner.broadcast_log(f"🎬 [CodeVideo] job {job_id} iniciado", "CODE_VIDEO")
    try:
        result = generate_scene(request)
        payload = json.loads(result.model_dump_json())
        payload["artifact_url"] = _artifact_url_for(result.video_path)
        with _JOBS_LOCK:
            _JOBS[job_id].update(
                status=result.status,
                result=payload,
                error=None,
                finished_at=_now(),
            )
        dashboard_runner.broadcast_log(
            f"✅ [CodeVideo] cena {result.scene_id} pronta: {result.video_path}",
            "CODE_VIDEO",
        )
    except SceneGenerationInProgress as exc:
        with _JOBS_LOCK:
            _JOBS[job_id].update(status="error", error=str(exc), finished_at=_now())
        dashboard_runner.broadcast_log(f"⚠️ [CodeVideo] {exc}", "WARN")
    except CodeVideoGeneratorError as exc:
        with _JOBS_LOCK:
            _JOBS[job_id].update(status="error", error=str(exc), finished_at=_now())
        dashboard_runner.broadcast_log(f"❌ [CodeVideo] {exc}", "ERROR")
    except Exception as exc:
        logger = __import__("logging").getLogger("CodeVideoRoutes")
        logger.exception("Code video job failed")
        with _JOBS_LOCK:
            _JOBS[job_id].update(
                status="error", error=f"{type(exc).__name__}: {exc}", finished_at=_now()
            )
        dashboard_runner.broadcast_log(f"❌ [CodeVideo] falha inesperada: {exc}", "ERROR")
    finally:
        with _JOBS_LOCK:
            if _ACTIVE_KEYS.get(dedupe_key) == job_id:
                _ACTIVE_KEYS.pop(dedupe_key, None)
            # Mantém apenas os jobs mais recentes.
            if len(_JOBS) > _MAX_JOBS_KEPT:
                for old_id in list(_JOBS.keys())[: -_MAX_JOBS_KEPT]:
                    _JOBS.pop(old_id, None)


@router.get("/scripts")
def list_scripts() -> dict[str, Any]:
    """Lista roteiros Nolan/shotlist e suas cenas."""
    return {"scripts": list_script_summaries()}


@router.post("/generate", status_code=202)
def generate(body: CodeVideoGenerateBody) -> dict[str, Any]:
    """Dispara a geração de uma cena (job em background)."""
    if body.script_filename:
        script_path = _resolve_script_filename(body.script_filename)
        if body.scene_id is None:
            raise HTTPException(status_code=422, detail="scene_id é obrigatório para roteiro.")
        try:
            profile = VideoProfile(body.profile)
            aspect = AspectRatio(body.aspect)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Perfil/aspect inválido: {exc}") from exc
        request = CodeVideoRequest(
            script_path=str(script_path),
            scene_id=body.scene_id,
            prompt=body.prompt,
            narration=body.narration,
            episode_slug=body.episode_slug,
            duration_sec=body.duration_sec,
            profile=profile,
            aspect_ratio=aspect,
            voice=body.voice,
            tts_engine=body.tts_engine,  # type: ignore[arg-type]
            audio_enabled=body.audio_enabled,
        )
        dedupe_key = f"{script_path.name}:{body.scene_id}"
    elif body.prompt.strip():
        try:
            profile = VideoProfile(body.profile)
            aspect = AspectRatio(body.aspect)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"Perfil/aspect inválido: {exc}") from exc
        request = CodeVideoRequest(
            prompt=body.prompt,
            narration=body.narration,
            episode_slug=body.episode_slug,
            duration_sec=body.duration_sec,
            profile=profile,
            aspect_ratio=aspect,
            voice=body.voice,
            tts_engine=body.tts_engine,  # type: ignore[arg-type]
            audio_enabled=body.audio_enabled,
        )
        dedupe_key = f"prompt:{uuid.uuid4().hex}"
    else:
        raise HTTPException(
            status_code=422,
            detail="Informe script_filename+scene_id ou um prompt não vazio.",
        )

    with _JOBS_LOCK:
        existing = _ACTIVE_KEYS.get(dedupe_key)
        if existing:
            return {"job_id": existing, "status": "running", "duplicate": True}
        job_id = uuid.uuid4().hex[:12]
        _JOBS[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "dedupe_key": dedupe_key,
            "created_at": _now(),
            "request": body.model_dump(),
            "result": None,
            "error": None,
        }
        _ACTIVE_KEYS[dedupe_key] = job_id

    thread = threading.Thread(
        target=_run_job, args=(job_id, request, dedupe_key), daemon=True
    )
    thread.start()
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs")
def list_jobs() -> dict[str, Any]:
    with _JOBS_LOCK:
        jobs = sorted(_JOBS.values(), key=lambda job: job.get("created_at", ""), reverse=True)
    return {"jobs": jobs[:_MAX_JOBS_KEPT]}


@router.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job não encontrado.")
        return json.loads(json.dumps(job, ensure_ascii=False, default=str))


@router.get("/artifact")
def get_artifact(path: str) -> FileResponse:
    """Serve artefatos (mp4/html/json) confinados ao diretório code_videos."""
    root = DEFAULT_OUTPUT_ROOT.resolve()
    if not path:
        raise HTTPException(status_code=400, detail="Parâmetro path obrigatório.")
    target = (root / path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Caminho fora do diretório de artefatos.") from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Artefato não encontrado.")
    if target.suffix.lower() not in _ALLOWED_ARTIFACT_SUFFIX:
        raise HTTPException(status_code=403, detail="Tipo de arquivo não permitido.")
    media_type = {
        ".mp4": "video/mp4",
        ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
    }.get(target.suffix.lower(), "application/octet-stream")
    return FileResponse(target, media_type=media_type)
