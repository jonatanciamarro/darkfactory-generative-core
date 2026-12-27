"""IMP-0025 slice 12: options-object contracts for former params-only APIs.

RED first: the ``options=`` bundles do not exist yet. Legacy kwargs forms must
keep working unchanged (characterization), unknown kwargs and options+legacy
conflicts must raise TypeError.
"""

from __future__ import annotations

import pytest

from src.generate_motion_assets import MotionAssetPipeline, _MotionAssetOptions
from src.video.hyperframes_engine import HyperFramesMotionEngine, _PreviewGateOptions
from src.video.render_progress import (
    RenderProgressTracker,
    _RenderJobInput,
    _RenderTrackerOptions,
    make_render_job,
)
from src.video.shorts_repurposer import ShortsRepurposerEngine, _RepurposeOptions
from src.youtube_algorithm_booster import (
    YouTubeAlgorithmBooster,
    _KeyMomentsOptions,
)


class _FakePreviewResult:
    def __init__(self) -> None:
        self.is_preview_gate = False


def test_preview_gate_options_form_clamps_and_delegates(tmp_path, monkeypatch):
    engine = HyperFramesMotionEngine(output_dir=tmp_path)
    captured: dict = {}

    def fake_render_motion_clip(**kwargs):
        captured.update(kwargs)
        return _FakePreviewResult()

    monkeypatch.setattr(engine, "render_motion_clip", fake_render_motion_clip)
    result = engine.render_preview_gate(
        "template_x",
        "Title",
        options=_PreviewGateOptions(duration_sec=45.0, width=640),
    )
    assert result.is_preview_gate is True
    assert captured["duration_sec"] == 20.0
    assert captured["width"] == 640
    assert captured["template"] == "template_x"


def test_preview_gate_legacy_kwargs_and_conflicts(tmp_path, monkeypatch):
    engine = HyperFramesMotionEngine(output_dir=tmp_path)
    monkeypatch.setattr(engine, "render_motion_clip", lambda **kw: _FakePreviewResult())
    # Legacy kwargs form still works.
    result = engine.render_preview_gate("t", "Title", duration_sec=5.0)
    assert result.is_preview_gate is True
    with pytest.raises(TypeError):
        engine.render_preview_gate("t", "Title", unknown_kwarg=1)
    with pytest.raises(TypeError, match="not both"):
        engine.render_preview_gate(
            "t", "Title", options=_PreviewGateOptions(), duration_sec=5.0
        )


def test_repurpose_options_form_reaches_same_guard(tmp_path):
    engine = ShortsRepurposerEngine(output_dir=tmp_path)
    with pytest.raises(ValueError):
        engine.repurpose_to_vertical_short("   ", options=_RepurposeOptions())
    with pytest.raises(ValueError):
        engine.repurpose_to_vertical_short(title="   ")
    with pytest.raises(TypeError, match="not both"):
        engine.repurpose_to_vertical_short("T", options=_RepurposeOptions(), width=720)


def test_key_moments_options_and_legacy_forms_match():
    booster = YouTubeAlgorithmBooster()
    chapters = [
        {"time_sec": 0.0, "title_en": "Cold Open"},
        {"time_sec": 60.0, "title_en": "The Alarm"},
    ]
    via_options = booster.generate_key_moments_json_ld(
        options=_KeyMomentsOptions(
            project_id="vid_001",
            title="The 1983 Soviet Glitch",
            description="Declassified telemetry analysis.",
            duration_sec=120.0,
            chapters=chapters,
        )
    )
    via_legacy = booster.generate_key_moments_json_ld(
        project_id="vid_001",
        title="The 1983 Soviet Glitch",
        description="Declassified telemetry analysis.",
        duration_sec=120.0,
        chapters=chapters,
    )
    assert via_options.model_dump() == via_legacy.model_dump()
    assert via_options.duration == "PT2M0S"
    with pytest.raises(TypeError):
        booster.generate_key_moments_json_ld(bogus=1)


def test_make_render_job_spec_and_legacy_forms_match():
    spec = _RenderJobInput(
        job_id="j1",
        engine="cinetic",
        scene_id=3,
        duration_sec=2.0,
        fps=30,
        width=1920,
        height=1080,
    )
    via_spec = make_render_job(spec)
    via_legacy = make_render_job(
        job_id="j1",
        engine="cinetic",
        scene_id=3,
        duration_sec=2.0,
        fps=30,
        width=1920,
        height=1080,
    )
    assert via_spec.model_dump() == via_legacy.model_dump()
    assert via_spec.frames == 60
    with pytest.raises(TypeError, match="not both"):
        make_render_job(spec, fps=24)


def test_motion_pipeline_options_form(tmp_path):
    pipeline = MotionAssetPipeline(
        output_dir=tmp_path / "out",
        options=_MotionAssetOptions(dry_run=True, force=True, enable_argon=False),
    )
    assert pipeline.dry_run is True
    assert pipeline.force is True
    assert pipeline.enable_argon is False
    assert pipeline.enable_cinetic is True


def test_tracker_options_form():
    job = make_render_job(
        job_id="j1",
        engine="cinetic",
        scene_id=1,
        duration_sec=1.0,
        fps=30,
        width=640,
        height=360,
    )
    tracker = RenderProgressTracker(
        [job],
        options=_RenderTrackerOptions(emit_terminal=False, min_emit_interval=0.5),
    )
    assert tracker._min_emit_interval == 0.5
    assert tracker._emit_terminal is False
