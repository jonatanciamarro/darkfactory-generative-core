"""DarkFactory Public-Domain Research & Grounded Citation Engine.

Consulta fontes públicas verificáveis e de domínio público (Wikipedia REST,
Wikimedia Commons com filtro rígido de licença PD/CC0/PD-USGov, Internet Archive
e NASA Open APIs), gravando cache local de API e dossiês JSON atômicos com
fallback offline para `data/raw/dossiers/`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger("public_domain_research")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_CACHE_DIR = BASE_DIR / "data" / "raw" / "research_cache"
DEFAULT_DOSSIERS_OUT_DIR = BASE_DIR / "data" / "processed" / "research_dossiers"
DEFAULT_LOCAL_DOSSIERS_DIR = BASE_DIR / "data" / "raw" / "dossiers"

ALLOWED_PUBLIC_DOMAIN_TOKENS = (
    "public domain",
    "publicdomain/zero",
    "publicdomain/mark",
    "cc0",
    "cc-zero",
    "pd-usgov",
    "pd-us",
    "pd-old",
    "pd-self",
    "no known copyright",
)
DENIED_LICENSE_TOKENS = (
    "all rights reserved",
    "non-commercial",
    "noncommercial",
    "fair use",
    "copyrighted",
)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower()).strip("_")
    return slug[:80] or "topic"


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    tmp_path.replace(path)


def is_public_domain_license(license_text: str) -> bool:
    """Strictly allow verifiable Public Domain / CC0 / US-Gov media licenses."""
    norm = re.sub(r"\s+", " ", (license_text or "").strip().lower())
    if not norm:
        return False
    if any(token in norm for token in DENIED_LICENSE_TOKENS):
        return False
    if re.search(r"\bcc[-_ ]by.*[-_ ]nc\b", norm):
        return False
    return any(token in norm for token in ALLOWED_PUBLIC_DOMAIN_TOKENS)


@dataclass
class FactCitation:
    statement: str
    source: str
    url: str


@dataclass
class MediaAssetRef:
    title: str
    url: str
    license_name: str
    source: str
    local_path: str | None = None


@dataclass
class DossierFactPack:
    topic: str
    slug: str
    facts: list[FactCitation] = field(default_factory=list)
    media_assets: list[MediaAssetRef] = field(default_factory=list)
    cache_files: list[str] = field(default_factory=list)
    output_file: str | None = None
    used_local_fallback: bool = False
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PublicDomainResearchEngine:
    """Multi-source factual & public-domain media aggregator for DarkFactory scripts."""

    def __init__(
        self,
        cache_dir: Path = DEFAULT_CACHE_DIR,
        output_dir: Path = DEFAULT_DOSSIERS_OUT_DIR,
        local_dossiers_dir: Path = DEFAULT_LOCAL_DOSSIERS_DIR,
        timeout_sec: float = 12.0,
    ):
        self.cache_dir = Path(cache_dir)
        self.output_dir = Path(output_dir)
        self.local_dossiers_dir = Path(local_dossiers_dir)
        self.timeout_sec = timeout_sec

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": "DarkFactory/3.0 (public-domain-research)"}

    def _fetch_and_cache_json(self, url: str, params: dict[str, Any] | None, cache_file: Path) -> dict[str, Any] | None:
        try:
            resp = httpx.get(url, params=params, headers=self._headers(), timeout=self.timeout_sec)
            if resp.status_code != 200:
                return None
            data = resp.json()
            _atomic_write_json(cache_file, data)
            return data if isinstance(data, dict) else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("Research HTTP fetch failed (%s): %s", url, exc)
            return None

    def _query_wikipedia(self, topic: str, slug: str) -> tuple[list[FactCitation], Path | None]:
        encoded = quote(topic.strip().replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
        cache_file = self.cache_dir / f"{slug}_wikipedia.json"
        data = self._fetch_and_cache_json(url, None, cache_file)
        if not data:
            return [], None
        extract = str(data.get("extract") or "").strip()
        page_url = str((data.get("content_urls") or {}).get("desktop", {}).get("page") or url)
        facts = [FactCitation(statement=extract, source="wikipedia", url=page_url)] if extract else []
        return facts, cache_file

    def _query_wikimedia_commons(self, topic: str, slug: str) -> tuple[list[MediaAssetRef], Path | None]:
        url = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": topic,
            "gsrlimit": 10,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
        }
        cache_file = self.cache_dir / f"{slug}_wikimedia.json"
        data = self._fetch_and_cache_json(url, params, cache_file)
        if not data:
            return [], None

        assets: list[MediaAssetRef] = []
        pages = (data.get("query") or {}).get("pages") or {}
        for page in pages.values():
            info_list = page.get("imageinfo") or []
            if not info_list:
                continue
            info = info_list[0]
            ext = info.get("extmetadata") or {}
            lic_name = str((ext.get("LicenseShortName") or {}).get("value") or "")
            media_url = str(info.get("url") or "").strip()
            if media_url and is_public_domain_license(lic_name):
                assets.append(
                    MediaAssetRef(
                        title=str(page.get("title") or "Wikimedia PD Asset"),
                        url=media_url,
                        license_name=lic_name,
                        source="wikimedia_commons",
                    )
                )
        return assets, cache_file

    def _query_internet_archive(self, topic: str, slug: str) -> tuple[list[MediaAssetRef], Path | None]:
        url = "https://archive.org/advancedsearch.php"
        params = {
            "q": f'({topic}) AND (mediatype:movies OR mediatype:image OR mediatype:texts)',
            "fl[]": ["identifier", "title", "licenseurl"],
            "rows": 8,
            "output": "json",
        }
        cache_file = self.cache_dir / f"{slug}_internet_archive.json"
        data = self._fetch_and_cache_json(url, params, cache_file)
        if not data:
            return [], None

        assets: list[MediaAssetRef] = []
        docs = (data.get("response") or {}).get("docs") or []
        for doc in docs:
            identifier = str(doc.get("identifier") or "").strip()
            lic = str(doc.get("licenseurl") or "publicdomain")
            if identifier and (is_public_domain_license(lic) or "publicdomain" in lic.lower()):
                assets.append(
                    MediaAssetRef(
                        title=str(doc.get("title") or identifier),
                        url=f"https://archive.org/details/{identifier}",
                        license_name=lic,
                        source="internet_archive",
                    )
                )
        return assets, cache_file

    def _query_nasa_archive(self, topic: str, slug: str) -> tuple[list[FactCitation], list[MediaAssetRef], Path | None]:
        url = "https://images-api.nasa.gov/search"
        nasa_key = os.getenv("NASA_API_KEY") or "DEMO_KEY"
        params = {"q": topic, "media_type": "image,video", "page_size": 6}
        if nasa_key != "DEMO_KEY":
            params["api_key"] = nasa_key
        cache_file = self.cache_dir / f"{slug}_nasa.json"
        data = self._fetch_and_cache_json(url, params, cache_file)
        if not data:
            return [], [], None

        facts: list[FactCitation] = []
        assets: list[MediaAssetRef] = []
        items = ((data.get("collection") or {}).get("items") or [])
        for item in items:
            meta = (item.get("data") or [{}])[0]
            links = item.get("links") or []
            title = str(meta.get("title") or "NASA Archive Item")
            desc = str(meta.get("description") or "").strip()
            if desc:
                facts.append(FactCitation(statement=desc[:420], source="nasa_open_archive", url="https://images.nasa.gov"))
            for link in links:
                href = str(link.get("href") or "").strip()
                if href:
                    assets.append(
                        MediaAssetRef(
                            title=title,
                            url=href,
                            license_name="PD-USGov-NASA",
                            source="nasa",
                        )
                    )
                    break
        return facts, assets, cache_file

    def _load_local_fallback(self, topic: str, slug: str) -> list[FactCitation]:
        if not self.local_dossiers_dir.exists():
            return []
        facts: list[FactCitation] = []
        candidates = [
            self.local_dossiers_dir / f"{slug}.txt",
            self.local_dossiers_dir / f"{slug}.md",
        ]
        for path in candidates:
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="replace").strip()
                if text:
                    facts.append(FactCitation(statement=text[:1500], source="local_dossier", url=path.as_posix()))
        return facts

    def build_dossier(
        self,
        topic: str,
        sources: Iterable[str] = ("wikipedia", "wikimedia", "internet_archive", "nasa"),
    ) -> DossierFactPack:
        """Collect grounded facts + PD media assets and write an atomic research dossier JSON."""
        slug = _slugify(topic)
        selected = {s.strip().lower() for s in sources}
        facts: list[FactCitation] = []
        media_assets: list[MediaAssetRef] = []
        cache_files: list[str] = []

        if "wikipedia" in selected:
            wiki_facts, cache_path = self._query_wikipedia(topic, slug)
            facts.extend(wiki_facts)
            if cache_path:
                cache_files.append(cache_path.as_posix())

        if "wikimedia" in selected:
            wm_assets, cache_path = self._query_wikimedia_commons(topic, slug)
            media_assets.extend(wm_assets)
            if cache_path:
                cache_files.append(cache_path.as_posix())

        if "internet_archive" in selected:
            ia_assets, cache_path = self._query_internet_archive(topic, slug)
            media_assets.extend(ia_assets)
            if cache_path:
                cache_files.append(cache_path.as_posix())

        if "nasa" in selected:
            nasa_facts, nasa_assets, cache_path = self._query_nasa_archive(topic, slug)
            facts.extend(nasa_facts)
            media_assets.extend(nasa_assets)
            if cache_path:
                cache_files.append(cache_path.as_posix())

        used_fallback = False
        if not facts:
            local_facts = self._load_local_fallback(topic, slug)
            if local_facts:
                facts.extend(local_facts)
                used_fallback = True

        out_path = self.output_dir / f"{slug}.json"
        pack = DossierFactPack(
            topic=topic,
            slug=slug,
            facts=facts,
            media_assets=media_assets,
            cache_files=cache_files,
            output_file=out_path.as_posix(),
            used_local_fallback=used_fallback,
        )
        _atomic_write_json(out_path, pack.to_dict())
        return pack


def manifest_dossier_media(dossier: DossierFactPack, *, manifest_path: Path) -> list[dict[str, object]]:
    """Append metadata-only manifest entries for allowlisted/licensed dossier assets.

    No download is performed (ADR-027 fatia 7 option A).
    """
    from src.video.media_manifest import (
        append_manifest_entry,
        build_manifest_entry_from_research_asset,
    )

    written: list[dict[str, object]] = []
    for idx, asset in enumerate(dossier.media_assets, start=1):
        asset_id = f"{dossier.slug}-{asset.source}-{idx}"
        try:
            entry = build_manifest_entry_from_research_asset(asset, asset_id=asset_id)
        except ValueError:
            continue
        append_manifest_entry(manifest_path, entry)
        written.append(entry.model_dump(mode="json"))
    return written


def _default_fetch_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    import requests

    resp = requests.get(url, headers=headers or {}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, dict) else {}


def collect_optional_stock_metadata(
    topic: str,
    *,
    env: dict[str, str] | None = None,
    fetch_json: Any = None,
) -> list[MediaAssetRef]:
    """Collect optional stock/PD metadata when keys/endpoints are available.

    Fail-safe: missing key or fetch failure => skip source.
    No binary download is performed (metadata only).
    """
    env_map = env if env is not None else os.environ
    fetch = fetch_json or _default_fetch_json
    assets: list[MediaAssetRef] = []

    def _safe_fetch(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        try:
            data = fetch(url, headers)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, RuntimeError, TypeError):
            return {}

    pexels_key = (env_map.get("PEXELS_API_KEY") or "").strip()
    if pexels_key:
        data = _safe_fetch(
            f"https://api.pexels.com/videos/search?query={quote(topic)}&per_page=5",
            headers={"Authorization": pexels_key},
        )
        for item in data.get("videos", []) or []:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if url:
                assets.append(MediaAssetRef(title=str((item.get("user") or {}).get("name") or topic), url=url, license_name="Pexels License", source="pexels"))

    pixabay_key = (env_map.get("PIXABAY_API_KEY") or "").strip()
    if pixabay_key:
        data = _safe_fetch(f"https://pixabay.com/api/videos/?key={quote(pixabay_key)}&q={quote(topic)}&per_page=5")
        for item in data.get("hits", []) or []:
            if not isinstance(item, dict):
                continue
            url = str(item.get("pageURL") or "").strip()
            if url:
                assets.append(MediaAssetRef(title=str(item.get("user") or topic), url=url, license_name="Pixabay License", source="pixabay"))

    # LOC/NARA: public endpoints (metadata-only). Enabled when explicitly requested or when fetcher is injected (tests).
    enable_loc_nara = (env_map.get("ENABLE_LOC_NARA_METADATA") == "1") or (fetch_json is not None)
    loc_data = _safe_fetch(f"https://www.loc.gov/search/?q={quote(topic)}&fo=json&at=results") if enable_loc_nara else {}
    for item in (loc_data.get("results", []) or [])[:5]:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or item.get("id") or "").strip()
        rights = item.get("rights") or []
        rights_text = " ".join([str(r) for r in rights]) if isinstance(rights, list) else str(rights)
        if url:
            lic = "Public Domain" if (not rights_text or "public" in rights_text.lower()) else rights_text
            assets.append(MediaAssetRef(title=str(item.get("title") or topic), url=url, license_name=lic, source="loc"))

    nara_data = _safe_fetch(f"https://catalog.archives.gov/api/v2/api_opa.php?action=search&q={quote(topic)}") if enable_loc_nara else {}
    results = (((nara_data.get("opaResponse") or {}).get("results") or {}).get("result") or [])
    if isinstance(results, dict):
        results = [results]
    for item in list(results)[:5]:
        if not isinstance(item, dict):
            continue
        naid = str(item.get("naId") or "").strip()
        title = ""
        desc = item.get("description") or {}
        if isinstance(desc, dict):
            item_desc = desc.get("item") or {}
            if isinstance(item_desc, dict):
                title = str(item_desc.get("title") or "")
        if naid:
            assets.append(MediaAssetRef(title=title or topic, url=f"https://catalog.archives.gov/id/{naid}", license_name="Public Domain", source="nara"))

    _ = env_map.get("MIXKIT_API_KEY", "")  # reserved (no stable official API); fail-safe no-op
    return assets
