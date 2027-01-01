"""Local audio license catalog for Zero-Quota mode (ADR-027 fatia 9).

Scans local SFX/music files and only admits assets covered by an explicit
JSON license sidecar (``license_overrides.json``). Files without a matching
rule are reported as rejected (fail-closed) and never enter the manifest.
No network download is performed.
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.video.media_manifest import (
    LicenseType,
    MediaAssetManifest,
    MediaLicenseRef,
    append_manifest_entry,
    compute_file_sha256,
)

AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}


class _FrozenDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AudioLicenseRule(_FrozenDTO):
    path_glob: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    license_type: LicenseType
    attribution: str = ""
    kind: Literal["music", "sfx"] | None = None


class AudioRejectedItem(_FrozenDTO):
    relative_path: str
    reason: str


class AudioLicenseCatalogReport(_FrozenDTO):
    accepted: list[MediaAssetManifest] = Field(default_factory=list)
    rejected: list[AudioRejectedItem] = Field(default_factory=list)


def load_license_overrides(path: Path) -> list[AudioLicenseRule]:
    """Load and validate the JSON license sidecar.

    Raises ValueError for malformed JSON, a missing ``rules`` list, invalid
    license types, or insecure/unsupported source URLs.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"Cannot read license overrides {path}: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"License overrides {path} is not valid JSON: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("rules"), list):
        raise TypeError(
            f"License overrides {path} must be an object with a 'rules' list"
        )

    rules: list[AudioLicenseRule] = []
    for index, item in enumerate(payload["rules"]):
        if not isinstance(item, dict):
            raise TypeError(f"License override rule #{index} must be an object")
        normalized = dict(item)
        if isinstance(normalized.get("path_glob"), str):
            normalized["path_glob"] = normalized["path_glob"].replace("\\", "/")
        try:
            rule = AudioLicenseRule.model_validate(normalized)
        except ValidationError as exc:
            raise ValueError(
                f"Invalid license override rule #{index} in {path}: {exc}"
            ) from exc
        if not (
            rule.source_url.startswith("https://")
            or rule.source_url.startswith("local://")
        ):
            raise ValueError(
                f"License override rule #{index} in {path} has unsupported source_url "
                f"{rule.source_url!r} (expected https:// or local://)"
            )
        rules.append(rule)
    return rules


def _glob_matches(relative_posix: str, pattern: str) -> bool:
    pat = pattern.replace("\\", "/").strip()
    if fnmatch.fnmatchcase(relative_posix, pat):
        return True
    if pat.endswith("/**"):
        prefix = pat[: -len("/**")]
        return relative_posix == prefix or relative_posix.startswith(prefix + "/")
    if "*" not in pat and "?" not in pat and "[" not in pat:
        return relative_posix == pat or relative_posix.startswith(pat.rstrip("/") + "/")
    return False


def _match_rule(
    relative_posix: str, rules: list[AudioLicenseRule]
) -> AudioLicenseRule | None:
    for rule in rules:
        if _glob_matches(relative_posix, rule.path_glob):
            return rule
    return None


def _kind_for(relative_path: Path, rule: AudioLicenseRule) -> Literal["music", "sfx"]:
    if rule.kind is not None:
        return rule.kind
    parts = {part.lower() for part in relative_path.parts}
    return "music" if "music" in parts else "sfx"


def _asset_id(kind: str, relative_posix: str, seen: dict[str, int]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", relative_posix.lower()).strip("_")
    base = f"{kind}_{slug}"[:120] or f"{kind}_audio"
    count = seen.get(base, 0) + 1
    seen[base] = count
    return base if count == 1 else f"{base}_{count}"


def _relative_posix(path: Path, root: Path, project_root: Path) -> str:
    try:
        return path.resolve().relative_to(project_root.resolve()).as_posix()
    except ValueError:
        rel_to_root = path.resolve().relative_to(root.resolve())
        return (root.name / rel_to_root).as_posix()


def scan_audio_license_catalog(
    roots: list[Path] | Path,
    overrides_path: Path,
    *,
    project_root: Path | None = None,
) -> AudioLicenseCatalogReport:
    """Scan local audio roots and admit only explicitly licensed files."""
    rules = load_license_overrides(overrides_path)
    base = (project_root or Path.cwd()).resolve()
    root_list = [roots] if isinstance(roots, Path) else list(roots)

    files: list[tuple[Path, Path]] = []
    seen_files: set[Path] = set()
    for root in root_list:
        if not root.is_dir():
            continue
        for candidate in sorted(root.rglob("*")):
            if (
                not candidate.is_file()
                or candidate.suffix.lower() not in AUDIO_EXTENSIONS
            ):
                continue
            resolved = candidate.resolve()
            if resolved in seen_files:
                continue
            seen_files.add(resolved)
            files.append((candidate, root))
    files.sort(key=lambda item: _relative_posix(item[0], item[1], base))

    accepted: list[MediaAssetManifest] = []
    rejected: list[AudioRejectedItem] = []
    seen_ids: dict[str, int] = {}
    for path, root in files:
        relative_posix = _relative_posix(path, root, base)
        rule = _match_rule(relative_posix, rules)
        if rule is None:
            rejected.append(
                AudioRejectedItem(
                    relative_path=relative_posix, reason="missing_license_override"
                )
            )
            continue
        relative_path = Path(relative_posix)
        kind = _kind_for(relative_path, rule)
        accepted.append(
            MediaAssetManifest(
                asset_id=_asset_id(kind, relative_posix, seen_ids),
                kind=kind,
                local_path=relative_path,
                sha256=compute_file_sha256(path),
                license=MediaLicenseRef(
                    source_name=rule.source_name,
                    source_url=rule.source_url,
                    license_type=rule.license_type,
                    attribution=rule.attribution,
                ),
                tags=["local_audio"],
            )
        )
    return AudioLicenseCatalogReport(accepted=accepted, rejected=rejected)


def append_audio_license_catalog(
    report: AudioLicenseCatalogReport, manifest_path: Path
) -> int:
    """Append every accepted entry to the media manifest. Returns the count."""
    for entry in report.accepted:
        append_manifest_entry(manifest_path, entry)
    return len(report.accepted)


def _candidate_relative_posix(candidate: Path, project_root: Path) -> str:
    resolved = candidate.resolve()
    root = project_root.resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return candidate.as_posix().replace("\\", "/")


def select_licensed_audio_candidate(
    candidates: list[Path] | tuple[Path, ...],
    overrides_path: Path,
    *,
    kind: Literal["music", "sfx"] | None = None,
    required: bool = False,
    project_root: Path | None = None,
) -> Path | None:
    """Return the first existing candidate covered by an explicit license rule.

    When ``required`` is True, raises ValueError if no licensed candidate exists
    or if the sidecar cannot be loaded.
    """
    base = (project_root or Path.cwd()).resolve()
    try:
        rules = load_license_overrides(overrides_path)
    except ValueError:
        if required:
            raise
        return None

    for candidate in candidates:
        if not candidate.exists():
            continue
        relative_posix = _candidate_relative_posix(candidate, base)
        rule = _match_rule(relative_posix, rules)
        if rule is None:
            continue
        if kind is not None and _kind_for(Path(relative_posix), rule) != kind:
            continue
        return candidate.resolve()

    if required:
        raise ValueError(
            f"No licensed audio candidate found for overrides {overrides_path} "
            f"(kind={kind or 'any'}, candidates={len(candidates)})"
        )
    return None
