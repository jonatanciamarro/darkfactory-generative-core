#!/usr/bin/env python3
"""Unit tests for DarkFactory Master Audio Mixer (4-Stem Architecture)."""
import json
import struct
import sys
import types
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

# ADR-01: Windows UTF-8 stdout/stderr
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import audio_mixer_master as amm
from audio_mixer_master import (
    AudioMixerMaster,
    create_procedural_foley_stem,
    create_procedural_ost_drone,
    get_ffmpeg_binary,
)


def test_get_ffmpeg_binary():
    bin_path = get_ffmpeg_binary()
    assert bin_path is not None
    assert Path(bin_path).exists() or "ffmpeg" in bin_path.lower()


def test_create_procedural_ost_drone(tmp_path):
    out_wav = tmp_path / "test_ost.wav"
    create_procedural_ost_drone(out_wav, duration=0.5)
    assert out_wav.exists()
    assert out_wav.stat().st_size > 0

    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 44100


def test_create_procedural_foley_stem(tmp_path):
    out_wav = tmp_path / "test_foley.wav"
    create_procedural_foley_stem(out_wav, duration=0.5)
    assert out_wav.exists()
    assert out_wav.stat().st_size > 0

    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 44100


def test_discover_stems():
    mixer = AudioMixerMaster()
    stems = mixer.discover_stems()
    assert "voice" in stems
    assert "ost" in stems
    assert "foley" in stems
    assert "sub_bass" in stems


@patch("subprocess.run")
def test_mix_4stems_mocked(mock_run, tmp_path):
    mixer = AudioMixerMaster(ffmpeg_bin="ffmpeg")
    voice = tmp_path / "voice.mp3"
    ost = tmp_path / "ost.wav"
    foley = tmp_path / "foley.wav"
    sub = tmp_path / "sub.wav"
    out = tmp_path / "out.mp3"

    voice.write_bytes(b"dummy")
    ost.write_bytes(b"dummy")
    foley.write_bytes(b"dummy")
    sub.write_bytes(b"dummy")

    # Mock subprocess success
    mock_run.return_value = MagicMock(returncode=0)

    # Simulate tmp target output created during mix command (skip probing calls whose target is '-')
    def side_effect(cmd, *args, **kwargs):
        if cmd and cmd[-1] != "-":
            Path(cmd[-1]).write_bytes(b"mixed_audio")
        return MagicMock(returncode=0, stderr="Duration: 00:00:10.00, start: 0.000000")

    mock_run.side_effect = side_effect

    success = mixer.mix_4stems(
        voice_stem=voice,
        ost_stem=ost,
        foley_stem=foley,
        sub_bass_stem=sub,
        output_file=out,
    )
    assert success is True
    assert out.exists()


