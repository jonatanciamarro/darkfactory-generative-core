"""Unit tests for DarkFactory Voice Engine (Deepgram) and Audio Engine."""

import json
import sys
import types
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from src.video.audio_engine import (
    ACOUSTIC_PROFILES,
    DarkFactoryAudioEngine,
    SoundtrackResult,
)
from src.video.voice_engine import (
    DEEPGRAM_VOICE_CATALOG,
    DEFAULT_DARKFACTORY_VOICE,
    DeepgramVoiceEngine,
    VoiceSynthesisResult,
)


def test_deepgram_voice_catalog():
    """Verify default voices exist and have correct metadata."""
    assert DEFAULT_DARKFACTORY_VOICE in DEEPGRAM_VOICE_CATALOG
    assert "aura-helios-en" in DEEPGRAM_VOICE_CATALOG
    assert "aura-asteria-en" in DEEPGRAM_VOICE_CATALOG
    assert DEEPGRAM_VOICE_CATALOG["aura-helios-en"]["gender"] == "male"


def test_deepgram_cost_estimation():
    """Verify cost calculation matches $0.015 per 1,000 characters."""
    engine = DeepgramVoiceEngine(api_key="mock_key")
    cost_1k = engine.estimate_cost(1000)
    assert cost_1k == 0.015
    cost_5k = engine.estimate_cost(5000)
    assert cost_5k == 0.075


def test_deepgram_availability_check(monkeypatch):
    """Verify is_available responds correctly to API key presence."""
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    e1 = DeepgramVoiceEngine(api_key="")
    assert not e1.is_available

    e2 = DeepgramVoiceEngine(api_key="valid_test_key_123456789")
    assert e2.is_available


def test_deepgram_empty_script_validation():
    """Verify synthesis raises ValueError on empty or whitespace script."""
    engine = DeepgramVoiceEngine(api_key="dummy_key")
    with pytest.raises(ValueError, match="Script text cannot be empty"):
        engine.synthesize("   ")


def test_deepgram_srt_generation():
    """Verify SRT subtitle generation matches formatting standards."""
    text = "Stanislav Petrov averted nuclear war. The siren echoed through the command bunker."
    srt = DeepgramVoiceEngine.generate_srt_subtitles(text, total_duration_seconds=5.0)

    assert "1\n" in srt
    assert "-->" in srt
    assert "00:00:00,000" in srt
    assert "Petrov" in srt


def test_deepgram_synthesize_mocked_success(tmp_path):
    """Test successful synthesis using mocked HTTP response."""
    engine = DeepgramVoiceEngine(api_key="test_api_key_123456789", output_dir=tmp_path)

    dummy_audio_bytes = b"ID3" + b"\x00" * 4000  # Fake MP3 bytes

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = dummy_audio_bytes

    with patch("httpx.Client.post", return_value=mock_resp), \
         patch.object(engine, "_probe_audio_duration", return_value=3.2):
        result = engine.synthesize(
            text="The nuclear alarm sounded in Moscow.",
            voice="aura-helios-en",
            speed=1.0,
            generate_subtitles=True,
        )

        assert isinstance(result, VoiceSynthesisResult)
        assert result.audio_path.exists()
        assert result.filesize_bytes == len(dummy_audio_bytes)
        assert result.duration_seconds == 3.2
        assert result.voice_used == "aura-helios-en"
        assert result.is_commercial_licensed is True
        assert result.subtitles_path is not None
        assert result.subtitles_path.exists()


def test_deepgram_retry_on_429(tmp_path):
    """Verify retry logic handles 429 backoff."""
    engine = DeepgramVoiceEngine(api_key="test_api_key_123456789", output_dir=tmp_path)

    mock_resp_429 = MagicMock()
    mock_resp_429.status_code = 429

    mock_resp_200 = MagicMock()
    mock_resp_200.status_code = 200
    mock_resp_200.content = b"ID3" + b"\x00" * 1000

    responses = [mock_resp_429, mock_resp_200]

    with patch("httpx.Client.post", side_effect=responses), \
         patch("time.sleep", return_value=None), \
         patch.object(engine, "_probe_audio_duration", return_value=2.0):
        result = engine.synthesize("Retry test script.")
        assert result.filesize_bytes == 1003


def test_audio_engine_procedural_soundbed(tmp_path):
    """Verify procedural soundbed generation produces valid WAV audio."""
    engine = DarkFactoryAudioEngine(output_dir=tmp_path, sample_rate=22050)

    res = engine.generate_procedural_soundbed(
        duration_seconds=1.5,
        profile_name="cold_war_espionage",
    )

    assert isinstance(res, SoundtrackResult)
    assert res.audio_path.exists()
    assert res.filesize_bytes > 10_000
    assert res.sample_rate == 22050
    assert res.profile_used == "cold_war_espionage"


