"""Orquestrador do Code Video Generator (IMP-0037 / ADR-029).

Liga roteiro Nolan/shotlist PT-BR -> Motion Brief refinado -> LLM de código
(HTML/GSAP) -> render determinístico -> narração/OST/SFX/mix -> mux -> QA e
manifest. O módulo é aditivo e todas as dependências pesadas são injetáveis
para testes sem rede, Chromium ou FFmpeg real.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

from src.video.code_video_audio import (
    NarrationOutcome,
    generate_bed_and_mix,
    mux_scene_audio,
    plan_scene_duration,
    synthesize_narration,
)
from src.video.code_video_contracts import (
    NARRATION_LEAD_SEC,
    CodeVideoBrief,
    CodeVideoManifest,
    CodeVideoRequest,
    CodeVideoSceneResult,
    ManifestSceneEntry,
    profile_dimensions,
    slugify,
)
from src.video.code_video_prompt import (
    build_code_video_prompt,
    build_repair_prompt,
    extract_html_from_llm_output,
    validate_scene_html,
)
from src.video.code_video_renderer import render_html_to_mp4
from src.video.motion_brief_compiler import compile_episode

logger = logging.getLogger("CodeVideoGenerator")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "data" / "scripts"
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "data" / "output" / "code_videos"

_GENERATOR_VERSION = "code-video-1.0"


class CodeVideoGeneratorError(RuntimeError):
    """Erro de orquestração do gerador de cenas por código."""


class SceneNotFoundError(CodeVideoGeneratorError):
    """Cena solicitada não existe no roteiro."""


class LLMUnavailableError(CodeVideoGeneratorError):
    """Nenhum callable de LLM local (opencode) disponível."""


class SceneGenerationInProgress(CodeVideoGeneratorError):
    """A mesma cena já está sendo gerada neste processo."""


# ---------------------------------------------------------------------------
# Estado concorrente (CHAOS-001: RLock + registry + DTOs imutáveis)
# ---------------------------------------------------------------------------

_LOCKS_GUARD = threading.RLock()
_SCENE_LOCKS: dict[str, threading.RLock] = {}
_MANIFEST_LOCKS: dict[str, threading.RLock] = {}

_IN_FLIGHT_GUARD = threading.RLock()
_IN_FLIGHT: set[str] = set()


def scene_lock(slug: str, scene_id: int | str) -> threading.RLock:
    """Lock reentrante compartilhado por slug+cena."""
    key = f"{slug}:{scene_id}"
    with _LOCKS_GUARD:
        lock = _SCENE_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _SCENE_LOCKS[key] = lock
        return lock


def manifest_lock(slug: str) -> threading.RLock:
    """Lock reentrante para leitura/escrita do manifesto de um episódio."""
    with _LOCKS_GUARD:
        lock = _MANIFEST_LOCKS.get(slug)
        if lock is None:
            lock = threading.RLock()
            _MANIFEST_LOCKS[slug] = lock
        return lock


def begin_in_flight(key: str) -> bool:
    """Registra cena em execução; retorna False se já houver execução."""
    with _IN_FLIGHT_GUARD:
        if key in _IN_FLIGHT:
            return False
        _IN_FLIGHT.add(key)
        return True


def end_in_flight(key: str) -> None:
    with _IN_FLIGHT_GUARD:
        _IN_FLIGHT.discard(key)


# ---------------------------------------------------------------------------
# Resolução de roteiro (dois schemas Nolan/PT-BR)
# ---------------------------------------------------------------------------


def scene_number(value: Any) -> int | None:
    """Extrai o número da cena de `3`, `'3'`, `'scene_03'` ou `'scene_scene_01'`."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if value is None:
        return None
    import re

    match = re.search(r"\d+", str(value))
    return int(match.group()) if match else None


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def resolve_scene_from_data(data: dict[str, Any], scene_id: int) -> ResolvedScene:
    """Normaliza uma cena dos schemas shotlist PT-BR ou manifesto Nolan."""
    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        raise SceneNotFoundError("Roteiro sem lista 'scenes'.")

    for raw in scenes:
        if not isinstance(raw, dict):
            continue
        raw_id = scene_number(raw.get("scene_id", raw.get("scene")))
        if raw_id != scene_id:
            continue

        is_ptbr = "narracao_ptbr" in raw or "narracao_ptbr" in data
        if is_ptbr:
            narration = str(raw.get("narracao_ptbr") or "")
            duration = _as_float(raw.get("duracao_sec"), 15.0)
            title = str(raw.get("titulo_cena") or "")
            visual_hint = " ".join(
                str(raw.get(k) or "")
                for k in ("direcao_visual", "asset_source", "notas")
            ).strip()
            source = "shotlist_ptbr"
        else:
            narration = str(raw.get("audio_text") or raw.get("narration") or "")
            duration = _as_float(raw.get("estimated_duration_sec"), 12.0)
            title = str(raw.get("title") or raw.get("name") or "")
            visual_hint = " ".join(
                str(raw.get(k) or "")
                for k in ("camera_direction", "visual_style_type", "hook_category")
            ).strip()
            source = "nolan_manifest"

        return ResolvedScene(
            scene_id=scene_id,
            episode_code=str(data.get("episode_id") or data.get("project_id") or "DF"),
            title=title,
            narration=narration,
            duration_sec=duration,
            role=str(raw.get("role") or raw.get("hook_category") or ""),
            sound_design=dict(raw.get("sound_design") or {}),
            visual_style_hint=visual_hint,
            source=source,
            raw=raw,
        )

    raise SceneNotFoundError(f"Cena {scene_id} não encontrada no roteiro.")


