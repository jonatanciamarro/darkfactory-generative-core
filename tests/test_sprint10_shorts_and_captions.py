"""Sprint 10 TDD Suite: Mobile UI Safe-Zones, Kinetic Captions & 9:16 Vertical Shorts Repurposer."""

from __future__ import annotations

import json
import subprocess
import types
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.dashboard.app import app
from src.video import shorts_repurposer as sr
from src.video.ffmpeg_processor import VideoProperties, get_ffmpeg_binary, probe_video
from src.video.kinetic_captions import (
    CAPTION_STYLES,
    KineticCaptionEngine,
    KineticCaptionResult,
)
from src.video.motion_qa import PLATFORM_SAFE_ZONES, MotionQAInspector, OverlayPlacement
from src.video.shorts_repurposer import ShortsRepurposerEngine


def _make_sample_16x9_master(
    path: Path,
    duration_sec: float = 3.0,
    width: int = 640,
    height: int = 360,
    fps: int = 12,
    salient_x_ratio: float = 0.78,
) -> Path:
    """Synthesize a 16:9 muxed A/V MP4 with high-contrast target shifted horizontally."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_frames = bytearray()
    total_frames = round(duration_sec * fps)
    cx = round(width * salient_x_ratio)
    cy = height // 2

    for i in range(total_frames):
        frm = np.full((height, width, 3), (12, 16, 22), dtype=np.uint8)
        shift = (i % 6) * 2
        cv2.rectangle(frm, (cx - 48, cy - 80 + shift), (cx + 48, cy + 80 + shift), (245, 190, 40), -1)
        cv2.circle(frm, (cx, cy), 22, (255, 255, 255), 3)
        raw_frames.extend(frm.tobytes())

    cmd = [
        get_ffmpeg_binary(),
        "-y",
        "-v",
        "error",
        "-nostats",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-pix_fmt",
        "bgr24",
        "-r",
        str(fps),
        "-i",
        "-",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:duration={duration_sec:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        path.as_posix(),
    ]
    proc = subprocess.run(cmd, input=bytes(raw_frames), capture_output=True, timeout=30)  # noqa: PLW1510
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")[:300]
    return path


def test_motion_qa_mobile_safe_zones_enforced():
    inspector = MotionQAInspector()
    assert {"none", "youtube_shorts", "tiktok", "instagram_reels"}.issubset(PLATFORM_SAFE_ZONES.keys())

    # Bottom captions positioned inside YouTube Shorts bottom description UI deadzone
    bottom_deadzone = [
        OverlayPlacement(overlay_id="cap_bottom", label="Bottom Caption", start_sec=0.0, end_sec=3.0, x=0.08, y=0.80, width=0.65, height=0.14),
    ]
    audit_yt_bad = inspector.audit_overlay_overlaps(
        bottom_deadzone,
        total_duration_sec=3.0,
        step_sec=0.5,
        safe_zone_profile="youtube_shorts",
    )
    assert audit_yt_bad.passed is False
    assert any(b.get("code") == "SAFE_ZONE_VIOLATION" for b in audit_yt_bad.bounds_violations)

    # Engagement icon column violation on TikTok right rail
    right_rail = [
        OverlayPlacement(overlay_id="badge_right", label="Right Stamp", start_sec=0.0, end_sec=2.0, x=0.86, y=0.52, width=0.11, height=0.14),
    ]
    audit_tt_bad = inspector.audit_overlay_overlaps(
        right_rail,
        total_duration_sec=2.0,
        step_sec=0.5,
        safe_zone_profile="tiktok",
    )
    assert audit_tt_bad.passed is False
    assert any(b.get("code") == "SAFE_ZONE_VIOLATION" for b in audit_tt_bad.bounds_violations)

    # Clean safe-zone centered caption band works across all mobile platforms
    safe_band = [
        OverlayPlacement(overlay_id="cap_safe", label="Safe Kinetic Caption", start_sec=0.0, end_sec=3.0, x=0.08, y=0.56, width=0.70, height=0.13),
    ]
    for profile in ("youtube_shorts", "tiktok", "instagram_reels"):
        audit_ok = inspector.audit_overlay_overlaps(
            safe_band,
            total_duration_sec=3.0,
            step_sec=0.5,
            safe_zone_profile=profile,
        )
        assert audit_ok.passed is True, f"Expected clean pass for {profile}, got {audit_ok.bounds_violations}"


def test_kinetic_captions_renders_all_styles_and_ass(tmp_path):
    from src.video.kinetic_captions import _format_ass_ts

    # Verify centisecond rollover prevents invalid 0:00:60.00 timecodes
    assert _format_ass_ts(59.997) == "0:01:00.00"
    assert _format_ass_ts(3599.997) == "1:00:00.00"

    engine = KineticCaptionEngine()
    raw_mp4 = _make_sample_16x9_master(tmp_path / "portrait_seed.mp4", duration_sec=2.0, width=360, height=640, fps=12, salient_x_ratio=0.5)
    timings = engine.timings_from_script(
        "Orbital radar flagged critical anomalous telemetry across every sector.",
        total_duration_sec=2.0,
    )
    assert len(timings) >= 6

    # Verify ASS delimiter neutralization strips { } \ \n tokens
    ass_injected = engine.generate_ass_subtitles(
        segments=engine.build_phrase_segments(
            [{"word": "{\\pos(0,0)}Signal\nInjected", "start_sec": 0.0, "end_sec": 0.6}],
            style="editorial_karaoke",
        ),
        output_ass_path=tmp_path / "sanitized.ass",
        width=540,
        height=960,
        style="editorial_karaoke",
    )
    ass_text = ass_injected.read_text(encoding="utf-8")
    assert "\\pos" not in ass_text
    assert "\nInjected" not in ass_text

    for style in CAPTION_STYLES:
        out_mp4 = tmp_path / f"captioned_{style}.mp4"
        res = engine.render_captioned_video(
            input_video_path=raw_mp4,
            output_video_path=out_mp4,
            word_timings=timings,
            style=style,
            safe_zone_profile="youtube_shorts",
            trigger_keywords=["critical", "radar"],
        )
        assert res.success is True, res.error
        assert res.style == style
        assert res.phrase_count >= 2
        assert Path(res.video_path).is_file()
        assert Path(res.ass_path).is_file()
        assert "Dialogue:" in Path(res.ass_path).read_text(encoding="utf-8")
        assert res.overlap_audit.get("passed") is True
        props = probe_video(Path(res.video_path))
        assert props.width == 360 and props.height == 640


def test_shorts_repurposer_crops_16x9_with_salience_and_clean_broll(tmp_path):
    master = _make_sample_16x9_master(
        tmp_path / "master_16x9.mp4",
        duration_sec=3.0,
        width=640,
        height=360,
        fps=12,
        salient_x_ratio=0.80,
    )
    assert probe_video(master).has_audio is True

    engine = ShortsRepurposerEngine(output_dir=tmp_path / "shorts_out")
    res = engine.repurpose_to_vertical_short(
        title="Orbital Telemetry Breach",
        script="Declassified sensors recorded acute electromagnetic interference over northern silos.",
        source_video_path=master,
        style="hormozi_pop",
        safe_zone_profile="tiktok",
        target_duration_sec=2.0,
        width=540,
        height=960,
        fps=12,
        export_clean_broll=True,
    )

    assert res.success is True, res.error
    assert res.safe_zone_passed is True
    assert res.salient_center_x > 0.55

    short_props = probe_video(Path(res.short_video_path))
    assert short_props.width == 540
    assert short_props.height == 960
    assert short_props.has_audio is True

    assert res.clean_broll_path is not None
    assert res.clean_broll_muted is True
    broll_props = probe_video(Path(res.clean_broll_path))
    assert broll_props.width == 540
    assert broll_props.height == 960
    assert broll_props.has_audio is False

    manifest_data = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
    assert manifest_data["clean_broll_muted"] is True
    assert Path(res.ass_path).is_file()


def test_sprint10_endpoint_and_security_guards():
    client = TestClient(app)
    paths_to_clean: list[Path] = []

    try:
        res_ok = client.post(
            "/api/v1/video/repurpose-short",
            json={
                "title": "Sprint 10 Endpoint Test Short",
                "script": "Rapid telemetry sweep confirming clean vertical mobile safe zones.",
                "style": "terminal_typewriter",
                "safe_zone_profile": "instagram_reels",
                "target_duration_sec": 3.0,
                "width": 540,
                "height": 960,
                "fps": 12,
                "export_clean_broll": True,
            },
        )
        assert res_ok.status_code == 200, res_ok.text
        body = res_ok.json()
        assert body["success"] is True
        assert body["safe_zone_passed"] is True
        assert body["clean_broll_muted"] is True

        for key in ("short_video_path", "ass_path", "clean_broll_path", "manifest_path"):
            val = body.get(key)
            if val:
                p = Path(val)
                assert p.is_file()
                paths_to_clean.append(p)
                if key == "short_video_path":
                    raw_variant = p.with_name(f"{p.stem.replace('_captioned', '')}_raw.mp4")
                    paths_to_clean.append(raw_variant)
                elif key == "clean_broll_path":
                    paths_to_clean.append(p.with_suffix(".html"))
                    paths_to_clean.append(p.with_name(f"{p.stem}_contact_sheet.png"))

        # Traversal attempt rejected at boundary
        res_trav = client.post(
            "/api/v1/video/repurpose-short",
            json={
                "title": "Traversal Guard",
                "source_video_path": "../../Windows/System32/drivers/etc/hosts",
            },
        )
        assert res_trav.status_code == 400

        # Invalid style / whitespace title rejected with 400
        res_style = client.post(
            "/api/v1/video/repurpose-short",
            json={"title": "Bad Style", "style": "invalid_style_name"},
        )
        assert res_style.status_code == 400

        res_ws = client.post(
            "/api/v1/video/repurpose-short",
            json={"title": "   "},
        )
        assert res_ws.status_code == 400
    finally:
        for p in paths_to_clean:
            p.unlink(missing_ok=True)


class TestShortsRepurposerCharacterization:
    """IMP-0025 slice 5: locks repurpose_to_vertical_short behavior (guards,
    window/timing shift, crop vs procedural base, audio slice extraction,
    caption-failure defaults) before decomposition. Collaborators are faked
    at the module/instance boundaries; no real FFmpeg/HyperFrames work runs."""

    @staticmethod
    def _props(path, *, duration=10.0, has_audio=True, width=640, height=360):
        return VideoProperties(
            path=Path(path),
            width=width,
            height=height,
            duration_seconds=duration,
            fps=24.0,
            video_codec="h264",
            audio_codec="aac" if has_audio else None,
            has_audio=has_audio,
            bitrate_kbps=800,
            filesize_bytes=10,
            aspect_ratio="16:9",
        )

    def _install_probe(self, monkeypatch, *, master_duration=10.0):
        def _probe(path):
            name = Path(path).name
            if "_short_9x16" in name:
                return self._props(path, duration=2.0, width=540, height=960)
            if "clean_broll" in name:
                return self._props(path, duration=2.0, has_audio=False, width=540, height=960)
            return self._props(path, duration=master_duration)

        monkeypatch.setattr(sr, "probe_video", _probe)

    def _fake_crop(self, engine, monkeypatch, captured, *, ok=True, error=None):
        def _crop(**kwargs):
            captured.update(kwargs)
            if ok:
                Path(kwargs["output_video"]).write_bytes(b"crop")
            return ok, error

        monkeypatch.setattr(engine, "_crop_9x16_to_mp4", _crop)
        monkeypatch.setattr(engine, "detect_salient_center_x", lambda *a, **k: 0.62)

    def _fake_caption_success(self, engine, monkeypatch, captured):
        def _render(**kwargs):
            captured.update(kwargs)
            captured["audio_existed_during_render"] = (
                kwargs.get("audio_path") is not None and Path(kwargs["audio_path"]).is_file()
            )
            out = Path(kwargs["output_video_path"])
            out.write_bytes(b"final")
            return KineticCaptionResult(
                success=True,
                style=kwargs["style"],
                phrase_count=1,
                word_count=len(list(kwargs["word_timings"])),
                video_path=str(out),
                ass_path=str(out.with_suffix(".ass")),
                safe_zone_profile=kwargs["safe_zone_profile"],
                overlap_audit={"passed": True},
            )

        monkeypatch.setattr(engine.caption_engine, "render_captioned_video", _render)

    def _fake_hyperframes(self, monkeypatch, captured, *, success=True, error=None):
        class _FakeHF:
            def __init__(self, output_dir=None) -> None:
                captured["hf_output_dir"] = output_dir

            def render_motion_clip(self, **kwargs):
                captured.update(kwargs)
                if success:
                    Path(kwargs["output_path"]).write_bytes(b"hf")
                    return types.SimpleNamespace(
                        success=True, output_video_path=Path(kwargs["output_path"]), error=None
                    )
                return types.SimpleNamespace(success=False, output_video_path=None, error=error)

        monkeypatch.setattr(sr, "HyperFramesMotionEngine", _FakeHF)

    def test_guards_empty_title_unknown_zone_and_missing_files(self, tmp_path):
        engine = ShortsRepurposerEngine(output_dir=tmp_path / "out")
        with pytest.raises(ValueError, match="Short title cannot be empty"):
            engine.repurpose_to_vertical_short(title="   ")
        with pytest.raises(ValueError, match="Unknown safe_zone_profile"):
            engine.repurpose_to_vertical_short(title="T", safe_zone_profile="myspace")

        missing_src = tmp_path / "nope.mp4"
        res_src = engine.repurpose_to_vertical_short(
            title="T", source_video_path=missing_src, safe_zone_profile=" TikTok "
        )
        assert res_src.success is False
        assert res_src.error == f"Source video not found: {missing_src}"
        assert res_src.safe_zone_profile == "tiktok"
        assert res_src.style == "editorial_karaoke"
        assert res_src.short_video_path is None
        assert res_src.salient_center_x == 0.5

        missing_audio = tmp_path / "nope.m4a"
        res_audio = engine.repurpose_to_vertical_short(title="T", audio_path=missing_audio)
        assert res_audio.success is False
        assert res_audio.error == f"Audio file not found: {missing_audio}"

        res_both = engine.repurpose_to_vertical_short(
            title="T", source_video_path=missing_src, audio_path=missing_audio
        )
        assert res_both.error is not None and res_both.error.startswith("Source video not found")

    def test_source_crop_clean_broll_and_window_shift_at_zero(self, tmp_path, monkeypatch):
        master = tmp_path / "master.mp4"
        master.write_bytes(b"x")
        audio = tmp_path / "voice.m4a"
        audio.write_bytes(b"x")
        out_root = tmp_path / "out"
        engine = ShortsRepurposerEngine(output_dir=out_root)
        self._install_probe(monkeypatch, master_duration=10.0)
        crop_cap: dict = {}
        cap_cap: dict = {}
        self._fake_crop(engine, monkeypatch, crop_cap)
        self._fake_caption_success(engine, monkeypatch, cap_cap)

        res = engine.repurpose_to_vertical_short(
            title="Orbital Telemetry",
            script="unused when timings provided",
            source_video_path=master,
            audio_path=audio,
            output_dir=out_root,
            style="hormozi_pop",
            safe_zone_profile="tiktok",
            target_duration_sec=2.0,
            width=320,
            height=568,
            word_timings=[
                {"word": "Alpha", "start_sec": 1.0, "end_sec": 2.0},
                {"word": "Beta", "start_sec": 9.0, "end_sec": 9.5},
                {"word": "Gamma", "start_sec": 0.5, "end_sec": 1.5},
            ],
            word_triggers=[{"timestamp_sec": 1.2}],
            export_clean_broll=True,
        )

        assert res.success is True, res.error
        expected_clean = out_root / "orbital_telemetry_clean_broll_9x16.mp4"
        assert crop_cap["output_video"] == expected_clean
        assert crop_cap["strip_audio"] is True
        assert crop_cap["center_x_norm"] == 0.62
        assert crop_cap["start_sec"] == 0.0 and crop_cap["duration_sec"] == 2.0
        assert crop_cap["target_w"] == 320 and crop_cap["target_h"] == 568
        assert res.clean_broll_path == expected_clean.as_posix()
        assert res.clean_broll_muted is True
        assert res.salient_center_x == 0.62
        assert res.window_start_sec == 0.0 and res.window_end_sec == 2.0
        # Final-file probe (540x960/2.0s fake) wins over width/height params.
        assert (res.width, res.height, res.duration_sec) == (540, 960, 2.0)
        assert cap_cap["word_timings"] == [
            {"word": "Alpha", "start_sec": 1.0, "end_sec": 2.0},
            {"word": "Gamma", "start_sec": 0.5, "end_sec": 1.5},
        ]
        # Window starts at 0: no audio slice is extracted, original audio is used.
        assert cap_cap["audio_path"] == audio
        manifest = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
        assert manifest["window_start_sec"] == 0.0
        assert manifest["clean_broll_muted"] is True

    def test_audio_slice_extraction_late_window_and_no_export_cleanup(self, tmp_path, monkeypatch):
        master = tmp_path / "master.mp4"
        master.write_bytes(b"x")
        audio = tmp_path / "voice.m4a"
        audio.write_bytes(b"x")
        out_root = tmp_path / "out"
        engine = ShortsRepurposerEngine(output_dir=out_root)
        self._install_probe(monkeypatch, master_duration=10.0)
        crop_cap: dict = {}
        cap_cap: dict = {}
        self._fake_crop(engine, monkeypatch, crop_cap)
        self._fake_caption_success(engine, monkeypatch, cap_cap)
        run_cap: dict = {}

        def _run(cmd, **kwargs):
            run_cap["cmd"] = cmd
            slice_path = Path(cmd[-1])
            slice_path.write_bytes(b"slice")
            run_cap["slice_path"] = slice_path
            return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

        monkeypatch.setattr(sr.subprocess, "run", _run)

        res = engine.repurpose_to_vertical_short(
            title="Late Window",
            source_video_path=master,
            audio_path=audio,
            output_dir=out_root,
            target_duration_sec=2.0,
            width=540,
            height=960,
            word_timings=[
                {"word": "Late", "start_sec": 5.0, "end_sec": 6.0},
                {"word": "Peak", "start_sec": 6.0, "end_sec": 7.0},
                {"word": "Early", "start_sec": 0.0, "end_sec": 1.0},
            ],
            word_triggers=[{"timestamp_sec": t} for t in (6.0, 6.1, 6.2, 6.3)],
            export_clean_broll=False,
        )

        assert res.success is True, res.error
        assert res.window_start_sec == 4.5 and res.window_end_sec == 6.5
        assert crop_cap["output_video"] == out_root / "late_window_vertical_base.mp4"
        assert "-ss" in run_cap["cmd"] and "4.500" in run_cap["cmd"]
        assert "-t" in run_cap["cmd"] and "2.000" in run_cap["cmd"]
        assert audio.as_posix() in run_cap["cmd"]
        assert cap_cap["audio_path"] == run_cap["slice_path"]
        assert cap_cap["audio_path"].name.startswith("late_window_win_audio_")
        assert cap_cap["audio_existed_during_render"] is True
        assert not run_cap["slice_path"].exists()
        assert cap_cap["word_timings"] == [
            {"word": "Late", "start_sec": 0.5, "end_sec": 1.5},
            {"word": "Peak", "start_sec": 1.5, "end_sec": 2.0},
        ]
        # export_clean_broll=False: base crop is deleted in the finally cleanup.
        assert res.clean_broll_path is None
        assert not (out_root / "late_window_vertical_base.mp4").exists()

    def test_audio_slice_failure_keeps_original_audio(self, tmp_path, monkeypatch):
        master = tmp_path / "master.mp4"
        master.write_bytes(b"x")
        audio = tmp_path / "voice.m4a"
        audio.write_bytes(b"x")
        out_root = tmp_path / "out"
        engine = ShortsRepurposerEngine(output_dir=out_root)
        self._install_probe(monkeypatch, master_duration=10.0)
        self._fake_crop(engine, monkeypatch, {})
        cap_cap: dict = {}
        self._fake_caption_success(engine, monkeypatch, cap_cap)
        monkeypatch.setattr(
            sr.subprocess,
            "run",
            lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"no"),
        )

        res = engine.repurpose_to_vertical_short(
            title="Late Window",
            source_video_path=master,
            audio_path=audio,
            output_dir=out_root,
            target_duration_sec=2.0,
            word_timings=[{"word": "Peak", "start_sec": 6.0, "end_sec": 7.0}],
            word_triggers=[{"timestamp_sec": t} for t in (6.0, 6.1, 6.2, 6.3)],
            export_clean_broll=True,
        )

        assert res.success is True, res.error
        assert cap_cap["audio_path"] == audio
        assert list(out_root.glob("*_win_audio_*.m4a")) == []

    def test_crop_failure_messages_clean_vs_base(self, tmp_path, monkeypatch):
        master = tmp_path / "master.mp4"
        master.write_bytes(b"x")
        timings = [{"word": "Alpha", "start_sec": 0.0, "end_sec": 1.0}]

        for export_clean, expected in (
            (True, "9:16 B-roll crop failed: boom"),
            (False, "9:16 crop failed: boom"),
        ):
            engine = ShortsRepurposerEngine(output_dir=tmp_path / "out")
            self._install_probe(monkeypatch, master_duration=10.0)
            self._fake_crop(engine, monkeypatch, {}, ok=False, error="boom")
            cap_cap: dict = {}
            self._fake_caption_success(engine, monkeypatch, cap_cap)
            res = engine.repurpose_to_vertical_short(
                title="Crop Fail",
                source_video_path=master,
                output_dir=tmp_path / "out",
                target_duration_sec=2.0,
                word_timings=timings,
                export_clean_broll=export_clean,
            )
            assert res.success is False
            assert res.error == expected
            assert res.salient_center_x == 0.62
            assert "output_video_path" not in cap_cap

    def test_procedural_base_when_no_source_success_and_failures(self, tmp_path, monkeypatch):
        self._install_probe(monkeypatch)
        hf_cap: dict = {}
        cap_cap: dict = {}
        engine = ShortsRepurposerEngine(output_dir=tmp_path / "out")
        self._fake_hyperframes(monkeypatch, hf_cap, success=True)
        self._fake_caption_success(engine, monkeypatch, cap_cap)

        res = engine.repurpose_to_vertical_short(
            title="Signal: 1983! @#$",
            script="Procedural dossier brief words here",
            output_dir=tmp_path / "out",
            target_duration_sec=3.0,
            width=540,
            height=960,
            fps=12,
            export_clean_broll=True,
        )

        assert res.success is True, res.error
        assert hf_cap["template"] == "vertical_dossier_short"
        assert hf_cap["title"] == "SIGNAL: 1983"
        assert hf_cap["force_procedural"] is True and hf_cap["muted"] is True
        assert hf_cap["output_path"].name == "signal_1983_clean_broll_9x16.mp4"
        assert res.clean_broll_path == hf_cap["output_path"].as_posix()
        assert res.salient_center_x == 0.5
        assert Path(cap_cap["input_video_path"]) == hf_cap["output_path"]
        assert cap_cap["word_timings"][0]["word"] == "Procedural"

        for error, expected in (("hf boom", "hf boom"), (None, "Procedural 9:16 render failed")):
            hf_fail: dict = {}
            cap_fail: dict = {}
            engine_fail = ShortsRepurposerEngine(output_dir=tmp_path / "out2")
            self._fake_hyperframes(monkeypatch, hf_fail, success=False, error=error)
            self._fake_caption_success(engine_fail, monkeypatch, cap_fail)
            res_fail = engine_fail.repurpose_to_vertical_short(
                title="Signal Fail", output_dir=tmp_path / "out2", target_duration_sec=3.0
            )
            assert res_fail.success is False
            assert res_fail.error == expected
            assert "output_video_path" not in cap_fail

    def test_caption_failure_manifest_defaults(self, tmp_path, monkeypatch):
        master = tmp_path / "master.mp4"
        master.write_bytes(b"x")
        out_root = tmp_path / "out"
        engine = ShortsRepurposerEngine(output_dir=out_root)
        self._install_probe(monkeypatch, master_duration=10.0)
        self._fake_crop(engine, monkeypatch, {})

        def _render_fail(**kwargs):
            return KineticCaptionResult(
                success=False,
                style=kwargs["style"],
                phrase_count=0,
                word_count=0,
                video_path=None,
                ass_path=None,
                overlap_audit={},
                error="cap boom",
            )

        monkeypatch.setattr(engine.caption_engine, "render_captioned_video", _render_fail)
        res = engine.repurpose_to_vertical_short(
            title="Caption Fail",
            source_video_path=master,
            output_dir=out_root,
            target_duration_sec=2.0,
            width=320,
            height=568,
            word_timings=[{"word": "Alpha", "start_sec": 0.0, "end_sec": 1.0}],
            export_clean_broll=True,
        )

        assert res.success is False
        assert res.error == "cap boom"
        assert (res.width, res.height, res.duration_sec) == (320, 568, 2.0)
        assert res.safe_zone_passed is False
        assert res.short_video_path is None
        assert res.clean_broll_path is not None and Path(res.clean_broll_path).is_file()
        manifest = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
        assert manifest["success"] is False and manifest["error"] == "cap boom"

    def test_aligner_timings_when_audio_and_script(self, tmp_path, monkeypatch):
        audio = tmp_path / "voice.m4a"
        audio.write_bytes(b"x")
        self._install_probe(monkeypatch)
        align_cap: dict = {}

        class _DTO:
            def __init__(self, payload) -> None:
                self._payload = payload

            def to_dict(self):
                return dict(self._payload)

        class _FakeAligner:
            def align_transcript(self, *, audio_path, transcript, save_srt):
                align_cap.update(audio_path=audio_path, transcript=transcript, save_srt=save_srt)
                return types.SimpleNamespace(
                    word_timings=[_DTO({"word": "Aligned", "start_sec": 0.0, "end_sec": 1.0})],
                    word_triggers=[_DTO({"timestamp_sec": 0.5})],
                )

        def _probe_audio(path, fallback_word_count=0):
            align_cap["fallback_word_count"] = fallback_word_count
            return 8.0

        monkeypatch.setattr(sr, "VoiceAligner", _FakeAligner)
        monkeypatch.setattr(sr, "probe_audio_duration", _probe_audio)
        self._fake_hyperframes(monkeypatch, {}, success=True)
        cap_cap: dict = {}
        engine = ShortsRepurposerEngine(output_dir=tmp_path / "out")
        self._fake_caption_success(engine, monkeypatch, cap_cap)

        res = engine.repurpose_to_vertical_short(
            title="Align Test",
            script="Aligned words promptly",
            audio_path=audio,
            output_dir=tmp_path / "out",
            target_duration_sec=15.0,
        )

        assert res.success is True, res.error
        assert align_cap["audio_path"] == audio
        assert align_cap["transcript"] == "Aligned words promptly"
        assert align_cap["save_srt"] is False
        assert align_cap["fallback_word_count"] == 3
        assert cap_cap["word_timings"] == [{"word": "Aligned", "start_sec": 0.0, "end_sec": 1.0}]

    def test_title_timings_when_no_script_or_audio(self, tmp_path, monkeypatch):
        self._install_probe(monkeypatch)
        self._fake_hyperframes(monkeypatch, {}, success=True)
        cap_cap: dict = {}
        engine = ShortsRepurposerEngine(output_dir=tmp_path / "out")
        self._fake_caption_success(engine, monkeypatch, cap_cap)

        res = engine.repurpose_to_vertical_short(
            title="Only Title Words", output_dir=tmp_path / "out", target_duration_sec=3.0
        )

        assert res.success is True, res.error
        assert [w["word"] for w in cap_cap["word_timings"]] == ["Only", "Title", "Words"]
