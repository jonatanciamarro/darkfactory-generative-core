"""Scene audio: narration dispatch, duration planning, mix graph and mux (IMP-0037)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from src.video import code_video_audio as cva
from src.video.code_video_audio import (
    build_mux_command,
    build_scene_mix_command,
    generate_bed_and_mix,
    plan_scene_duration,
    synthesize_narration,
)


def test_plan_duration_keeps_scene_when_narration_fits() -> None:
    assert plan_scene_duration(15.0, 8.0) == 15.0


def test_plan_duration_extends_for_long_narration_with_tail() -> None:
    # 16.4s de fala + 0.8s de cauda > 15s do roteiro.
    assert plan_scene_duration(15.0, 16.4) == pytest.approx(17.2)


def test_plan_duration_without_narration_uses_scene() -> None:
    assert plan_scene_duration(12.0, 0.0) == 12.0


def test_synthesize_kokoro_default_writes_wav(tmp_path: Path) -> None:
    def fake_kokoro(text: str, out_path: Path, voice: str) -> float:
        assert "reato" in text
        assert voice == "pf_dora"
        out_path.write_bytes(b"RIFFxxxxWAVE")
        return 4.25

    outcome = synthesize_narration(
        "O reator quatro falhou.",
        tmp_path,
        engine="kokoro",
        voice="pf_dora",
        language="pt-BR",
        kokoro_runner=fake_kokoro,
        edge_runner=lambda *a, **k: pytest.fail("edge não deveria ser chamado"),
    )
    assert outcome.engine_used == "kokoro"
    assert outcome.duration_sec == 4.25
    assert outcome.path is not None and outcome.path.exists()
    assert outcome.warnings == ()


def test_synthesize_falls_back_to_edge_when_kokoro_fails(tmp_path: Path) -> None:
    def broken_kokoro(text: str, out_path: Path, voice: str) -> float:
        raise RuntimeError("onnx ausente")

    def fake_edge(text: str, out_path: Path, voice: str) -> float:
        out_path.write_bytes(b"ID3")
        return 3.0

    outcome = synthesize_narration(
        "texto",
        tmp_path,
        engine="kokoro",
        kokoro_runner=broken_kokoro,
        edge_runner=fake_edge,
    )
    assert outcome.engine_used == "edge"
    assert outcome.duration_sec == 3.0
    assert outcome.warnings and "Kokoro" in outcome.warnings[0]


def test_synthesize_none_engine_skips(tmp_path: Path) -> None:
    outcome = synthesize_narration(
        "texto", tmp_path, engine="none", kokoro_runner=lambda *a: 1.0
    )
    assert outcome.path is None
    assert outcome.duration_sec == 0.0
    assert outcome.engine_used == "none"


def test_mix_command_has_ducking_and_loudnorm() -> None:
    cmd = build_scene_mix_command(
        "ffmpeg",
        duration=15.0,
        narration=Path("n.wav"),
        ost=Path("ost.wav"),
        foley=Path("foley.wav"),
        sub=Path("sub.wav"),
        out=Path("mix.wav"),
    )
    joined = " ".join(cmd)
    assert "sidechaincompress" in joined
    assert "loudnorm=I=-14" in joined
    assert "TP=-1" in joined
    assert "-t" in cmd and any("15.0" in token for token in cmd)
    assert str(Path("n.wav")) in cmd


def test_mix_command_without_narration_has_no_sidechain() -> None:
    cmd = build_scene_mix_command(
        "ffmpeg",
        duration=8.0,
        narration=None,
        ost=Path("ost.wav"),
        foley=Path("foley.wav"),
        sub=None,
        out=Path("mix.wav"),
    )
    joined = " ".join(cmd)
    assert "sidechaincompress" not in joined
    assert "loudnorm" in joined


def test_mux_command_maps_video_and_audio() -> None:
    cmd = build_mux_command(
        "ffmpeg",
        video=Path("v.mp4"),
        audio=Path("a.wav"),
        out=Path("scene.mp4"),
        duration=12.0,
    )
    assert "-c:v" in cmd and "copy" in cmd
    assert "aac" in cmd
    assert str(Path("v.mp4")) in cmd and str(Path("a.wav")) in cmd


def test_generate_bed_and_mix_uses_stems_and_runner(tmp_path: Path) -> None:
    narration = tmp_path / "narration.wav"
    narration.write_bytes(b"RIFF")
    captured: dict[str, list[str]] = {}

    def fake_stem(kind: str, path: Path, duration: float) -> None:
        path.write_bytes(b"STEM")

    def fake_runner(cmd: list[str]) -> SimpleNamespace:
        captured["cmd"] = cmd
        Path(cmd[cmd.index(str(tmp_path / "scene_mix.wav"))]).write_bytes(b"MIX")
        return SimpleNamespace(returncode=0, stderr="")

    result = generate_bed_and_mix(
        tmp_path,
        final_duration_sec=10.0,
        narration_path=narration,
        ffmpeg_bin="ffmpeg",
        stem_factory=fake_stem,
        command_runner=fake_runner,
    )
    assert result.final_duration_sec == 10.0
    assert Path(result.stems.ost_path).name == "ost.wav"
    assert Path(result.stems.sfx_path).name == "foley.wav"
    assert Path(result.stems.mix_path).name == "scene_mix.wav"
    assert "loudnorm" in " ".join(captured["cmd"])


def test_generate_bed_and_mix_raises_on_ffmpeg_failure(tmp_path: Path) -> None:
    def fake_stem(kind: str, path: Path, duration: float) -> None:
        path.write_bytes(b"x")

    def failing_runner(cmd: list[str]) -> SimpleNamespace:
        return SimpleNamespace(returncode=1, stderr="boom")

    with pytest.raises(cva.CodeVideoAudioError):
        generate_bed_and_mix(
            tmp_path,
            final_duration_sec=5.0,
            narration_path=None,
            ffmpeg_bin="ffmpeg",
            stem_factory=fake_stem,
            command_runner=failing_runner,
        )