class ResolvedScene:
    """Cena normalizada (dataclass simples; o DTO de contrato é CodeVideoBrief)."""

    __slots__ = (
        "duration_sec",
        "episode_code",
        "narration",
        "raw",
        "role",
        "scene_id",
        "sound_design",
        "source",
        "title",
        "visual_style_hint",
    )

    def __init__(
        self,
        *,
        scene_id: int,
        episode_code: str,
        title: str,
        narration: str,
        duration_sec: float,
        role: str,
        sound_design: dict[str, Any],
        visual_style_hint: str,
        source: str,
        raw: dict[str, Any],
    ) -> None:
        self.scene_id = scene_id
        self.episode_code = episode_code
        self.title = title
        self.narration = narration
        self.duration_sec = duration_sec
        self.role = role
        self.sound_design = sound_design
        self.visual_style_hint = visual_style_hint
        self.source = source
        self.raw = raw


def _id_slug(value: str) -> str:
    """Slug que preserva underscores de IDs de projeto (ex.: nolan_soviet_glitch)."""
    cleaned = re_sub_non_id(value)
    return cleaned or "episode"


def re_sub_non_id(value: str) -> str:
    import re

    return re.sub(r"[^a-z0-9_-]+", "-", (value or "").strip().lower()).strip("-_")


def episode_slug_for(
    data: dict[str, Any] | None, script_path: Path | None, override: str
) -> str:
    if override:
        return override if _safe_slug(override) else slugify(override)
    data = data or {}
    episode_id = str(data.get("episode_id") or data.get("project_id") or "").strip()
    if episode_id:
        return _id_slug(episode_id)
    if script_path is not None:
        return slugify(Path(script_path).stem)
    return "episode"


def _safe_slug(value: str) -> bool:
    from src.video.code_video_contracts import is_safe_slug

    return is_safe_slug(value)


def resolve_script_file(script_path: str | Path) -> Path:
    """Resolve caminho do roteiro: relativo ao cwd ou a data/scripts."""
    path = Path(script_path)
    if not path.is_absolute():
        cwd_candidate = Path.cwd() / path
        if cwd_candidate.exists():
            path = cwd_candidate
        else:
            scripts_candidate = SCRIPTS_DIR / path
            if scripts_candidate.exists():
                path = scripts_candidate
    return path.resolve()


