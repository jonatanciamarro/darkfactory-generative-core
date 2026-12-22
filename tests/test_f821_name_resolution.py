"""Regression tests for latent ``F821`` undefined names (IMP-0017).

Each test exercises the real code path that would raise ``NameError`` today, so
the fix is proven behaviorally instead of by static inspection alone.
"""

from __future__ import annotations

import json
import logging
import sys
import types
from pathlib import Path

import pytest


def test_audio_duration_probe_warns_and_returns_zero_on_ffmpeg_failure(
    monkeypatch, caplog
):
    """A failed FFmpeg probe must log a warning and return 0.0 (no NameError)."""
    from src import generate_pilot_audio as gpa

    class _FailedProcess:
        returncode = 1
        stdout = ""
        stderr = "boom: invalid data"

    monkeypatch.setattr(gpa, "get_ffmpeg_bin", lambda: "ffmpeg")
    monkeypatch.setattr(gpa.subprocess, "run", lambda *args, **kwargs: _FailedProcess())

    with caplog.at_level(logging.WARNING):
        duration = gpa.get_audio_duration_probe(Path("missing.wav"))

    assert duration == 0.0
    assert any("probe failed" in record.message.lower() for record in caplog.records)


def test_minimax_h3_quarantine_report_is_valid_json(tmp_path, monkeypatch):
    """The quarantine path must serialize a valid JSON report before raising."""
    from src.video import minimax_h3_engine as h3

    fake_runninghub = types.ModuleType("src.factory.runninghub_bot")
    fake_runninghub.CONTA_MINIMAX_H3_CONFIG = {"workflow_id": "test-workflow"}

    def _rpa_down(**kwargs):
        raise RuntimeError("RPA down")

    fake_runninghub.run_minimax_h3_video_bot = _rpa_down
    monkeypatch.setitem(sys.modules, "src.factory.runninghub_bot", fake_runninghub)
    monkeypatch.setattr(h3, "BASE_DIR", tmp_path)

    engine = h3.MiniMaxH3VideoEngine(output_dir=tmp_path / "out")

    with pytest.raises(RuntimeError, match="CRITICAL"):
        engine.generate_video(
            prompt="radar glitch", duration_sec=1.0, allow_procedural_fallback=False
        )

    reports = list(
        (tmp_path / "data" / "quarantine").glob(
            "minimax_h3_fail_*/quarantine_report.json"
        )
    )
    assert reports, "quarantine report must be written before raising"
    payload = json.loads(reports[0].read_text(encoding="utf-8"))
    assert payload["prompt"] == "radar glitch"
    assert "RPA down" in payload["error"]