class TestFoleyStemCharacterization:
    """IMP-0025 slice 7: locks create_procedural_foley_stem behavior (exact
    library cue choreography incl. branch priorities and quirks, manifest
    resolution priority, library failure/exception fallbacks, numpy short
    and long timelines, and the pure-python ImportError fallback) before
    decomposition. FoleyLibrary is faked at its module border."""

    @staticmethod
    def _write_script(tmp_path, payload, name="script.json"):
        script = tmp_path / name
        script.write_text(json.dumps(payload), encoding="utf-8")
        return script

    @staticmethod
    def _fake_library(monkeypatch, captured, *, success=True, raises=False):
        class _FakeLibrary:
            def __init__(self, output_dir=None) -> None:
                captured["output_dir"] = output_dir
                if raises:
                    raise RuntimeError("lib down")

            def build_foley_stem(self, cues=None, total_duration_sec=None, output_wav_path=None):
                captured["cues"] = list(cues or [])
                captured["duration"] = total_duration_sec
                captured["output"] = output_wav_path
                if success:
                    Path(output_wav_path).write_bytes(b"lib-stem")
                return types.SimpleNamespace(success=success)

        monkeypatch.setattr("src.video.foley_library.FoleyLibrary", _FakeLibrary)
        return captured

    @staticmethod
    def _cue_tuples(cues):
        return [(c.sfx_name, c.timestamp_sec, c.gain_db) for c in cues]

    @staticmethod
    def _read_samples(path):
        with wave.open(str(path), "rb") as wf:
            info = (wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes())
            frames = wf.readframes(wf.getnframes())
        flat = [v[0] for v in struct.iter_unpack("<h", frames)]
        return info, flat[0::2], flat[1::2]

    def _assert_stereo_wav(self, out, expected_frames):
        info, left, right = self._read_samples(out)
        assert info == (2, 2, 44100, expected_frames)
        assert left == right
        assert left[0] == 0
        return left

    def test_library_exact_cues_for_rich_script(self, tmp_path, monkeypatch):
        script = self._write_script(
            tmp_path,
            {
                "scenes": [
                    {
                        "estimated_duration_sec": 10.0,
                        "overlay_recipe": {"template": "declassified_dossier", "stamp_text": "17-B"},
                        "visual_style_type": "TACTICAL_MAP_MOTION",
                        "audio_text": "Radar glitch (pausa: 2s) foto do arquivo",
                    },
                    {
                        "estimated_duration_sec": 4.0,
                        "overlay_recipe": {"template": "hud_lower_third"},
                        "visual_style_type": "glitch_art",
                        "audio_text": "Míssil com impact e detonação",
                    },
                    {
                        "estimated_duration_sec": 2.0,
                        "overlay_recipe": {},
                        "visual_style_type": "",
                        "audio_text": "fotografia de arquivo",
                    },
                    {},
                ]
            },
        )
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=True)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=20.0, script_path=script)

        assert captured["output_dir"] == out.parent
        assert captured["duration"] == 20.0
        assert self._cue_tuples(captured["cues"]) == [
            ("whoosh_subtle", 0.0, -18.0),
            ("stamp_slam", 1.2, -7.0),
            ("radar_ping", 2.0, -9.0),
            ("glitch_transition", 0.8, -10.0),
            ("camera_shutter", 1.5, -8.0),
            ("sub_riser", 3.5, -11.0),
            ("whoosh_subtle", 10.0, -18.0),
            ("teletype_burst", 10.4, -12.0),
            ("glitch_transition", 10.8, -10.0),
            ("sub_drop", 11.0, -8.0),
            ("whoosh_subtle", 14.0, -18.0),
            ("camera_shutter", 15.5, -8.0),
            ("whoosh_subtle", 16.0, -18.0),  # missing duration defaults to 10s for scene 4
        ]
        assert out.read_bytes() == b"lib-stem"  # library success path: no fallback overwrite

    def test_pausa_cue_uses_duration_minus_two_even_when_negative(self, tmp_path, monkeypatch):
        script = self._write_script(
            tmp_path,
            {"scenes": [{"estimated_duration_sec": 1.0, "audio_text": "(pausa: 2s)"}]},
        )
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=True)

        create_procedural_foley_stem(tmp_path / "foley.wav", duration=5.0, script_path=script)

        assert self._cue_tuples(captured["cues"]) == [
            ("whoosh_subtle", 0.0, -18.0),
            ("sub_riser", -1.0, -11.0),  # quirk preserved: min(1.0 - 2.0, 3.5) == -1.0
        ]

    def test_library_failure_falls_back_to_numpy_short(self, tmp_path, monkeypatch):
        script = self._write_script(tmp_path, {"scenes": [{"audio_text": "x"}]})
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=False)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=0.5, script_path=script)

        assert len(captured["cues"]) >= 1
        left = self._assert_stereo_wav(out, 22050)
        assert any(v != 0 for v in left[100:])

    def test_library_exception_falls_back_to_numpy(self, tmp_path, monkeypatch):
        script = self._write_script(tmp_path, {"scenes": [{"audio_text": "x"}]})
        captured: dict = {}
        self._fake_library(monkeypatch, captured, raises=True)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=0.5, script_path=script)

        self._assert_stereo_wav(out, 22050)

    def test_missing_explicit_script_skips_library(self, tmp_path, monkeypatch):
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=True)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=0.5, script_path=tmp_path / "nope.json")

        assert "cues" not in captured
        self._assert_stereo_wav(out, 22050)

    def test_empty_scenes_skips_library_stem_build(self, tmp_path, monkeypatch):
        script = self._write_script(tmp_path, {"scenes": []})
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=True)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=0.5, script_path=script)

        assert "cues" not in captured
        self._assert_stereo_wav(out, 22050)

    def test_manifest_default_priority_pilot_over_nolan(self, tmp_path, monkeypatch):
        scripts = tmp_path / "data" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "pilot_soviet_glitch.json").write_text(
            json.dumps({"scenes": [{"estimated_duration_sec": 3.0}]}), encoding="utf-8"
        )
        (scripts / "nolan_soviet_glitch.json").write_text(
            json.dumps({"scenes": [{}, {}]}), encoding="utf-8"
        )
        monkeypatch.setattr(amm, "DATA_DIR", tmp_path / "data")
        captured: dict = {}
        self._fake_library(monkeypatch, captured, success=True)

        create_procedural_foley_stem(tmp_path / "foley.wav", duration=5.0)

        assert self._cue_tuples(captured["cues"]) == [("whoosh_subtle", 0.0, -18.0)]

    def test_numpy_short_timeline_exact_alarm_samples(self, tmp_path, monkeypatch):
        import math

        out = tmp_path / "foley.wav"
        create_procedural_foley_stem(out, duration=2.0, script_path=tmp_path / "nope.json")
        _info, left, _right = self._read_samples(out)

        for idx in (4410, 22050, 66150):
            t = idx / 44100
            cycle = t % 1.8
            env = math.exp(-6.0 * (cycle - 0.2) ** 2) if cycle < 0.8 else 0.0
            expected = int(
                max(
                    -1.0,
                    min(
                        1.0,
                        0.2 * env * math.sin(2 * math.pi * 780 * t)
                        + 0.08 * math.sin(2 * math.pi * 55 * t),
                    ),
                )
                * 32767
            )
            assert abs(left[idx] - expected) <= 2, (idx, left[idx], expected)

    def test_numpy_long_timeline_writes_full_duration(self, tmp_path, monkeypatch):
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=46.0, script_path=tmp_path / "nope.json")

        info, left, right = self._read_samples(out)
        assert info == (2, 2, 44100, 44100 * 46)
        assert left == right
        assert max(abs(v) for v in left) > 1000
        assert any(abs(v) > 100 for v in left[:44100])  # act-1 alarm region is not silent

    def test_numpy_import_error_falls_back_to_pure_python(self, tmp_path, monkeypatch):
        monkeypatch.setitem(sys.modules, "numpy", None)
        out = tmp_path / "foley.wav"

        create_procedural_foley_stem(out, duration=0.5, script_path=tmp_path / "nope.json")

        left = self._assert_stereo_wav(out, 22050)
        assert any(v != 0 for v in left[100:])