def test_audio_engine_acoustic_profiles():
    """Verify all defined acoustic profiles have required sound architecture keys."""
    for p in ACOUSTIC_PROFILES.values():
        assert "base_freq_hz" in p
        assert "overtone_freq_hz" in p
        assert "lfo_rate_hz" in p
        assert "tick_bpm" in p
        assert "description" in p


def test_audio_engine_mixing_mocked(tmp_path):
    """Verify mix_voice_and_soundtrack executes FFmpeg correctly."""
    engine = DarkFactoryAudioEngine(output_dir=tmp_path)

    v_file = tmp_path / "voice.mp3"
    m_file = tmp_path / "music.wav"
    out_file = tmp_path / "final_mix.mp3"

    v_file.write_bytes(b"dummy voice")
    m_file.write_bytes(b"dummy music")

    def mock_subprocess_run(cmd, **kwargs):
        # Emulate ffmpeg creating output
        out_file.write_bytes(b"mastered mix audio")
        mock_res = MagicMock()
        mock_res.returncode = 0
        return mock_res

    with patch("subprocess.run", side_effect=mock_subprocess_run):
        mixed = engine.mix_voice_and_soundtrack(
            voice_path=v_file,
            soundtrack_path=m_file,
            output_path=out_file,
            ducking=True,
        )
        assert mixed.exists()
        assert mixed.stat().st_size > 0


def test_audio_engine_3stem_mixing_mocked(tmp_path):
    """Verify mix_multitrack_documentary mixes voice, music and foley correctly."""
    engine = DarkFactoryAudioEngine(output_dir=tmp_path)

    v_file = tmp_path / "voice.mp3"
    m_file = tmp_path / "music.flac"
    f_file = tmp_path / "foley.wav"
    out_file = tmp_path / "final_3stem_mix.mp3"

    v_file.write_bytes(b"dummy voice")
    m_file.write_bytes(b"dummy music")
    f_file.write_bytes(b"dummy foley")

    def mock_subprocess_run(cmd, **kwargs):
        out_file.write_bytes(b"mastered 3-stem mix audio")
        mock_res = MagicMock()
        mock_res.returncode = 0
        return mock_res

    with patch("subprocess.run", side_effect=mock_subprocess_run):
        mixed = engine.mix_multitrack_documentary(
            voice_path=v_file,
            soundtrack_path=m_file,
            foley_path=f_file,
            output_path=out_file,
            ducking=True,
        )
        assert mixed.exists()
        assert mixed.stat().st_size > 0


