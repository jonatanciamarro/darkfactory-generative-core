"""Contracts for the LLM-authored Code Video Generator (IMP-0037 / ADR-029)."""

from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from src.video.code_video_contracts import (
    DEFAULT_KOKORO_VOICE,
    KOKORO_MODEL_FILENAME,
    KOKORO_MODEL_SHA256,
    KOKORO_MODEL_URL,
    KOKORO_VOICES_FILENAME,
    KOKORO_VOICES_SHA256,
    KOKORO_VOICES_URL,
    AspectRatio,
    CodeVideoBrief,
    CodeVideoManifest,
    CodeVideoRequest,
    ManifestSceneEntry,
    VideoProfile,
    is_safe_slug,
    profile_dimensions,
    slugify,
)


def test_request_requires_script_scene_or_prompt() -> None:
    with pytest.raises(ValidationError):
        CodeVideoRequest()
    with pytest.raises(ValidationError):
        CodeVideoRequest(script_path="data/scripts/x.json")  # sem scene_id


def test_request_accepts_prompt_and_script_scene() -> None:
    req = CodeVideoRequest(prompt="Cena com mapa e linhas vermelhas")
    assert req.prompt.strip()
    assert req.profile == VideoProfile.DRAFT
    assert req.aspect_ratio == AspectRatio.WIDESCREEN
    assert req.tts_engine == "kokoro"
    assert req.voice == DEFAULT_KOKORO_VOICE

    req2 = CodeVideoRequest(
        script_path="data/scripts/ep001.json", scene_id=3, duration_sec=12
    )
    assert req2.scene_id == 3
    assert req2.duration_sec == 12


def test_request_rejects_bad_slug_and_duration_bounds() -> None:
    with pytest.raises(ValidationError):
        CodeVideoRequest(prompt="x", episode_slug="../escape")
    with pytest.raises(ValidationError):
        CodeVideoRequest(prompt="x", duration_sec=0)
    with pytest.raises(ValidationError):
        CodeVideoRequest(prompt="x", duration_sec=999)
    with pytest.raises(ValidationError):
        CodeVideoRequest(prompt="x", max_repair_attempts=9)


def test_safe_slug_and_slugify() -> None:
    assert is_safe_slug("ep001-chernobyl")
    assert is_safe_slug("EP001") is False  # caixa alta nao e slug canonico
    assert not is_safe_slug("a/b")
    assert not is_safe_slug("..")
    assert slugify("EP001 Chernobyl 1986!") == "ep001-chernobyl-1986"
    assert slugify("") == "scene"


def test_profile_dimensions_draft_and_master() -> None:
    assert profile_dimensions(VideoProfile.DRAFT, AspectRatio.WIDESCREEN) == (1280, 720, 24)
    assert profile_dimensions(VideoProfile.DRAFT, AspectRatio.VERTICAL) == (720, 1280, 24)
    assert profile_dimensions(VideoProfile.DRAFT, AspectRatio.SQUARE) == (720, 720, 24)
    assert profile_dimensions(VideoProfile.MASTER, AspectRatio.WIDESCREEN) == (1920, 1080, 30)
    assert profile_dimensions(VideoProfile.MASTER, AspectRatio.VERTICAL) == (1080, 1920, 30)


def test_brief_is_frozen_and_forbids_extra() -> None:
    brief = CodeVideoBrief(
        scene_id=1,
        episode_slug="ep001",
        requested_duration_sec=15.0,
        duration_sec=15.8,
        width=1280,
        height=720,
        fps=24,
        profile=VideoProfile.DRAFT,
        aspect_ratio=AspectRatio.WIDESCREEN,
        refined_prompt="prompt",
    )
    with pytest.raises(ValidationError):
        brief.headline = "mutado"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        CodeVideoBrief(  # type: ignore[call-arg]
            scene_id=1,
            episode_slug="ep001",
            requested_duration_sec=1,
            duration_sec=1,
            width=1,
            height=1,
            fps=1,
            profile=VideoProfile.DRAFT,
            aspect_ratio=AspectRatio.SQUARE,
            refined_prompt="x",
            unexpected="nope",
        )


def test_manifest_roundtrip_is_deterministic() -> None:
    entry = ManifestSceneEntry(
        scene_id=2,
        duration_sec=12.5,
        video_path="data/output/code_videos/ep001/scene_02/scene.mp4",
        generated_at="2027-01-01T00:00:00",
    )
    manifest = CodeVideoManifest(
        episode_slug="ep001", updated_at="2027-01-01T00:00:00", scenes=(entry,)
    )
    restored = CodeVideoManifest.model_validate_json(manifest.model_dump_json())
    assert restored.episode_slug == "ep001"
    assert restored.scenes[0].scene_id == 2
    assert restored.scenes[0].video_path.endswith("scene.mp4")


def test_kokoro_v1_pins_are_complete() -> None:
    assert KOKORO_MODEL_FILENAME == "kokoro-v1.0.onnx"
    assert KOKORO_VOICES_FILENAME == "voices-v1.0.bin"
    assert KOKORO_MODEL_URL.startswith("https://")
    assert KOKORO_VOICES_URL.startswith("https://")
    assert len(KOKORO_MODEL_SHA256) == 64
    assert len(KOKORO_VOICES_SHA256) == 64
    int(KOKORO_MODEL_SHA256, 16)
    int(KOKORO_VOICES_SHA256, 16)
    # Sanity: hash constants really are hex digests.
    assert hashlib.sha256(b"x").hexdigest() != KOKORO_MODEL_SHA256
