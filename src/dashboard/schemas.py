"""Pydantic Schemas for the DarkFactory Cinema Dashboard."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _FrozenDTO(BaseModel):
    """Immutable, closed-contract base for dashboard response DTOs (IMP-0013)."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class TopicTriggerRequest(BaseModel):
    """Payload to trigger an autonomous production cycle on a given historical topic."""

    topic: str = Field(..., min_length=3, description="Historical topic or mystery")
    dry_run: bool = Field(
        default=False, description="Simulate without real GPU/API costs"
    )
    narrative_style: str = Field(
        default="nolan_crosscut", description="Narrative pacing archetype"
    )


class ApprovalActionRequest(BaseModel):
    """Payload to approve or quarantine a documentary in the 1-Click queue."""

    video_id: str = Field(..., description="Episode/Video identifier")
    action: str = Field(
        ..., description="'publish_unlisted' | 'publish_public' | 'reject_quarantine'"
    )
    quarantine_notes: str | None = Field(
        default=None, description="Reason if quarantined"
    )
    selected_thumbnail: str | None = Field(
        default="variant_a", description="Selected A/B/C thumbnail variant"
    )


class PhaseRunRequest(BaseModel):
    """Payload to trigger a single modular pipeline phase."""

    phase: int = Field(
        ...,
        ge=1,
        le=5,
        description="Phase number (1: Research, 2: Script, 3: Video, 4: Audio, 5: SEO/Pub)",
    )
    topic: str | None = Field(default=None, description="Topic override")
    options: dict[str, Any] | None = Field(
        default_factory=dict, description="Additional phase flags"
    )


class DaemonControlRequest(BaseModel):
    """Payload to control the 24/7 autonomous supervisor daemon."""

    action: str = Field(..., description="'start' | 'stop' | 'restart' | 'run_once'")


