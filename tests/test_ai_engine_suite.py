"""Contract tests for the AI Engine Suite DTOs (IMP-0013 / ADR-021).

RED phase: these tests must fail while ``src/ai_engine_suite.py`` still returns
bare ``dict`` payloads, and go GREEN once the immutable Pydantic v2 DTOs are
implemented. Invariants covered: I1 frozen, I2 extra=forbid, I3 closed enums,
I4 EngineSuiteReport boundary, I5 JSON round-trip, I6 fail-fast, I7 explicit
AuthStatusReport. CHAOS-001 checks that a full dry-run leaks no resources.
"""

import gc
import warnings
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.ai_engine_suite import (
    AuthStatusReport,
    CosyVoiceResult,
    DarkFactoryAITester,
    EngineAuthStatus,
    EngineKind,
    EngineResult,
    EngineStatus,
    EngineSuiteReport,
    FlowImageResult,
    FlowMusicResult,
    FlowVideoResult,
    FoleyResult,
    MiniMaxMusicResult,
    MiniMaxVideoResult,
)

ENGINE_KEYS = (
    "google_flow_video",
    "google_flow_image",
    "google_flow_music",
    "runninghub_minimax_h3",
    "runninghub_minimax_music",
    "runninghub_cosyvoice",
)


def _tester(output_dir: Path | None = None) -> DarkFactoryAITester:
    if output_dir is not None:
        return DarkFactoryAITester(output_dir=output_dir, dry_run=True)
    return DarkFactoryAITester(dry_run=True)


def test_auth_status_report_is_typed_dto():
    report = _tester().check_engine_auth_status()
    assert isinstance(report, AuthStatusReport)
    for key in ENGINE_KEYS:
        status = getattr(report, key)
        assert isinstance(status, EngineAuthStatus)
        assert isinstance(status.type, EngineKind)
        assert isinstance(status.authenticated, bool)
        assert isinstance(status.ready, bool)
    assert report.google_flow_video.type is EngineKind.VIDEO_T2V
    assert report.google_flow_image.type is EngineKind.IMAGE_T2I
    assert report.runninghub_cosyvoice.type is EngineKind.TTS
    assert report.runninghub_cosyvoice.workflow_id == "2118531898170486785"


def test_dry_run_engines_return_typed_dtos(tmp_path: Path):
    report = _tester(tmp_path).run_all()
    assert isinstance(report, EngineSuiteReport)
    results = report.engine_results

    assert isinstance(results.google_flow_video, FlowVideoResult)
    assert isinstance(results.google_flow_image, FlowImageResult)
    assert isinstance(results.google_flow_music, FlowMusicResult)
    assert isinstance(results.runninghub_minimax_h3, MiniMaxVideoResult)
    assert isinstance(results.runninghub_minimax_music, MiniMaxMusicResult)
    assert isinstance(results.runninghub_cosyvoice, CosyVoiceResult)
    assert isinstance(results.foley_sfx_library, FoleyResult)

    for result in (
        results.google_flow_video,
        results.google_flow_image,
        results.google_flow_music,
        results.runninghub_minimax_h3,
        results.runninghub_minimax_music,
        results.runninghub_cosyvoice,
        results.foley_sfx_library,
    ):
        assert result.status is EngineStatus.SUCCESS

    assert (tmp_path / "ai_engines_test_report.json").exists()


def test_dtos_are_frozen():
    result = FlowVideoResult(engine="google_flow_video", status=EngineStatus.SUCCESS)
    with pytest.raises(ValidationError):
        result.status = EngineStatus.ERROR


def test_dtos_forbid_unknown_fields():
    with pytest.raises(ValidationError):
        FlowVideoResult(engine="google_flow_video", status=EngineStatus.SUCCESS, style="nope")


def test_engine_status_is_closed_enum():
    with pytest.raises(ValidationError):
        EngineResult(engine="google_flow_video", status="not-a-status")


def test_engine_suite_report_json_roundtrip(tmp_path: Path):
    report = _tester(tmp_path).run_all()
    restored = EngineSuiteReport.model_validate_json(report.model_dump_json())
    assert restored == report


def test_chaos_baseline_cancellation(tmp_path: Path):
    """CHAOS-001: a full dry-run pass must not leak resources."""
    # Freeze every object created before this test: only resources allocated
    # by this run can be collected (and warn) inside the capture window, so
    # unrelated garbage from earlier tests is never attributed here
    # (IMP-0022 pre-collect was necessary but not sufficient — IMP-0024).
    gc.collect()
    gc.freeze()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            _tester(tmp_path).run_all()
            gc.collect()
    finally:
        gc.unfreeze()
    leaks = [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert leaks == [], [f"{w.category.__name__}: {w.message}" for w in leaks]
