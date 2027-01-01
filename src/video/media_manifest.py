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


ALLOWED_MEDIA_DOMAINS = {
    "commons.wikimedia.org",
    "upload.wikimedia.org",
    "archive.org",
    "images.nasa.gov",
    "images-assets.nasa.gov",
    "www.loc.gov",
    "loc.gov",
    "catalog.archives.gov",
    "www.archives.gov",
    "archives.gov",
    "www.pexels.com",
    "images.pexels.com",
    "videos.pexels.com",
    "pixabay.com",
    "cdn.pixabay.com",
    "mixkit.co",
    "assets.mixkit.co",
}


def is_allowlisted_media_url(url: str) -> bool:
    from urllib.parse import urlparse

    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower().strip()
    return host in ALLOWED_MEDIA_DOMAINS


def _normalize_research_license(license_name: str, source: str) -> LicenseType | None:
    raw = (license_name or "").strip().lower()
    src = (source or "").strip().lower()
    if "public domain" in raw or raw in {"pd", "cc0", "cc-zero", "publicdomain"}:
        return LicenseType.PUBLIC_DOMAIN
    if "cc0" in raw:
        return LicenseType.CC0
    if "cc by" in raw or "cc-by" in raw:
        return LicenseType.CC_BY
    if "nasa" in raw or src == "nasa_images":
        return LicenseType.PUBLIC_DOMAIN
    if src in {"pexels", "pixabay", "mixkit"} and raw in {"", "royalty_free", "pexels license", "pixabay license", "mixkit license"}:
        return LicenseType.ROYALTY_FREE
    return None


def build_manifest_entry_from_research_asset(asset: object, *, asset_id: str) -> MediaAssetManifest:
    """Build a metadata-only manifest entry from a research asset.

    No download is performed (ADR-027 fatia 7 option A).
    """
    url = str(getattr(asset, "url", "") or "")
    title = str(getattr(asset, "title", "") or "")
    source = str(getattr(asset, "source", "") or "unknown")
    asset_type = str(getattr(asset, "asset_type", "image") or "image")
    license_name = str(getattr(asset, "license_name", "") or "")

    if not is_allowlisted_media_url(url):
        raise ValueError(f"Asset URL is not allowlisted: {url}")
    license_type = _normalize_research_license(license_name, source)
    if license_type is None:
        raise ValueError(f"Asset license is not explicit/allowed: {license_name!r} ({source})")

    kind = "video" if asset_type.lower() == "video" else "image"
    if asset_type.lower() in {"audio", "music"}:
        kind = "music"
    if asset_type.lower() == "sfx":
        kind = "sfx"

    safe_name = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in (asset_id or "asset"))[:80]
    return MediaAssetManifest(
        asset_id=asset_id,
        kind=kind,  # type: ignore[arg-type]
        local_path=Path(f"data/pending_download/{safe_name}"),
        sha256="0" * 64,
        license=MediaLicenseRef(
            source_name=source,
            source_url=url,
            license_type=license_type,
            attribution=title,
        ),
        tags=["metadata_only", "not_downloaded"],
    )
