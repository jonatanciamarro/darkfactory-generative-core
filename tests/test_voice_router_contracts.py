"""Shift-Left TDD contracts for the voice router domain DTOs (IMP-0013 / ADR-022).

RED phase: these tests fail while ``src/video/voice_router.py`` still returns
bare ``dict`` payloads from ``_align_audio_output`` and keeps untyped
``word_timings`` / ``word_triggers`` / ``metadata`` fields. GREEN once the
frozen Pydantic v2 DTOs exist and are wired through every construction site.
"""

import gc
import warnings
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from src.video.voice_router import (
    ENGINE_KOKORO_LOCAL,
    AlignmentResult,
    MasterVoiceRouter,
    NarrationMetadata,
    RoutedNarrationResult,
    WordTimingDTO,
    WordTriggerDTO,
)


def _word_timing_payload() -> dict:
    return {"word": "classified", "start_sec": 0.5, "end_sec": 0.9, "confidence": 0.92}


def _word_trigger_payload() -> dict:
    return {
        "keyword": "classified",
        "matched_word": "Classified",
        "timestamp_sec": 0.5,
        "end_sec": 0.9,
        "action_type": "stamp",
    }


def _narration_result(**overrides: Any) -> RoutedNarrationResult:
    base: dict[str, Any] = {
        "video_id": "doc_contracts",
        "scene_id": "scene_01",
        "audio_path": Path("scene_01.wav"),
        "filename": "scene_01.wav",
        "duration_seconds": 1.0,
        "filesize_bytes": 128,
        "engine_used": ENGINE_KOKORO_LOCAL,
        "voice_used": "bm_george",
        "is_gold_standard": False,
    }
    base.update(overrides)
    return RoutedNarrationResult(**base)


# ---------------------------------------------------------------------------
# Seed 1: _align_audio_output returns the AlignmentResult DTO (not a dict)
# ---------------------------------------------------------------------------


def test_align_audio_output_returns_alignment_result_dto(tmp_path: Path):
    missing = tmp_path / "missing.wav"
    result = MasterVoiceRouter._align_audio_output(missing, "one two three four five")

    assert isinstance(result, AlignmentResult)
    assert result.duration_sec > 0
    assert result.backend_used == "unavailable"
    assert result.subtitles_path is None
    assert result.word_timings == ()
    assert result.word_triggers == ()


# ---------------------------------------------------------------------------
# Seeds 2 + 5: typed collections and closed action vocabulary
# ---------------------------------------------------------------------------


def test_alignment_result_word_timings_are_typed_dtos():
    result = AlignmentResult(
        duration_sec=1.2,
        backend_used="energy",
        word_timings=(WordTimingDTO(**_word_timing_payload()),),
        word_triggers=(WordTriggerDTO(**_word_trigger_payload()),),
    )

    assert all(isinstance(item, WordTimingDTO) for item in result.word_timings)
    assert all(isinstance(item, WordTriggerDTO) for item in result.word_triggers)

    with pytest.raises(ValidationError):
        AlignmentResult(
            duration_sec=1.0, backend_used="x", word_timings=({"word": "raw"},)
        )


def test_word_trigger_action_type_is_closed():
    assert WordTriggerDTO(**_word_trigger_payload()).action_type == "stamp"

    with pytest.raises(ValidationError):
        WordTriggerDTO(**{**_word_trigger_payload(), "action_type": "not-an-action"})


# ---------------------------------------------------------------------------
# Seed 3: frozen (no mutation)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "dto",
    [
        WordTimingDTO(**_word_timing_payload()),
        WordTriggerDTO(**_word_trigger_payload()),
        NarrationMetadata(format="wav", aligner_backend="energy"),
        AlignmentResult(duration_sec=1.0, backend_used="energy"),
    ],
)
def test_dtos_are_frozen(dto):
    field_name = next(iter(type(dto).model_fields))
    with pytest.raises(ValidationError):
        setattr(dto, field_name, getattr(dto, field_name))


# ---------------------------------------------------------------------------
# Seed 4: extra="forbid"
# ---------------------------------------------------------------------------


def test_dtos_forbid_unknown_fields():
    with pytest.raises(ValidationError):
        WordTimingDTO(**_word_timing_payload(), rogue_field=True)
    with pytest.raises(ValidationError):
        WordTriggerDTO(**_word_trigger_payload(), rogue_field=True)
    with pytest.raises(ValidationError):
        NarrationMetadata(format="mp3", aligner_backend="energy", rogue_field=True)
    with pytest.raises(ValidationError):
        AlignmentResult(duration_sec=1.0, backend_used="energy", rogue_field=True)


# ---------------------------------------------------------------------------
# Seed 6: JSON round-trip
# ---------------------------------------------------------------------------


def test_alignment_result_json_roundtrip():
    original = AlignmentResult(
        duration_sec=3.5,
        subtitles_path=Path("scene_01.srt"),
        backend_used="energy",
        word_timings=(WordTimingDTO(**_word_timing_payload()),),
        word_triggers=(WordTriggerDTO(**_word_trigger_payload()),),
    )
    restored = AlignmentResult.model_validate_json(original.model_dump_json())

    assert restored == original
    assert restored.word_timings[0] == original.word_timings[0]


# ---------------------------------------------------------------------------
# Seed 7: RoutedNarrationResult typed fields preserving legacy construction
# ---------------------------------------------------------------------------


def test_routed_narration_result_uses_dtos_and_keeps_defaults():
    legacy = _narration_result()
    assert legacy.word_timings == ()
    assert legacy.word_triggers == ()
    assert isinstance(legacy.metadata, NarrationMetadata)
    assert legacy.metadata.format == "unknown"
    assert legacy.metadata.aligner_backend == "unavailable"

    typed = _narration_result(
        metadata=NarrationMetadata(
            format="wav", aligner_backend="energy", local_cpu=True
        ),
        word_timings=(WordTimingDTO(**_word_timing_payload()),),
        word_triggers=(WordTriggerDTO(**_word_trigger_payload()),),
    )
    assert typed.metadata.local_cpu is True
    assert typed.word_timings[0].word == "classified"
    assert typed.word_triggers[0].keyword == "classified"


# ---------------------------------------------------------------------------
# CHAOS-001: lock persistence cycle leaks no resources
# ---------------------------------------------------------------------------


def test_chaos_baseline_cancellation(tmp_path: Path):
    # Freeze pre-existing objects so only resources allocated by this run can
    # warn inside the capture window (IMP-0022 pattern, hardened in IMP-0024).
    gc.collect()
    gc.freeze()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            router = MasterVoiceRouter(
                locks_persistence_path=tmp_path / "locks.json",
                output_dir=tmp_path / "audio",
            )
            router.lock_narrator("video_chaos", ENGINE_KOKORO_LOCAL, "bm_george")
            router.release_lock("video_chaos")
            del router
            gc.collect()
    finally:
        gc.unfreeze()

    leaks = [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert leaks == [], [f"{w.category.__name__}: {w.message}" for w in leaks]
