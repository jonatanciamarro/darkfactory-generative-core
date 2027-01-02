"""Contratos do Code Video Generator (IMP-0037 / ADR-029).

DTOs Pydantic v2 imutáveis compartilhados por prompt refiner, renderer,
áudio, orquestrador, CLI e dashboard. Nenhuma lógica de I/O pesada vive aqui.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0"
GENERATOR_VERSION = "code-video-1.0"

# --- Kokoro v1.0 (vozes PT-BR) ---------------------------------------------
# Pins oficiais do release model-files-v1.0 de thewh1teagle/kokoro-onnx
# (sha256 também referenciado pelo projeto HyperFrames).
KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/voices-v1.0.bin"
)
KOKORO_MODEL_FILENAME = "kokoro-v1.0.onnx"
KOKORO_VOICES_FILENAME = "voices-v1.0.bin"
KOKORO_MODEL_SHA256 = (
    "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"
)
KOKORO_VOICES_SHA256 = (
    "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
)

DEFAULT_KOKORO_VOICE = "pf_dora"
DEFAULT_KOKORO_SPEED = 0.98
DEFAULT_EDGE_VOICE = "pt-BR-AntonioNeural"

# --- Limites de segurança/recursos -----------------------------------------
MAX_HTML_BYTES = 400_000
MAX_SCENE_DURATION_SEC = 120.0
MIN_SCENE_DURATION_SEC = 1.0
DURATION_TOLERANCE_SEC = 0.05
NARRATION_TAIL_SEC = 0.8
NARRATION_LEAD_SEC = 0.25
DEFAULT_REPAIR_ATTEMPTS = 2
MAX_REPAIR_ATTEMPTS = 3
LLM_TIMEOUT_SEC = 180
RENDER_FRAME_TIMEOUT_SEC = 30.0


class VideoProfile(str, Enum):
    """Perfil de render (mesmos nomes do pipeline)."""

    DRAFT = "draft"
    MASTER = "master"


class AspectRatio(str, Enum):
    WIDESCREEN = "16:9"
    VERTICAL = "9:16"
    SQUARE = "1:1"


# (width, height, fps) por perfil/aspect ratio.
PROFILE_SPECS: dict[VideoProfile, dict[AspectRatio, tuple[int, int, int]]] = {
    VideoProfile.DRAFT: {
        AspectRatio.WIDESCREEN: (1280, 720, 24),
        AspectRatio.VERTICAL: (720, 1280, 24),
        AspectRatio.SQUARE: (720, 720, 24),
    },
    VideoProfile.MASTER: {
        AspectRatio.WIDESCREEN: (1920, 1080, 30),
        AspectRatio.VERTICAL: (1080, 1920, 30),
        AspectRatio.SQUARE: (1080, 1080, 30),
    },
}


def profile_dimensions(
    profile: VideoProfile, aspect: AspectRatio
) -> tuple[int, int, int]:
    """Resolução/fps canônicos para perfil + aspect ratio."""
    return PROFILE_SPECS[profile][aspect]


_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_SLUG_STRIP_RE = re.compile(r"[^a-z0-9]+")


def is_safe_slug(value: str) -> bool:
    """Slug seguro para nome de diretório (sem path traversal)."""
    return bool(value) and bool(_SLUG_RE.fullmatch(value)) and ".." not in value


def slugify(value: str, *, fallback: str = "scene") -> str:
    """Normaliza texto livre em slug de diretório."""
    folded = (value or "").strip().lower()
    folded = _SLUG_STRIP_RE.sub("-", folded).strip("-_")
    if not folded:
        return fallback
    return folded[:64].strip("-_") or fallback


class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CodeVideoRequest(_FrozenModel):
    """Pedido de geração de uma cena por código."""

    script_path: str | None = None
    scene_id: int | None = Field(default=None, ge=1, le=100_000)
    prompt: str = ""
    narration: str = ""
    episode_slug: str = ""
    episode_code: str = ""
    title: str = ""
    duration_sec: float = Field(default=15.0, gt=0.0, le=MAX_SCENE_DURATION_SEC)
    profile: VideoProfile = VideoProfile.DRAFT
    aspect_ratio: AspectRatio = AspectRatio.WIDESCREEN
    language: str = "pt-BR"
    voice: str = DEFAULT_KOKORO_VOICE
    tts_engine: Literal["kokoro", "edge", "none"] = "kokoro"
    audio_enabled: bool = True
    llm_model: str | None = None
    max_repair_attempts: int = Field(
        default=DEFAULT_REPAIR_ATTEMPTS, ge=0, le=MAX_REPAIR_ATTEMPTS
    )
    output_root: str | None = None

    @model_validator(mode="after")
    def _validate_source_and_slug(self) -> CodeVideoRequest:
        has_script_scene = bool(self.script_path and self.scene_id is not None)
        has_prompt = bool(self.prompt.strip())
        if not has_script_scene and not has_prompt:
            raise ValueError(
                "Informe script_path + scene_id (cena Nolan) ou um prompt livre."
            )
        if self.episode_slug and not is_safe_slug(self.episode_slug):
            raise ValueError(
                "episode_slug inválido: use apenas [a-z0-9_-], sem path traversal."
            )
        return self


class CodeVideoBrief(_FrozenModel):
    """Brief refinado e autossuficiente entregue à LLM de código."""

    schema_version: str = SCHEMA_VERSION
    scene_id: int = Field(ge=1)
    episode_code: str = "DF-ARCHIVE"
    episode_slug: str
    title: str = ""
    role: str = ""
    language: str = "pt-BR"
    narration: str = ""
    requested_duration_sec: float = Field(gt=0.0)
    duration_sec: float = Field(gt=0.0)
    width: int = Field(ge=16)
    height: int = Field(ge=16)
    fps: int = Field(ge=1, le=120)
    profile: VideoProfile
    aspect_ratio: AspectRatio
    archetype: str = "kinetic_type"
    camera_rig: str = "slow_push_in"
    headline: str = ""
    kicker: str = ""
    accent: str = "#DC2626"
    stamp: str = ""
    source_line: str = ""
    visual_style_hint: str = ""
    sound_design: dict[str, Any] = Field(default_factory=dict)
    refined_prompt: str
    source_hash: str = ""


class HtmlValidationResult(_FrozenModel):
    """Resultado da validação estática do HTML gerado pela LLM."""

    ok: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    declared_duration_sec: float | None = None
    has_timeline: bool = False


class AudioStems(_FrozenModel):
    narration_path: str | None = None
    ost_path: str | None = None
    sfx_path: str | None = None
    sub_path: str | None = None
    mix_path: str | None = None


class CodeVideoAudioResult(_FrozenModel):
    engine_used: str
    narration_duration_sec: float = 0.0
    final_duration_sec: float = Field(gt=0.0)
    stems: AudioStems = Field(default_factory=AudioStems)
    lufs: float | None = None
    true_peak_db: float | None = None
    warnings: tuple[str, ...] = ()


class CodeVideoRenderResult(_FrozenModel):
    visual_path: str
    frame_count: int = Field(ge=1)
    fps: int
    width: int
    height: int
    duration_sec: float
    render_seconds: float = Field(ge=0.0)
    backend: str = "playwright_chromium_ffmpeg"


class CodeVideoSceneResult(_FrozenModel):
    status: Literal["success", "dry_run", "error"]
    scene_id: int
    episode_slug: str
    output_dir: str
    video_path: str | None = None
    visual_path: str | None = None
    html_path: str | None = None
    brief_path: str | None = None
    timeline_path: str | None = None
    qa_path: str | None = None
    manifest_path: str | None = None
    audio: CodeVideoAudioResult | None = None
    render: CodeVideoRenderResult | None = None
    llm_attempts: int = 0
    warnings: tuple[str, ...] = ()
    error: str | None = None


class ManifestSceneEntry(_FrozenModel):
    scene_id: int
    title: str = ""
    duration_sec: float
    video_path: str
    visual_path: str = ""
    html_path: str = ""
    brief_path: str = ""
    sha256_video: str = ""
    generated_at: str
    generator_version: str = GENERATOR_VERSION


class CodeVideoManifest(_FrozenModel):
    schema_version: str = SCHEMA_VERSION
    generator_version: str = GENERATOR_VERSION
    episode_slug: str
    script_path: str = ""
    updated_at: str
    scenes: tuple[ManifestSceneEntry, ...] = ()