class TestRunPipelineCharacterization:
    """IMP-0025 slice 4: locks generate_pilot_audio.run_pipeline behavior
    (dry-run counters, narrator-lock preference mapping, tier fallbacks)
    before decomposition. All filesystem state lives under tmp_path via
    monkeypatched module globals."""

    def _pilot_env(self, tmp_path, monkeypatch, scenes):
        from src import generate_pilot_audio as gpa

        scripts = tmp_path / "scripts"
        audio = tmp_path / "audio"
        subs = tmp_path / "subs"
        models = tmp_path / "models"
        for directory in (scripts, audio, subs, models):
            directory.mkdir(parents=True, exist_ok=True)
        script = scripts / "pilot_soviet_glitch.json"
        script.write_text(
            json.dumps(
                {
                    "project_id": "pilot_soviet_glitch",
                    "title": "T",
                    "scenes": scenes,
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(gpa, "SCRIPT_FILE", script)
        monkeypatch.setattr(gpa, "SCRIPTS_DIR", scripts)
        monkeypatch.setattr(gpa, "AUDIO_DIR", audio)
        monkeypatch.setattr(gpa, "SUBS_DIR", subs)
        monkeypatch.setattr(gpa, "MODEL_DIR", models)
        return gpa, audio

    def test_dry_run_exact_durations_and_outputs(self, tmp_path, monkeypatch):
        gpa, audio = self._pilot_env(
            tmp_path,
            monkeypatch,
            [
                {"scene_id": 1, "audio_text": "First line.", "estimated_duration_sec": 2.5},
                {"scene_id": 2, "audio_text": "Second line.", "estimated_duration_sec": 3.5},
            ],
        )

        result = gpa.run_pipeline(dry_run=True)

        assert result["durations"] == [2.5, 3.5]
        assert result["voice"] == "cosyvoice_instruct"
        assert (audio / "scene_1.mp3").stat().st_size > 1000
        assert (audio / "scene_2.mp3").stat().st_size > 1000
        assert Path(result["srt"]).is_file()
        assert "First line." in Path(result["srt"]).read_text(encoding="utf-8")

    def test_teaser_limits_scenes_and_kokoro_preference_keeps_voice(
        self, tmp_path, monkeypatch
    ):
        scenes = [
            {"scene_id": i, "audio_text": f"Line {i}.", "estimated_duration_sec": 1.0}
            for i in range(1, 6)
        ]
        gpa, _audio = self._pilot_env(tmp_path, monkeypatch, scenes)

        result = gpa.run_pipeline(
            voice="bm_lewis", dry_run=True, teaser=True, preferred_engine="kokoro"
        )

        assert result["durations"] == [1.0, 1.0, 1.0]
        assert result["voice"] == "bm_lewis"

    def test_locked_cosyvoice_failure_aborts_pipeline(self, tmp_path, monkeypatch):
        fake_bot = types.ModuleType("src.factory.runninghub_bot")

        def _rpa_down(**kwargs):
            raise RuntimeError("rpa down")

        fake_bot.run_narration_bot = _rpa_down
        monkeypatch.setitem(sys.modules, "src.factory.runninghub_bot", fake_bot)
        gpa, _audio = self._pilot_env(
            tmp_path,
            monkeypatch,
            [{"scene_id": 1, "audio_text": "Line.", "estimated_duration_sec": 2.0}],
        )

        with pytest.raises(RuntimeError, match="LOCKED NARRATOR FAILURE"):
            gpa.run_pipeline(dry_run=False, preferred_engine="cosyvoice")

    def test_kokoro_tier2_real_synthesis_with_fake_onnx(self, tmp_path, monkeypatch):
        fake_module = types.ModuleType("kokoro_onnx")

        class _FakeKokoro:
            def __init__(self, *args) -> None:
                pass

            def create(self, text, voice=None, speed=1.0, lang="en-us"):
                t = np.linspace(0, 0.5, 12000, endpoint=False, dtype=np.float32)
                return (np.sin(2 * np.pi * 220 * t) * 0.3).astype(np.float32), 24000

        fake_module.Kokoro = _FakeKokoro
        monkeypatch.setitem(sys.modules, "kokoro_onnx", fake_module)
        gpa, audio = self._pilot_env(
            tmp_path,
            monkeypatch,
            [{"scene_id": 1, "audio_text": "Line.", "estimated_duration_sec": 2.0}],
        )
        models = tmp_path / "models"
        (models / "kokoro-v0_19.onnx").write_bytes(b"x")
        (models / "voices.bin").write_bytes(b"x")

        result = gpa.run_pipeline(
            voice="bm_george", dry_run=False, preferred_engine="kokoro"
        )

        assert result["voice"] == "bm_george"
        assert len(result["durations"]) == 1
        assert result["durations"][0] > 0
        assert (audio / "scene_1.mp3").is_file()

    def test_cosyvoice_tier1_success_with_fake_bot(self, tmp_path, monkeypatch):
        wav_path = tmp_path / "cosy_out.wav"
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            t = np.linspace(0, 2.0, 16000, endpoint=False, dtype=np.float32)
            sine = (np.sin(2 * np.pi * 220 * t) * 12000).astype(np.int16)
            wf.writeframes(sine.tobytes())

        fake_bot = types.ModuleType("src.factory.runninghub_bot")
        fake_bot.run_narration_bot = lambda **kwargs: {
            "saved_files": [str(wav_path)]
        }
        monkeypatch.setitem(sys.modules, "src.factory.runninghub_bot", fake_bot)

        async def _fake_edge(text, output_mp3, voice="en-GB-RyanNeural"):
            output_mp3.write_bytes(b"x" * 2000)
            return b"x" * 2000

        gpa, audio = self._pilot_env(
            tmp_path,
            monkeypatch,
            [{"scene_id": 1, "audio_text": "Line.", "estimated_duration_sec": 2.0}],
        )
        monkeypatch.setattr(gpa, "generate_scene_edge_fallback", _fake_edge)

        result = gpa.run_pipeline(dry_run=False, preferred_engine="cosyvoice")

        assert result["voice"] == "cosyvoice_instruct"
        assert len(result["durations"]) == 1
        assert result["durations"][0] > 0
        assert (audio / "scene_1.mp3").is_file()
        assert Path(result["mp3"]).is_file()
