"""Deterministic editorial QA contracts for documentary episodes.

This module intentionally contains no browser, FFmpeg or network logic. It locks
the cheap, high-recurrence failure modes found in episode reviews:

- lossy UTF-8/ASCII mojibake (``?`` / ``??`` / U+FFFD);
- overlapping narration cues on a sound-first timeline;
- episode-specific semantic template leakage (e.g. radar/orbital graphics in an
  RBMK power-plant explainer);
- empty narration and invalid scene durations.

The checks are conservative and deterministic so they can run in CI and before
an expensive render.
"""

from __future__ import annotations

import json
import re
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

_MOJIBAKE_RE = re.compile(r"\ufffd|[A-Za-zÀ-ÿ]\?+[A-Za-zÀ-ÿ]")
_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
_FORBIDDEN_RBMK_VISUAL_TOKENS = ("sonar", "radar", "orbital", "cosmos")
_VISUAL_TEXT_FIELDS = (
    "direcao_visual",
    "texto_tela_ptbr",
    "titulo_cena",
    "visual_style_type",
)
_SOURCE_KEYS = {"fonte_evidencia", "source_note", "sources", "source", "fonte", "url"}


class EditorialIssue(BaseModel):
    """One deterministic editorial gate finding."""

    code: str
    message: str
    severity: Literal["error", "warning"] = "error"
    location: str | None = None


class EditorialQAReport(BaseModel):
    """Serializable result of an editorial QA run."""

    passed: bool
    issues: list[EditorialIssue] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


class NarrationCue(BaseModel):
    """A single narration interval on the final sound-first timeline."""

    cue_id: str
    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(ge=0.0)
    text: str = ""

    @model_validator(mode="after")
    def _end_after_start(self) -> NarrationCue:
        if self.end_sec <= self.start_sec:
            raise ValueError("cue end_sec must be greater than start_sec")
        return self


def find_mojibake(text: str) -> list[str]:
    """Return mojibake matches in a single string."""
    if not isinstance(text, str):
        return []
    return [match.group(0) for match in _MOJIBAKE_RE.finditer(text)]


def _is_url(value: str) -> bool:
    return bool(_URL_RE.match(value.strip()))


def _scan_mojibake(value: Any, location: str = "$") -> list[EditorialIssue]:
    issues: list[EditorialIssue] = []
    if isinstance(value, str):
        # URLs legitimately contain query strings such as ``?v=123``.
        if _is_url(value):
            return issues
        for match in find_mojibake(value):
            issues.append(
                EditorialIssue(
                    code="MOJIBAKE",
                    message=f"Possível perda de encoding UTF-8: '{match}'",
                    location=location,
                )
            )
    elif isinstance(value, dict):
        for key, child in value.items():
            child_location = f"{location}.{key}"
            if key in _SOURCE_KEYS and isinstance(child, str) and _is_url(child):
                continue
            issues.extend(_scan_mojibake(child, child_location))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            issues.extend(_scan_mojibake(child, f"{location}[{index}]"))
    return issues


def build_sequential_cue_schedule(
    durations_sec: list[float],
    *,
    lead_sec: float = 0.25,
    gap_sec: float = 0.22,
    tail_sec: float = 1.0,
) -> tuple[list[NarrationCue], float]:
    """Build a non-overlapping cue schedule from measured speech durations.

    The returned total keeps the final tail but does not add another gap after
    the last cue.
    """
    if lead_sec < 0 or gap_sec < 0 or tail_sec < 0:
        raise ValueError("lead/gap/tail must be non-negative")
    if not durations_sec:
        return [], 0.0

    cues: list[NarrationCue] = []
    cursor = float(lead_sec)
    for index, duration in enumerate(durations_sec, start=1):
        duration = float(duration)
        if duration <= 0:
            raise ValueError(f"duration for cue {index} must be positive")
        start = cursor
        end = start + duration
        cues.append(
            NarrationCue(
                cue_id=f"cue_{index:02d}",
                start_sec=start,
                end_sec=end,
            )
        )
        cursor = end + gap_sec

    total = cues[-1].end_sec + tail_sec
    return cues, total


def find_overlapping_cues(
    cues: list[NarrationCue],
) -> list[tuple[NarrationCue, NarrationCue]]:
    """Return adjacent/non-adjacent cue overlaps after sorting by start time."""
    ordered = sorted(cues, key=lambda cue: (cue.start_sec, cue.end_sec))
    overlaps: list[tuple[NarrationCue, NarrationCue]] = []
    for previous, current in pairwise(ordered):
        if current.start_sec < previous.end_sec - 1e-6:
            overlaps.append((previous, current))
    return overlaps


