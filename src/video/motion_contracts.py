"""DarkFactory — Motion Brief Contracts (ADR-027, Fatia 1).

Contratos canônicos e agnósticos de engine para a camada que compila o
roteiro/shotlist em decisões visuais de motion graphics.

O ``Motion Brief Compiler`` produz :class:`EpisodeMotionPlan`; os adapters em
``src/video/motion_adapters.py`` convertem cada :class:`SceneMotionBrief` nos
DTOs específicos dos engines (Cinetic, Netflix Investigative, Argon,
HyperFrames).  Nenhum texto de tela é considerado fato verificado: todo dado
numérico ou geográfico carrega ``source_span``/``source_ref`` para auditoria.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"


class BriefArchetype(str, Enum):
    """Arquétipos visuais unificados (independem do engine de render)."""

    EVIDENCE_BOARD = "evidence_board"
    CLASSIFIED_DOSSIER = "classified_dossier"
    OSINT_DESKTOP = "osint_desktop"
    RADAR_TELEMETRY = "radar_telemetry"
    ZSPACE_PARALLAX = "zspace_parallax"
    TACTICAL_MAP = "tactical_map"
    ISOMETRIC_BLUEPRINT = "isometric_blueprint"
    KEN_BURNS_ARCHIVE = "ken_burns_archive"
    KINETIC_TYPE = "kinetic_type"


class CameraRig(str, Enum):
    """Movimentos de câmera equivalentes nos motores baseados em código."""

    CONTINUOUS_BOARD = "continuous_board"
    SLOW_PUSH_IN = "slow_push_in"
    LATERAL_PAN = "lateral_pan"
    STATIC_HUD = "static_hud"
    KEN_BURNS = "ken_burns"
    PARALLAX_Z = "parallax_z"


class BriefMetric(BaseModel):
    """Métrica/valor extraído literalmente da narração (nunca inventado)."""

    label: str
    value: str
    unit: str = ""
    source_span: str = ""


class MapPlace(BaseModel):
    """Lugar geográfico detectado. Coordenadas só vêm do gazetteer offline."""

    name: str
    lat: float | None = None
    lon: float | None = None
    kind: str = "city"


class MapSpec(BaseModel):
    """Especificação semântica de mapa (o adapter decide pinos/rotas)."""

    theater: str = ""
    places: list[MapPlace] = Field(default_factory=list)
    route_label: str = ""


class BriefEvidence(BaseModel):
    """Item de evidência em um quadro/investigação visual."""

    item_id: str
    title: str
    item_type: str = "note"  # photo | map | note | document | metric
    note_text: str = ""
    source_ref: str = ""
    image_hint: str = ""


class BriefConnection(BaseModel):
    """Conexão (fio vermelho) entre dois itens de evidência."""

    from_item_id: str
    to_item_id: str


class BriefCopy(BaseModel):
    """Texto de tela derivado da narração (curto, auditável, PT-BR)."""

    kicker: str
    headline: str
    accent: str
    telemetry_code: str
    stamp: str
    source_line: str = ""


class BriefCamera(BaseModel):
    """Direção de câmera traduzível para parâmetros determinísticos."""

    rig: CameraRig
    movement: str
    easing: str = "power2.inOut"
    intensity: float = 0.5


class SceneMotionBrief(BaseModel):
    """Brief completo de motion para uma cena do episódio."""

    scene_id: int
    episode_code: str = "DF-ARCHIVE"
    role: str = ""
    asset_source: str = ""
    duration_sec: float = Field(default=6.0, gt=0.0, le=120.0)
    narration: str = ""
    archetype: BriefArchetype
    archetype_reason: str = ""
    on_screen: BriefCopy
    camera: BriefCamera
    timecode: str = ""
    evidence: list[BriefEvidence] = Field(default_factory=list)
    connections: list[BriefConnection] = Field(default_factory=list)
    metrics: list[BriefMetric] = Field(default_factory=list)
    map_spec: MapSpec | None = None
    visual_style_hint: str = ""
    image_hint: str = ""
    signals: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class EpisodeMotionPlan(BaseModel):
    """Plano de motion de um episódio inteiro (saída canônica do compiler)."""

    schema_version: str = SCHEMA_VERSION
    compiler_version: str
    episode_id: str = ""
    title: str
    topic: str = ""
    language: str = "pt-BR"
    profile: str = "zero_quota"
    total_duration_sec: float = 0.0
    scene_count: int = 0
    briefs: list[SceneMotionBrief] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    def brief_for(self, scene_id: int) -> SceneMotionBrief | None:
        """Retorna o brief de uma cena pelo id normalizado, ou ``None``."""
        for brief in self.briefs:
            if brief.scene_id == scene_id:
                return brief
        return None


class MotionChromeLabels(BaseModel):
    """Rótulos de HUD/chrome dos engines de motion.

    Defaults episódio-neutros para que nenhum engine carregue afirmações
    factuais de um episódio específico (Petrov/Serpukhov/1983/mísseis).
    O adapter do brief preenche os valores derivados do roteiro.
    """

    # Argon — radar telemetry
    system_label: str = "SYSTEM: INVESTIGATIVE ARCHIVE"
    satellite_label: str = "OSINT RECONSTRUCTION"
    anomaly_label: str = "ANOMALY: RETICLE LOCK"
    kpi_1_label: str = "RADAR LOCK"
    kpi_1_value: str = "—"
    kpi_2_label: str = "TIMECODE"
    kpi_2_value: str = "--:--:--"
    kpi_3_label: str = "EVIDENCE"
    kpi_3_value: str = "ARCHIVED"
    # Argon — z-space bunker
    console_label: str = "ARCHIVAL CONSOLE"
    archival_caption: str = "ARCHIVAL EVIDENCE // INVESTIGATIVE RECONSTRUCTION"
    confidence_label: str = "SOURCE"
    confidence_value: str = "PUBLIC ARCHIVE"
    coordinates_label: str = "COORDINATES"
    coordinates_value: str = "—"
    status_label: str = "STATUS"
    status_value: str = "DECLASSIFIED"
    target_lock_label: str = "TARGET LOCK // EVIDENCE"
    # Argon — classified dossier
    archive_header: str = "ARCHIVE // DECLASSIFIED INVESTIGATION"
    evidence_item_code: str = "EVIDENCE ITEM // DF-000"
    classification_stamp: str = "TOP SECRET // DECLASSIFIED"
    # Argon — OSINT stage
    osint_window_title: str = "ORBITAL TRACK // RECONSTRUCTION"
    osint_kpi_orbit_label: str = "FEED"
    osint_kpi_orbit_value: str = "ARCHIVE"
    osint_kpi_sat_label: str = "SCENE"
    osint_kpi_sat_value: str = "—"
    osint_map_marker: str = "TARGET // EVIDENCE SITE"
    osint_source: str = "SOURCE: PUBLIC ARCHIVE // RECONSTRUCTED OSINT DATASET"
    # Netflix OSINT renderer
    nf_default_map_title: str = "VECTOR MAP // INVESTIGATION SECTOR"
    nf_default_map_route: str = "ARCHIVE -> EVIDENCE SITE"
    nf_default_evidence_title: str = "SURVEILLANCE // ARCHIVAL EVIDENCE"
    nf_target_label: str = "TARGET: EVIDENCE SITE [ACTIVE]"
    nf_telemetry_label: str = "CRT TELEMETRY // INVESTIGATION FEED"
    nf_dispatch_label: str = "ARCHIVE DISPATCH // DECLASSIFIED"
    nf_terminal_line_1: str = "ARCHIVAL FEED - RECONSTRUCTION"
    nf_terminal_line_2: str = "EVIDENCE UNDER REVIEW"