def load_script_data(script_path: str | Path) -> tuple[Path, dict[str, Any]]:
    path = resolve_script_file(script_path)
    if not path.is_file():
        raise CodeVideoGeneratorError(f"Roteiro não encontrado: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CodeVideoGeneratorError(f"Roteiro inválido ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise CodeVideoGeneratorError("Roteiro deve ser um objeto JSON.")
    return path, data


def list_script_summaries(scripts_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """Lista roteiros Nolan/shotlist para o seletor do dashboard."""
    directory = Path(scripts_dir) if scripts_dir else SCRIPTS_DIR
    if not directory.is_dir():
        return []
    summaries: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
            continue
        scenes_out: list[dict[str, Any]] = []
        for index, raw in enumerate(data["scenes"], start=1):
            if not isinstance(raw, dict):
                continue
            sid = scene_number(raw.get("scene_id", raw.get("scene", index))) or index
            narration = str(raw.get("narracao_ptbr") or raw.get("audio_text") or "")
            duration = _as_float(
                raw.get("duracao_sec", raw.get("estimated_duration_sec")), 0.0
            )
            scenes_out.append(
                {
                    "scene_id": sid,
                    "title": str(raw.get("titulo_cena") or raw.get("title") or ""),
                    "duration_sec": duration,
                    "role": str(raw.get("role") or ""),
                    "narration_preview": narration[:180],
                }
            )
        kind = (
            "shotlist_ptbr"
            if data.get("episode_id")
            and any("narracao_ptbr" in s for s in data["scenes"] if isinstance(s, dict))
            else "nolan_manifest"
            if data.get("project_id")
            else "unknown"
        )
        summaries.append(
            {
                "filename": path.name,
                "script_path": str(path),
                "episode_id": str(data.get("episode_id") or data.get("project_id") or ""),
                "title": str(data.get("title") or path.stem),
                "schema_kind": kind,
                "scene_count": len(scenes_out),
                "scenes": scenes_out,
            }
        )
    return summaries


# ---------------------------------------------------------------------------
# Descoberta de clipes para o render final
# ---------------------------------------------------------------------------


def _script_matches(stored_path: str, query_path: str | Path | None) -> bool:
    if query_path is None:
        return True
    if not stored_path:
        return False
    try:
        if Path(stored_path).resolve() == Path(query_path).resolve():
            return True
    except OSError:
        logger.warning("Falha ao resolver caminho de script para match", exc_info=True)
    return Path(stored_path).name == Path(query_path).name


def find_code_video_clip(
    script_path: str | Path | None,
    scene_id: int | str,
    *,
    output_root: Path | str | None = None,
) -> Path | None:
    """Localiza o clipe code-video de uma cena (manifesto primeiro, glob depois)."""
    root = Path(output_root) if output_root else DEFAULT_OUTPUT_ROOT
    number = scene_number(scene_id)
    if number is None or not root.is_dir():
        return None

    for manifest_path in sorted(root.glob("*/manifest.json")):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if script_path is not None and not _script_matches(
            str(manifest.get("script_path") or ""), script_path
        ):
            continue
        for entry in manifest.get("scenes", []):
            if scene_number(entry.get("scene_id")) != number:
                continue
            scene_dir = manifest_path.parent / f"scene_{number:02d}"
            for name in ("scene_visual.mp4", "scene.mp4"):
                candidate = scene_dir / name
                if candidate.is_file():
                    return candidate

    # Fallback por glob só quando não há roteiro para casar.
    if script_path is None:
        for pattern in (
            f"*/scene_{number:02d}/scene_visual.mp4",
            f"*/scene_{number}/scene_visual.mp4",
            f"*/scene_{number:02d}/scene.mp4",
        ):
            hits = sorted(root.glob(pattern))
            if hits:
                return hits[0]
    return None


# ---------------------------------------------------------------------------
# Manifesto
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{threading.get_ident()}")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def upsert_manifest(
    output_root: Path,
    slug: str,
    *,
    script_path: str,
    entry: ManifestSceneEntry,
) -> Path:
    """Insere/atualiza a cena no manifesto do episódio (atômico + lock)."""
    episode_dir = output_root / slug
    manifest_path = episode_dir / "manifest.json"
    with manifest_lock(slug):
        scenes: list[ManifestSceneEntry] = []
        if manifest_path.is_file():
            try:
                existing = CodeVideoManifest.model_validate_json(
                    manifest_path.read_text(encoding="utf-8")
                )
                scenes = [s for s in existing.scenes if s.scene_id != entry.scene_id]
            except Exception:  # noqa: BLE001 - manifesto corrompido não bloqueia
                scenes = []
        scenes.append(entry)
        scenes.sort(key=lambda s: s.scene_id)
        manifest = CodeVideoManifest(
            episode_slug=slug,
            script_path=script_path,
            updated_at=_now_iso(),
            scenes=tuple(scenes),
        )
        payload = json.loads(manifest.model_dump_json())
        _atomic_write_json(manifest_path, payload)
        # snapshot por cena para consumo direto no diretório da cena
        scene_dir = episode_dir / f"scene_{entry.scene_id:02d}"
        scene_dir.mkdir(parents=True, exist_ok=True)
        _atomic_write_json(scene_dir / "manifest.json", payload)
    return manifest_path


# ---------------------------------------------------------------------------
# Brief
# ---------------------------------------------------------------------------


def _brief_from_motion_plan(
    data: dict[str, Any], scene_id: int
) -> tuple[str, str, str, str, str, str]:
    plan = compile_episode(data, profile="zero_quota")
    motion = plan.brief_for(scene_id)
    if motion is None:
        return ("kinetic_type", "slow_push_in", "", "", "#DC2626", "")
    archetype = getattr(motion.archetype, "value", str(motion.archetype))
    camera = getattr(motion.camera.rig, "value", str(motion.camera.rig))
    return (
        str(archetype),
        str(camera),
        motion.on_screen.headline,
        motion.on_screen.kicker,
        motion.on_screen.accent,
        motion.on_screen.source_line,
    )


def _build_brief(
    request: CodeVideoRequest,
    resolved: ResolvedScene,
    *,
    slug: str,
    final_duration: float,
    width: int,
    height: int,
    fps: int,
    motion_fields: tuple[str, str, str, str, str, str] | None,
) -> CodeVideoBrief:
    if motion_fields is not None:
        archetype, camera_rig, headline, kicker, accent, source_line = motion_fields
    else:
        archetype, camera_rig = "kinetic_type", "slow_push_in"
        headline = request.title or resolved.title or "CODE VIDEO"
        kicker = resolved.episode_code
        accent, source_line = "#DC2626", ""

    brief = CodeVideoBrief(
        scene_id=resolved.scene_id,
        episode_code=resolved.episode_code,
        episode_slug=slug,
        title=resolved.title or request.title,
        role=resolved.role,
        language=request.language,
        narration=resolved.narration,
        requested_duration_sec=resolved.duration_sec or request.duration_sec,
        duration_sec=final_duration,
        width=width,
        height=height,
        fps=fps,
        profile=request.profile,
        aspect_ratio=request.aspect_ratio,
        archetype=archetype,
        camera_rig=camera_rig,
        headline=headline,
        kicker=kicker,
        accent=accent or "#DC2626",
        stamp="",
        source_line=source_line,
        visual_style_hint=resolved.visual_style_hint,
        sound_design=resolved.sound_design,
        refined_prompt="",
    )
    prompt = build_code_video_prompt(brief)
    return brief.model_copy(update={"refined_prompt": prompt})


# ---------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------


def _default_llm_call(model: str | None) -> Any:
    from src.video.motion_headline_enrichment import make_opencode_llm_call

    return make_opencode_llm_call(model=model)


def _resolve_inputs(
    request: CodeVideoRequest,
) -> tuple[ResolvedScene, dict[str, Any] | None, Path | None]:
    if request.script_path and request.scene_id is not None:
        script_path, data = load_script_data(request.script_path)
        resolved = resolve_scene_from_data(data, request.scene_id)
        return resolved, data, script_path

    resolved = ResolvedScene(
        scene_id=request.scene_id or 1,
        episode_code=request.episode_code or "PROMPT",
        title=request.title or "Prompt Avulso",
        narration=request.narration,
        duration_sec=request.duration_sec,
        role="prompt",
        sound_design={},
        visual_style_hint=request.prompt,
        source="prompt",
        raw={"prompt": request.prompt},
    )
    return resolved, None, None


def plan_scene(request: CodeVideoRequest) -> CodeVideoSceneResult:
    """Dry-run: resolve cena/slug/dimensões sem efeitos colaterais."""
    resolved, _data, script_path = _resolve_inputs(request)
    slug = episode_slug_for(
        _data, script_path, request.episode_slug
    )
    root = Path(request.output_root) if request.output_root else DEFAULT_OUTPUT_ROOT
    scene_dir = root / slug / f"scene_{resolved.scene_id:02d}"
    return CodeVideoSceneResult(
        status="dry_run",
        scene_id=resolved.scene_id,
        episode_slug=slug,
        output_dir=str(scene_dir),
        warnings=("dry-run: nenhum LLM, render ou áudio executado.",),
    )


def generate_scene(
    request: CodeVideoRequest,
    *,
    llm_call: Any | None = None,
    output_root: Path | str | None = None,
    ffmpeg_bin: str | None = None,
) -> CodeVideoSceneResult:
    """Gera uma cena completa (HTML por LLM + vídeo + áudio + manifest)."""
    resolved, script_data, script_path = _resolve_inputs(request)
    slug = episode_slug_for(script_data, script_path, request.episode_slug)
    root = Path(output_root) if output_root else (
        Path(request.output_root) if request.output_root else DEFAULT_OUTPUT_ROOT
    )
    scene_dir = root / slug / f"scene_{resolved.scene_id:02d}"
    scene_dir.mkdir(parents=True, exist_ok=True)

    in_flight_key = f"{slug}:scene:{resolved.scene_id}"
    if not begin_in_flight(in_flight_key):
        raise SceneGenerationInProgress(
            f"Cena {resolved.scene_id} de {slug} já está em geração neste processo."
        )

    try:
        # 1) Narração primeiro: a duração medida manda no timeline.
        narration_text = resolved.narration or request.narration
        narration_outcome: NarrationOutcome | None = None
        if request.audio_enabled and narration_text.strip():
            narration_outcome = synthesize_narration(
                narration_text,
                scene_dir,
                engine=request.tts_engine,
                voice=request.voice,
                language=request.language,
            )
        narration_duration = (
            narration_outcome.duration_sec if narration_outcome else 0.0
        )
        final_duration = plan_scene_duration(
            resolved.duration_sec or request.duration_sec, narration_duration
        )

        width, height, fps = profile_dimensions(request.profile, request.aspect_ratio)

        # 2) Motion brief refiner (apenas para cenas de roteiro).
        motion_fields: tuple[str, str, str, str, str, str] | None = None
        if script_data is not None:
            try:
                motion_fields = _brief_from_motion_plan(
                    script_data, resolved.scene_id
                )
            except Exception as exc:  # noqa: BLE001 - brief é enriquecimento
                logger.warning("Motion brief indisponível para cena %s: %s", resolved.scene_id, exc)

        brief = _build_brief(
            request,
            resolved,
            slug=slug,
            final_duration=final_duration,
            width=width,
            height=height,
            fps=fps,
            motion_fields=motion_fields,
        )
        brief_path = scene_dir / "brief.json"
        brief_path.write_text(brief.model_dump_json(indent=2), encoding="utf-8")

        # 3) LLM de código + loop de reparo.
        call = llm_call if llm_call is not None else _default_llm_call(request.llm_model)
        if call is None:
            raise LLMUnavailableError(
                "CLI do OpenCode não encontrada para gerar o código da cena. "
                "Instale/configure `opencode` ou injete um llm_call."
            )

        html = ""
        validation = None
        attempts = 0
        last_errors: list[str] = []
        for attempt in range(request.max_repair_attempts + 1):
            if attempt == 0:
                prompt = brief.refined_prompt
            else:
                prompt = build_repair_prompt(brief, html, last_errors)
            raw = call(prompt)
            attempts += 1
            html = extract_html_from_llm_output(raw)
            validation = validate_scene_html(
                html, expected_duration_sec=final_duration
            )
            if validation.ok:
                break
            last_errors = list(validation.errors)
            logger.info(
                "Cena %s: HTML rejeitado (tentativa %s): %s",
                resolved.scene_id,
                attempts,
                last_errors[:3],
            )

        if validation is None or not validation.ok:
            rejected = scene_dir / "scene.rejected.html"
            rejected.write_text(html or "", encoding="utf-8")
            raise CodeVideoGeneratorError(
                "HTML da LLM inválido após reparos: "
                + "; ".join(last_errors[:6])
            )

        html_path = scene_dir / "scene.html"
        html_path.write_text(html, encoding="utf-8")

        # 4) Render visual determinístico.
        visual_path = scene_dir / "scene_visual.mp4"
        render_result = render_html_to_mp4(
            html_path=html_path,
            output_mp4=visual_path,
            width=width,
            height=height,
            fps=fps,
            duration_sec=final_duration,
            ffmpeg_bin=ffmpeg_bin or "ffmpeg",
        )

        # 5) Áudio (OST + SFX/Foley + narração) e mux.
        audio_result = None
        mix_path: Path | None = None
        if request.audio_enabled and narration_outcome is not None:
            audio_result = generate_bed_and_mix(
                scene_dir,
                final_duration_sec=final_duration,
                narration_path=narration_outcome.path,
                narration_duration_sec=narration_duration,
                ffmpeg_bin=ffmpeg_bin,
            )
            if audio_result.stems.mix_path:
                mix_path = Path(audio_result.stems.mix_path)

        final_video = scene_dir / "scene.mp4"
        if mix_path is not None and mix_path.is_file():
            mux_scene_audio(
                visual_path=visual_path,
                audio_path=mix_path,
                output_path=final_video,
                duration_sec=final_duration,
                ffmpeg_bin=ffmpeg_bin,
            )
        else:
            shutil.copyfile(visual_path, final_video)

        # 6) Timeline sound-first (compatível com editorial_qa).
        cues: list[dict[str, Any]] = []
        if narration_text.strip():
            cues.append(
                {
                    "cue_id": "cue_01",
                    "startSec": NARRATION_LEAD_SEC,
                    "endSec": round(NARRATION_LEAD_SEC + narration_duration, 3),
                    "text": narration_text.strip(),
                }
            )
        timeline = {
            "schema_version": "1.0",
            "scene_id": resolved.scene_id,
            "duration_sec": final_duration,
            "visual_cut_sec": [0.0],
            "cues": cues,
        }
        timeline_path = scene_dir / "timeline.json"
        _atomic_write_json(timeline_path, timeline)

        # 7) QA básico de artefatos (QA pesado fica no scripts/qa_frame_audit.py).
        qa_payload = {
            "scene_id": resolved.scene_id,
            "episode_slug": slug,
            "duration_sec": final_duration,
            "width": width,
            "height": height,
            "fps": fps,
            "has_audio": audio_result is not None,
            "lufs": audio_result.lufs if audio_result else None,
            "checks": {
                "html_valid": True,
                "visual_rendered": visual_path.is_file(),
                "final_muxed": final_video.is_file(),
                "timeline_written": timeline_path.is_file(),
            },
        }
        qa_path = scene_dir / "qa.json"
        _atomic_write_json(qa_path, qa_payload)

        # 8) Manifesto + hash.
        entry = ManifestSceneEntry(
            scene_id=resolved.scene_id,
            title=resolved.title,
            duration_sec=final_duration,
            video_path=str(final_video),
            visual_path=str(visual_path),
            html_path=str(html_path),
            brief_path=str(brief_path),
            sha256_video=_sha256_file(final_video),
            generated_at=_now_iso(),
            generator_version=_GENERATOR_VERSION,
        )
        manifest_path = upsert_manifest(
            root,
            slug,
            script_path=str(script_path) if script_path else "",
            entry=entry,
        )

        warnings: list[str] = []
        if narration_outcome and narration_outcome.warnings:
            warnings.extend(narration_outcome.warnings)

        return CodeVideoSceneResult(
            status="success",
            scene_id=resolved.scene_id,
            episode_slug=slug,
            output_dir=str(scene_dir),
            video_path=str(final_video),
            visual_path=str(visual_path),
            html_path=str(html_path),
            brief_path=str(brief_path),
            timeline_path=str(timeline_path),
            qa_path=str(qa_path),
            manifest_path=str(manifest_path),
            audio=audio_result,
            render=render_result,
            llm_attempts=attempts,
            warnings=tuple(warnings),
        )
    finally:
        end_in_flight(in_flight_key)
