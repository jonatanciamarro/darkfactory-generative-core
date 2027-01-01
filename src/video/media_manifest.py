"""Media license manifest contracts for Zero-Quota mode (ADR-027).

These DTOs make media provenance/license explicit so zero-quota production
can be audited and YouTube-safe.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _FrozenDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ProductionProfileName(str, Enum):
    ZERO_QUOTA = "zero_quota"
    HYBRID_PREMIUM = "hybrid_premium"


class AssetSource(str, Enum):
    AI_VIDEO = "ai_video"
    MOTION = "motion"
    BROLL_ARCHIVE = "broll_archive"
    STOCK_FREE = "stock_free"
    KAGGLE_HERO = "kaggle_hero"


class LicenseType(str, Enum):
    PUBLIC_DOMAIN = "public_domain"
    CC0 = "cc0"
    CC_BY = "cc_by"
    ROYALTY_FREE = "royalty_free"
    YT_AUDIO_LIBRARY = "yt_audio_library"
    LOCAL_OWNED = "local_owned"


class MediaLicenseRef(_FrozenDTO):
    source_name: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    license_type: LicenseType
    attribution: str = ""
    proof_path: Path | None = None


class MediaAssetManifest(_FrozenDTO):
    asset_id: str = Field(min_length=1)
    kind: Literal["video", "image", "music", "sfx"]
    local_path: Path
    sha256: str = Field(min_length=32, max_length=128)
    license: MediaLicenseRef
    duration_s: float | None = None
    width: int | None = None
    height: int | None = None
    tags: list[str] = Field(default_factory=list)


class ZeroQuotaProfile(_FrozenDTO):
    profile: ProductionProfileName = ProductionProfileName.ZERO_QUOTA
    allow_ai_video: bool = False
    allow_flow_music: bool = False
    allow_suno: bool = False
    allow_runninghub: bool = False
    allow_kaggle_hero: bool = True
    require_license_manifest: bool = True


def compute_file_sha256(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def append_manifest_entry(manifest_path: Path, entry: MediaAssetManifest) -> None:
    import json

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, object]] = []
    if manifest_path.exists():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                entries = loaded
        except (OSError, ValueError, json.JSONDecodeError):
            entries = []
    payload = entry.model_dump(mode="json")
    # normalize Path to string for JSON stability
    if isinstance(payload.get("local_path"), str) is False:
        payload["local_path"] = str(entry.local_path)
    entries.append(payload)
    manifest_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