def cue_timeline_from_dict(
    data: dict[str, Any] | list[dict[str, Any]],
) -> list[NarrationCue]:
    """Load cues from the sound-first timeline JSON or a plain cue list."""
    if isinstance(data, list):
        raw_cues = data
    else:
        raw_cues = data.get("cues") or data.get("lines") or []
    if not isinstance(raw_cues, list):
        raise TypeError("timeline must contain a 'cues' or 'lines' list")

    cues: list[NarrationCue] = []
    for index, raw in enumerate(raw_cues, start=1):
        if not isinstance(raw, dict):
            raise TypeError("each timeline cue must be an object")
        start_raw = raw.get("start_sec", raw.get("startSec", raw.get("start", 0.0)))
        end_raw = raw.get("end_sec", raw.get("endSec", raw.get("end", 0.0)))
        start = float(start_raw if start_raw is not None else 0.0)
        end = float(end_raw if end_raw is not None else 0.0)
        cues.append(
            NarrationCue(
                cue_id=str(raw.get("cue_id") or raw.get("id") or f"cue_{index:02d}"),
                start_sec=start,
                end_sec=end,
                text=str(raw.get("text", "")),
            )
        )
    return cues


def _timeline_issues(cues: list[NarrationCue]) -> list[EditorialIssue]:
    issues: list[EditorialIssue] = []
    for previous, current in find_overlapping_cues(cues):
        issues.append(
            EditorialIssue(
                code="AUDIO_CUE_OVERLAP",
                message=(
                    f"Narração sobreposta: {previous.cue_id} "
                    f"({previous.start_sec:.2f}-{previous.end_sec:.2f}s) "
                    f"colide com {current.cue_id} "
                    f"({current.start_sec:.2f}-{current.end_sec:.2f}s)."
                ),
                location="audio_timeline",
            )
        )
    return issues


def _is_rbmk_episode(data: dict[str, Any]) -> bool:
    episode_id = str(data.get("episode_id", "")).strip().upper()
    title = str(data.get("title", "")).lower()
    topic = str(data.get("topic", "")).lower()
    haystack = f"{title} {topic}"
    return episode_id == "EP001" or "chernobyl" in haystack or "rbmk" in haystack


def _shotlist_issues(data: dict[str, Any]) -> list[EditorialIssue]:
    issues = _scan_mojibake(data)

    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        issues.append(
            EditorialIssue(
                code="INVALID_SHOTLIST",
                message="Shotlist JSON must contain a 'scenes' list.",
                location="scenes",
            )
        )
        return issues

    rbmk_episode = _is_rbmk_episode(data)
    for index, scene in enumerate(scenes, start=1):
        location = f"scenes[{index}]"
        if not isinstance(scene, dict):
            issues.append(
                EditorialIssue(
                    code="INVALID_SCENE",
                    message="Scene must be an object.",
                    location=location,
                )
            )
            continue

        scene_id = scene.get("scene", index)
        narration = (
            scene.get("narracao_ptbr")
            or scene.get("narration")
            or scene.get("text")
            or ""
        )
        if not str(narration).strip():
            issues.append(
                EditorialIssue(
                    code="EMPTY_NARRATION",
                    message=f"Scene {scene_id} has empty narration text.",
                    location=f"{location}.narracao_ptbr",
                )
            )

        duration = scene.get("duracao_sec", scene.get("estimated_duration_sec"))
        try:
            duration_value = float(duration) if duration is not None else 0.0
            if duration_value <= 0:
                raise ValueError
        except (TypeError, ValueError):
            issues.append(
                EditorialIssue(
                    code="INVALID_DURATION",
                    message=f"Scene {scene_id} must declare a positive duration in seconds.",
                    location=f"{location}.duracao_sec",
                )
            )

        if rbmk_episode:
            for field in _VISUAL_TEXT_FIELDS:
                value = scene.get(field)
                if not isinstance(value, str):
                    continue
                for token in _FORBIDDEN_RBMK_VISUAL_TOKENS:
                    if re.search(
                        rf"\b{re.escape(token)}\b", value, flags=re.IGNORECASE
                    ):
                        issues.append(
                            EditorialIssue(
                                code="FORBIDDEN_VISUAL_TOKEN",
                                message=(
                                    f"Scene {scene_id} uses legacy template token "
                                    f"'{token}' in {field}; use an RBMK/plant-specific "
                                    "diagram instead of radar/orbital/sonar metaphors."
                                ),
                                location=f"{location}.{field}",
                            )
                        )

    return issues


def validate_shotlist_editorial(data: dict[str, Any]) -> EditorialQAReport:
    """Validate an in-memory shotlist object."""
    issues = _shotlist_issues(data)
    return EditorialQAReport(passed=not issues, issues=issues)


def validate_editorial_package(
    shotlist_path: str | Path | None = None,
    timeline_path: str | Path | None = None,
) -> EditorialQAReport:
    """Validate shotlist JSON and optional sound-first timeline JSON from disk."""
    issues: list[EditorialIssue] = []

    if shotlist_path is not None:
        path = Path(shotlist_path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(
                EditorialIssue(
                    code="INVALID_JSON",
                    message=f"Could not read shotlist {path}: {exc}",
                    location=str(path),
                )
            )
            data = None
        if isinstance(data, dict):
            issues.extend(_shotlist_issues(data))

    if timeline_path is not None:
        path = Path(timeline_path)
        try:
            timeline_data = json.loads(path.read_text(encoding="utf-8"))
            cues = cue_timeline_from_dict(timeline_data)
            issues.extend(_timeline_issues(cues))
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            issues.append(
                EditorialIssue(
                    code="INVALID_TIMELINE",
                    message=f"Could not validate timeline {path}: {exc}",
                    location=str(path),
                )
            )

    return EditorialQAReport(passed=not issues, issues=issues)
