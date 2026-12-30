"""Unit and integration test suite for DarkFactory Motion & Visual Pipeline.

Tests:
1. SeedVR25Upscaler local Lanczos4 + CLAHE 4K upscale and dry-run execution.
2. MotionAssetPipeline pre-generation (MapAnimator, HyperFrames, 4K stills, Overlays).
3. CinematicColorGrader dynamic filter graph generation for various film profiles.
4. UniversalTimelineExporter multi-track .otio timeline export with beat markers.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.factory.seedvr_upscaler import SeedVR25Upscaler
from src.generate_motion_assets import MotionAssetPipeline
from src.video.cinematic_color import CinematicColorGrader, FilmLookProfile
from src.video.otio_exporter import (
    TimelineClipRef,
    TimelineMarker,
    UniversalTimelineExporter,
)


class TestSeedVR25Upscaler:
    """Tests for SeedVR 2.5 4K photo upscaling engine."""

    def test_upscaler_initialization(self, tmp_path: Path):
        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        assert upscaler.output_dir.resolve() == tmp_path.resolve()
        assert not upscaler.is_cloud_available()

    def test_upscale_dry_run(self, tmp_path: Path):
        input_img = tmp_path / "test_input.jpg"
        dummy = np.full((100, 100, 3), 128, dtype=np.uint8)
        cv2.imwrite(str(input_img), dummy)

        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        res = upscaler.upscale_image(
            input_image_path=input_img,
            target_width=3840,
            target_height=2160,
            dry_run=True,
        )
        assert res.success
        assert res.output_path.is_file()
        assert res.mode == "dry_run"

        out_img = cv2.imread(str(res.output_path))
        assert out_img is not None
        assert out_img.shape == (2160, 3840, 3)

    def test_upscale_local_high_fidelity(self, tmp_path: Path):
        input_img = tmp_path / "archival_sample.png"
        sample_gradient = np.tile(np.linspace(20, 200, 320, dtype=np.uint8), (180, 1))
        sample_bgr = cv2.merge([sample_gradient, sample_gradient, sample_gradient])
        cv2.imwrite(str(input_img), sample_bgr)

        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        res = upscaler.upscale_image(
            input_image_path=input_img,
            target_width=1920,  # Scaled target for rapid test execution
            target_height=1080,
            dry_run=False,
            denoise=True,
            grain_strength=0.05,
        )
        assert res.success
        assert res.output_path.is_file()
        assert res.mode == "local_lanczos4_clahe"
        assert res.original_size == (320, 180)
        assert res.target_size == (1920, 1080)

        out_img = cv2.imread(str(res.output_path))
        assert out_img is not None
        assert out_img.shape == (1080, 1920, 3)

    def test_upscale_missing_file_fails_gracefully(self, tmp_path: Path):
        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        res = upscaler.upscale_image(tmp_path / "non_existent.jpg")
        assert not res.success
        assert "not found" in (res.error or "").lower()

    def test_upscale_non_standard_aspect_ratio_preserves_geometry(self, tmp_path: Path):
        """Validates that non-16:9 images (e.g. 4:3) are center-cropped without stretching distortion."""
        input_img = tmp_path / "archival_4_3.png"
        # 800x600 (4:3 aspect ratio)
        img = np.zeros((600, 800, 3), dtype=np.uint8)
        # Draw a circle at center
        cv2.circle(img, (400, 300), 100, (255, 255, 255), -1)
        cv2.imwrite(str(input_img), img)

        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        res = upscaler.upscale_image(
            input_image_path=input_img,
            target_width=1920,
            target_height=1080,
            dry_run=False,
            denoise=False,
            preserve_aspect_ratio=True,
        )
        assert res.success
        assert res.output_path.is_file()
        assert res.original_size == (800, 600)
        assert res.target_size == (1920, 1080)

        out_img = cv2.imread(str(res.output_path))
        assert out_img is not None
        assert out_img.shape == (1080, 1920, 3)

        # Inspect circle geometry in the upscaled image: vertical vs horizontal diameter must match
        gray = cv2.cvtColor(out_img, cv2.COLOR_BGR2GRAY)
        coords = np.argwhere(gray > 200)
        min_y, min_x = coords.min(axis=0)
        max_y, max_x = coords.max(axis=0)
        h_diameter = int(max_x - min_x)
        v_diameter = int(max_y - min_y)
        aspect_ratio_circle = h_diameter / max(1, v_diameter)
        # Ratio must be ~1.0 (true circular geometry, not stretched into an ellipse)
        assert 0.95 <= aspect_ratio_circle <= 1.05

    def test_upscale_dry_run_records_source_file_dimensions(self, tmp_path: Path):
        """Validates that dry-run mode measures actual source file dimensions when available."""
        input_img = tmp_path / "measured_sample.png"
        sample = np.full((480, 640, 3), 100, dtype=np.uint8)
        cv2.imwrite(str(input_img), sample)

        upscaler = SeedVR25Upscaler(output_dir=tmp_path)
        res = upscaler.upscale_image(
            input_image_path=input_img,
            target_width=3840,
            target_height=2160,
            dry_run=True,
        )
        assert res.success
        assert res.original_size == (640, 480)
        assert res.target_size == (3840, 2160)


class TestMotionAssetPipeline:
    """Tests for Step 6.5 Motion Assets Pre-Synthesis."""

    @pytest.fixture
    def mock_script(self, tmp_path: Path) -> Path:
        script_data = {
            "title": "Test Documentary",
            "scenes": [
                {
                    "scene_id": 1,
                    "visual_style_type": "HERO_AI_DUAL_SHOT",
                    "estimated_duration_sec": 4.0,
                    "timestamp_marker": "00:00 | RADAR BUNKER",
                    "overlay_recipe": {
                        "template": "tactical_hud",
                        "stamp_text": "DEFCON 2",
                        "coordinates": "54°54'N 37°24'E",
                    },
                },
                {
                    "scene_id": 2,
                    "visual_style_type": "TACTICAL_MAP_MOTION",
                    "estimated_duration_sec": 3.0,
                    "timestamp_marker": "00:15 | FLIGHT PATH",
                    "overlay_recipe": {
                        "template": "tactical_hud",
                        "stamp_text": "AIR CORRIDOR",
                    },
                },
                {
                    "scene_id": 3,
                    "visual_style_type": "DECLASSIFIED_DOSSIER",
                    "estimated_duration_sec": 3.0,
                    "timestamp_marker": "00:30 | DOSSIER",
                    "overlay_recipe": {
                        "template": "declassified_dossier",
                        "stamp_text": "TOP SECRET",
                    },
                },
                {
                    "scene_id": 4,
                    "visual_style_type": "ARCHIVAL_KEN_BURNS",
                    "estimated_duration_sec": 4.0,
                    "timestamp_marker": "00:45 | ARCHIVE",
                },
            ],
        }
        script_file = tmp_path / "mock_script.json"
        with open(script_file, "w", encoding="utf-8") as f:
            json.dump(script_data, f)
        return script_file

    def test_pipeline_dry_run_processing(self, mock_script: Path, tmp_path: Path):
        out_dir = tmp_path / "motion_overlays"
        broll_dir = tmp_path / "broll"

        pipeline = MotionAssetPipeline(
            output_dir=out_dir,
            broll_dir=broll_dir,
            dry_run=True,
            force=True,
        )

        results = pipeline.process_all_scenes(mock_script, limit=4)
        assert results["scenes_processed"] == 4
        assert results["maps_rendered"] >= 1
        assert results["photos_4k_upscaled"] >= 1
        assert results["overlays_rendered"] >= 2


class TestCinematicColorGraderIntegration:
    """Tests for Cinematic Color Science & Film Profile Integration."""

    def test_kodak_profile_filter_generation(self):
        grader = CinematicColorGrader()
        filt = grader.build_filter_graph(FilmLookProfile.KODAK_2383, film_grain=True)
        assert "eq=contrast=" in filt
        assert "colorbalance=" in filt
        assert "noise=c0s=" in filt

    def test_bleach_bypass_profile(self):
        grader = CinematicColorGrader()
        filt = grader.build_filter_graph("bleach_bypass", film_grain=False)
        assert "eq=contrast=" in filt
        assert "noise=c0s=" not in filt

    def test_unknown_profile_fallback(self):
        grader = CinematicColorGrader()
        spec = grader.get_profile("unknown_vintage_look")
        assert spec.id == "kodak_2383"


class TestUniversalTimelineExporter:
    """Tests for OpenTimelineIO multi-track timeline construction."""

    def test_multitrack_otio_export(self, tmp_path: Path):
        exporter = UniversalTimelineExporter(fps=30)

        v1_clips = [
            TimelineClipRef("V1_001", "data/broll/scene_1.mp4", 5.0, 0.0, "Video", 1),
            TimelineClipRef("V1_002", "data/broll/scene_2.mp4", 5.0, 5.0, "Video", 1),
        ]
        a1_clips = [
            TimelineClipRef("A1_Voice", "data/audio/voice.mp3", 10.0, 0.0, "Audio", 1),
        ]
        a2_clips = [
            TimelineClipRef("A2_OST", "data/audio/ost.mp3", 10.0, 0.0, "Audio", 2),
        ]
        markers = [
            TimelineMarker("ACT_I", 0.0, "RED", "The Hook"),
            TimelineMarker("ACT_II", 5.0, "GREEN", "The Escalation"),
        ]

        otio_path = tmp_path / "test_timeline.otio"
        out_file = exporter.export_to_file(
            output_path=otio_path,
            timeline_name="Test Documentary Master Timeline",
            video_clips=v1_clips,
            audio_narration_clips=a1_clips,
            audio_music_clips=a2_clips,
            markers=markers,
        )

        assert out_file.is_file()
        with open(out_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data.get("OTIO_SCHEMA") == "Timeline.1"
        assert len(data.get("tracks", {}).get("children", [])) >= 3
        assert len(data.get("markers", [])) == 2


class TestTacticalGraphicsCompositeEdgeCases:
    """Tests for TacticalGraphicsEngine overlay scaling and edge case protection."""

    def test_composite_motion_overlay_rejects_empty_zero_byte_files(
        self, tmp_path: Path
    ):
        from src.video.tactical_graphics import TacticalGraphicsEngine

        empty_base = tmp_path / "empty_base.mp4"
        empty_base.touch()
        empty_ov = tmp_path / "empty_overlay.mp4"
        empty_ov.touch()
        out_vid = tmp_path / "composited.mp4"

        engine = TacticalGraphicsEngine()
        ok = engine.composite_motion_overlay(
            base_video_path=empty_base,
            overlay_video_path=empty_ov,
            output_video_path=out_vid,
        )
        assert ok is False
        assert not out_vid.exists()


class TestProcessAllScenesCharacterization:
    """IMP-0025 slice 2: locks process_all_scenes behavior before decomposition."""

    def _script(self, tmp_path: Path, scenes: list[dict]) -> Path:
        script = tmp_path / "script.json"
        script.write_text(
            json.dumps({"title": "T", "scenes": scenes}), encoding="utf-8"
        )
        return script

    def test_dry_run_exact_counters_per_style(self, tmp_path: Path):
        scenes = [
            {
                "scene_id": 1,
                "visual_style_type": "TACTICAL_MAP_MOTION",
                "estimated_duration_sec": 4.0,
            },
            {
                "scene_id": 2,
                "visual_style_type": "custom_blueprint_style",
                "estimated_duration_sec": 4.0,
            },
            {
                "scene_id": 3,
                "visual_style_type": "my_archival_cut",
                "estimated_duration_sec": 4.0,
                "overlay_recipe": {"template": "tactical_hud"},
            },
            {
                "scene_id": 4,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 4.0,
            },
        ]
        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=True,
            force=True,
        )

        results = pipeline.process_all_scenes(self._script(tmp_path, scenes))

        assert results["scenes_processed"] == 4
        assert results["maps_rendered"] == 1
        assert results["hyperframes_rendered"] == 1
        assert results["photos_4k_upscaled"] == 1
        assert results["overlays_rendered"] == 1
        assert results["cinetic_rendered"] == 4
        assert results["argon_rendered"] == 4

    def test_real_mode_map_and_overlay_count_and_copy_to_broll(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        map_file = tmp_path / "map_src.mp4"
        map_file.write_bytes(b"map-bytes")
        overlay_file = tmp_path / "overlay.png"
        overlay_file.write_bytes(b"overlay-bytes")
        monkeypatch.setattr(
            MotionAssetPipeline,
            "generate_tactical_map_for_scene",
            lambda self, scene, duration_sec=4.5, on_frame=None: map_file,
        )
        monkeypatch.setattr(
            MotionAssetPipeline,
            "generate_tactical_overlay_stamp_for_scene",
            lambda self, scene: overlay_file,
        )
        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=False,
            force=False,
            enable_cinetic=False,
            enable_argon=False,
        )
        scenes = [
            {
                "scene_id": 1,
                "visual_style_type": "TACTICAL_MAP_MOTION",
                "estimated_duration_sec": 4.0,
                "overlay_recipe": {"template": "tactical_hud"},
            }
        ]

        results = pipeline.process_all_scenes(self._script(tmp_path, scenes))

        assert results["maps_rendered"] == 1
        assert results["overlays_rendered"] == 1
        copied = tmp_path / "broll" / "scene_1.mp4"
        assert copied.read_bytes() == b"map-bytes"

    def test_netflix_engine_failure_does_not_abort_cycle(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        class BoomEngine:
            def __init__(self, **kwargs) -> None:
                pass

            def render_scene_clip(self, dto, on_frame=None):
                raise RuntimeError("boom")

        monkeypatch.setattr(
            "src.video.netflix_investigative_motion.NetflixInvestigativeMotionEngine",
            BoomEngine,
        )
        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=False,
            force=True,
            enable_cinetic=True,
            enable_argon=False,
        )
        scenes = [
            {
                "scene_id": 1,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 4.0,
            },
            {
                "scene_id": 2,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 4.0,
            },
        ]

        results = pipeline.process_all_scenes(self._script(tmp_path, scenes))

        assert results["scenes_processed"] == 2
        assert results["cinetic_rendered"] == 0

    def test_argon_engine_failure_does_not_abort_cycle(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        class BoomArgonEngine:
            def __init__(self, **kwargs) -> None:
                pass

            def render_scene_video(
                self, cfg, output_path=None, preview_only=False, on_frame=None
            ):
                raise RuntimeError("boom")

        monkeypatch.setattr(
            "src.video.argon_documentary_motion.ArgonMotionEngine", BoomArgonEngine
        )
        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=False,
            force=True,
            enable_cinetic=False,
            enable_argon=True,
        )
        scenes = [
            {
                "scene_id": 1,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 4.0,
            },
            {
                "scene_id": 2,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 4.0,
            },
        ]

        results = pipeline.process_all_scenes(self._script(tmp_path, scenes))

        assert results["scenes_processed"] == 2
        assert results["argon_rendered"] == 0


class TestMotionAssetPipelineRenderProfile:
    """IMP-0033: draft/master render profile for faster iteration."""

    def test_default_profile_is_master_1080p30(self, tmp_path: Path):
        pipeline = MotionAssetPipeline(output_dir=tmp_path)
        assert pipeline.profile == "master"
        assert pipeline.target_width == 1920
        assert pipeline.target_height == 1080
        assert pipeline.motion_fps == 30
        assert pipeline.map_fps == 24

    def test_draft_profile_uses_720p24(self, tmp_path: Path):
        from src.generate_motion_assets import _MotionAssetOptions

        pipeline = MotionAssetPipeline(
            output_dir=tmp_path, options=_MotionAssetOptions(profile="draft")
        )
        assert pipeline.profile == "draft"
        assert pipeline.target_width == 1280
        assert pipeline.target_height == 720
        assert pipeline.motion_fps == 24
        assert pipeline.map_fps == 24

    def test_build_render_plan_uses_draft_dimensions(self, tmp_path: Path):
        from src.generate_motion_assets import _MotionAssetOptions

        pipeline = MotionAssetPipeline(
            output_dir=tmp_path,
            options=_MotionAssetOptions(
                dry_run=True,
                enable_cinetic=False,
                enable_argon=False,
                enable_render_progress=False,
                profile="draft",
            ),
        )
        scenes = [
            {"scene_id": 1, "visual_style_type": "TACTICAL_MAP_MOTION"},
            {"scene_id": 2, "visual_style_type": "ANATOMY_ISOMETRIC"},
        ]
        jobs, _skipped = pipeline.build_render_plan(scenes)
        assert jobs, "plan should contain jobs"
        for job in jobs:
            assert job.width == 1280
            assert job.height == 720
            if job.engine == "tactical_map" or job.engine in (
                "hyperframes",
                "netflix_investigative",
                "argon_documentary",
            ):
                assert job.fps == 24

    def test_build_render_plan_master_preserves_legacy_dimensions(self, tmp_path: Path):
        from src.generate_motion_assets import _MotionAssetOptions

        pipeline = MotionAssetPipeline(
            output_dir=tmp_path,
            options=_MotionAssetOptions(
                dry_run=True,
                enable_cinetic=False,
                enable_argon=False,
                enable_render_progress=False,
                profile="master",
            ),
        )
        scenes = [
            {"scene_id": 1, "visual_style_type": "TACTICAL_MAP_MOTION"},
            {"scene_id": 2, "visual_style_type": "ANATOMY_ISOMETRIC"},
        ]
        jobs, _ = pipeline.build_render_plan(scenes)
        by_engine = {j.engine: j for j in jobs}
        assert by_engine["tactical_map"].width == 1920
        assert by_engine["tactical_map"].height == 1080
        assert by_engine["tactical_map"].fps == 24
        assert by_engine["hyperframes"].width == 1920
        assert by_engine["hyperframes"].height == 1080
        assert by_engine["hyperframes"].fps == 30

    def test_profile_aliases_accept_final_render_resolution(self, tmp_path: Path):
        from src.generate_motion_assets import _MotionAssetOptions

        master = MotionAssetPipeline(
            output_dir=tmp_path / "m",
            options=_MotionAssetOptions(profile="1920x1080@30fps"),
        )
        draft = MotionAssetPipeline(
            output_dir=tmp_path / "d",
            options=_MotionAssetOptions(profile="720p"),
        )
        assert master.profile == "master"
        assert master.target_width == 1920
        assert master.motion_fps == 30
        assert draft.profile == "draft"
        assert draft.target_width == 1280
        assert draft.motion_fps == 24

