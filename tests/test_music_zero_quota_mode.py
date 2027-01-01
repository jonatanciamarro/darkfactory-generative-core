"""TDD fatia 4 - zero-quota music must not consume Flow quota (ADR-027)."""

from __future__ import annotations

from src.music_flow_bot import GoogleFlowMusicBot


def test_music_flow_bot_procedural_mode_generates_local_ost(tmp_path):
    bot = GoogleFlowMusicBot(session_dir=tmp_path / "session")
    out_file = tmp_path / "ost.wav"
    out = bot.generate_ost(output_path=out_file, mode="procedural", duration=1.0)
    assert out == out_file
    assert out_file.exists()
    assert out_file.stat().st_size > 1000