class ApprovalQueueItem(BaseModel):
    """Typed approval queue item (IMP-0026 slice 6)."""

    model_config = ConfigDict(extra="allow")

    video_id: str
    filename: str
    url: str
    size_mb: float = 0.0
    duration_est: str = ""
    aspect_ratio: str = ""
    seo_package: dict[str, Any] = Field(default_factory=dict)
    dispute_kit: str = ""
    subtitles: list[dict[str, Any]] = Field(default_factory=list)
    thumbnails: list[dict[str, Any]] = Field(default_factory=list)
    green_dollar: dict[str, Any] = Field(default_factory=dict)
    status: str = "waiting_approval"

    def __getitem__(self, key: str) -> Any:
        if key in self.__class__.model_fields:
            return getattr(self, key)
        extra = self.__pydantic_extra__ or {}
        if key in extra:
            return extra[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


class ScreenplayItem(BaseModel):
    """Typed screenplay/dossier summary for dashboard listing (IMP-0026 slice 5)."""

    model_config = ConfigDict(extra="allow")

    filename: str
    is_nolan: bool = False
    title: str = ""
    logline: str = ""
    timelines: dict[str, Any] = Field(default_factory=dict)
    scene_count: int = 0
    scenes: list[dict[str, Any]] = Field(default_factory=list)
    alternative_titles: list[str] = Field(default_factory=list)
    modified_at: str = ""

    def __getitem__(self, key: str) -> Any:
        if key in self.__class__.model_fields:
            return getattr(self, key)
        extra = self.__pydantic_extra__ or {}
        if key in extra:
            return extra[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


class ScreenplaySaveRequest(BaseModel):
    """Payload to manually edit or update a screenplay script."""

    topic: str
    screenplay_data: dict[str, Any]


class AuthLoginRequest(BaseModel):
    """Payload to trigger interactive headful login for AI platforms."""

    target: str = Field(
        default="all", description="'all' | 'flow' | 'runninghub' | 'flowmusic'"
    )


class TopicGenerateRequest(BaseModel):
    """Payload to request automatically generated compliant topics."""

    category: str | None = Field(
        default=None, description="Optional category filter"
    )
    count: int = Field(
        default=4, ge=1, le=12, description="Number of suggestions to return"
    )
    seed_concept: str | None = Field(
        default=None, description="Optional custom keyword to generate from"
    )


class PipelineResetRequest(BaseModel):
    """Payload for resetting pipeline data."""

    include_scripts: bool = Field(
        default=True, description="Whether to also purge JSON scripts in scripts/"
    )


# ---------------------------------------------------------------------------
# Response contracts (IMP-0013): frozen, closed and JSON-compatible with the SPA
# ---------------------------------------------------------------------------


class AuthEngineStatus(_FrozenDTO):
    """Authentication/readiness snapshot of one AI platform."""

    name: str
    authenticated: bool
    session_file: str
    url: str
    status_label: str


class AuthStatusResponse(_FrozenDTO):
    """Persistent pre-flight authentication report for the three AI platforms."""

    google_flow: AuthEngineStatus
    runninghub: AuthEngineStatus
    flowmusic: AuthEngineStatus
    all_authenticated: bool
    preflight_gate_status: Literal["READY", "PENDING_LOGIN"]


class OperationStatus(str, Enum):
    """Closed set of terminal states for dashboard operations."""

    STARTED = "started"
    ALREADY_RUNNING = "already_running"
    NOT_RUNNING = "not_running"
    STOPPED = "stopped"
    FAILED = "failed"
    ERROR = "error"
    SAVED = "saved"
    QUARANTINED = "quarantined"
    SUCCESS = "success"


class OperationResult(_FrozenDTO):
    """Contract returned by dashboard operation endpoints."""

    status: OperationStatus
    message: str = ""
    task_name: str | None = None
    topic: str | None = None
    phase: int | None = None
    target: str | None = None
    file: str | None = None
    action: str | None = None
    video_id: str | None = None


class NarrationTaskResult(_FrozenDTO):
    """Contract returned when a background narration task is enqueued."""

    success: bool
    message: str
    task_id: str


class FlowQuotaStatus(_FrozenDTO):
    """Google Flow generation quota snapshot."""

    omni_used: int
    omni_limit: int
    veo_used: int
    veo_limit: int
    status: str


class GoldenStandardStatus(_FrozenDTO):
    """Telemetry of one canonical production standard."""

    name: str
    desc: str
    status: str
    active: bool
    badge_color: str


class GoldenStandardsReport(_FrozenDTO):
    """The six canonical production standards."""

    standard_1_auth: GoldenStandardStatus
    standard_2_dual_shot: GoldenStandardStatus
    standard_3_cosyvoice: GoldenStandardStatus
    standard_4_flowmusic: GoldenStandardStatus
    standard_5_cc0_foley: GoldenStandardStatus
    standard_6_rh_gpu_saver: GoldenStandardStatus


class KpiSnapshot(_FrozenDTO):
    """Typed cockpit KPIs returned by ``readers.get_kpis``."""

    total_productions: int
    completed_episodes: int
    pending_approvals: int
    quarantined_count: int
    scripts_count: int
    green_dollar_rate: float
    daemon_status: str
    daemon_last_heartbeat: str | None = None
    current_topic: str | None = None
    google_flow_quota: FlowQuotaStatus
    auth_status: AuthStatusResponse
    golden_standards: GoldenStandardsReport


class CockpitStatusResponse(_FrozenDTO):
    """Boundary contract of the ``/api/status`` cockpit endpoint."""

    kpis: KpiSnapshot
    active_tasks: dict[str, dict[str, Any]]


# ---------------------------------------------------------------------------
# Operational contracts: queues, media library and asset mutations (IMP-0013)
# ---------------------------------------------------------------------------


class StemType(str, Enum):
    """Closed taxonomy of audio stem roles."""

    VOICE = "voice"
    OST = "ost"
    FOLEY = "foley"
    MASTER = "master"


class AudioStemItem(_FrozenDTO):
    """One audio stem exposed to the Web Audio mixer."""

    name: str
    url: str
    size_kb: float
    stem_type: StemType


class AudioLibraryReport(_FrozenDTO):
    """Grouped audio stems returned by ``readers.get_audio_library``."""

    voice: list[AudioStemItem] = Field(default_factory=list)
    ost: list[AudioStemItem] = Field(default_factory=list)
    foley: list[AudioStemItem] = Field(default_factory=list)
    master: list[AudioStemItem] = Field(default_factory=list)


class VisualQueue(_FrozenDTO):
    """One queued visual engine with its pending prompts."""

    total: int
    engine: str
    items: list[Any] = Field(default_factory=list)


class FoleyQueue(_FrozenDTO):
    """RunningHub Foley queues (MMAudio + Whoosh)."""

    total: int
    engine: str
    mmaudio: list[Any] = Field(default_factory=list)
    whoosh: list[Any] = Field(default_factory=list)


class VisualQueuesReport(_FrozenDTO):
    """Contract returned by ``readers.get_visual_queues``."""

    veo3_4k: VisualQueue
    omni_flash: VisualQueue
    runninghub_foley: FoleyQueue


class QuarantineReportItem(_FrozenDTO):
    """One quarantine directory with its persisted report."""

    dir_name: str
    data: dict[str, Any]
    quarantined_at: str


class AudioItem(_FrozenDTO):
    """One generated narration/soundtrack file."""

    filename: str
    path: str
    size_bytes: int
    created_at: str
    audio_url: str


class AssetOperationStatus(str, Enum):
    """Closed set of terminal states for asset mutations."""

    SUCCESS = "success"
    ERROR = "error"
    NOT_FOUND = "not_found"


class DeleteEpisodeResult(_FrozenDTO):
    """Contract returned by ``readers.delete_episode_data``."""

    status: AssetOperationStatus
    video_id: str | None = None
    deleted_files: list[str] = Field(default_factory=list)
    count: int = 0
    message: str | None = None


class DeleteAssetResult(_FrozenDTO):
    """Contract returned by ``readers.delete_single_asset``."""

    status: AssetOperationStatus
    message: str | None = None
    category: str | None = None
    filename: str | None = None
    is_dir: bool | None = None
    deleted: str | None = None


class DaemonState(BaseModel):
    """Mutable supervisor daemon state persisted to disk.

    Intentionally mutable (consumers update queues in place before saving) and
    open to unknown keys so persisted state round-trips without data loss.
    """

    model_config = ConfigDict(extra="allow")

    status: str = "idle"
    last_heartbeat: str | None = None
    current_topic: str | None = None
    current_topic_index: int = 0
    completed_episodes: list[Any] = Field(default_factory=list)
    pending_approval_queue: list[Any] = Field(default_factory=list)
    total_productions: int = 0


class ResetPipelineResult(_FrozenDTO):
    """Contract returned by ``readers.reset_pipeline_data``."""

    status: AssetOperationStatus
    include_scripts: bool
    deleted_count: int
    deleted_items: list[str] = Field(default_factory=list)
    daemon_state_reset: bool


class TopicCategory(_FrozenDTO):
    """One topic category with its label and item count."""

    id: str
    label: str
    count: int


class TopicSuggestion(_FrozenDTO):
    """Structured topic blueprint exposed by the topic generator."""

    topic_id: str
    title: str
    query: str
    category: str
    category_label: str
    duration_min: int
    duration_label: str
    green_dollar_score: int
    edsa_compliant: bool
    viral_hook: str
    logline: str
    nolan_threads: dict[str, str]
    key_entities: list[str]
    retention_factor: str


class TopicBatchResponse(_FrozenDTO):
    """Contract returned by ``/api/topics/suggestions``."""

    categories: list[TopicCategory]
    topics: list[TopicSuggestion]


class TopicGenerationResponse(_FrozenDTO):
    """Contract returned by ``/api/topics/generate``."""

    topics: list[TopicSuggestion]
    source: Literal["procedural", "canonical_batch"]


class TopicComplianceReport(_FrozenDTO):
    """Contract returned by ``/api/topics/validate``."""

    original_topic: str
    sanitized_topic: str
    is_green_dollar: bool
    green_dollar_score: int
    flagged_terms: list[str]
    edsa_justification: str
    recommended_duration: str
    pacing_structure: str


class SfxCatalogResponse(_FrozenDTO):
    """Contract returned by ``/api/sfx/catalog``."""

    total_count: int
    categories: dict[str, int]
    items: list[dict[str, Any]]


class SfxSearchResponse(_FrozenDTO):
    """Contract returned by ``/api/sfx/search``."""

    query: str | None = None
    category: str | None = None
    count: int
    results: list[dict[str, Any]]
