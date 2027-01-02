"""Wiring do Code Video Generator no orquestrador e no render final (IMP-0037)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


def _capture(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> list[tuple[str, list[str]]]:
    import run_pilot_pipeline

    calls: list[tuple[str, list[str]]] = []

    def _fake_run_script(script: str, dry_run: bool = False, extra_args: list | None = None) -> bool:
        calls.append((script, list(extra_args or [])))
        return True

    monkeypatch.setattr(run_pilot_pipeline, "run_script", _fake_run_script)
    monkeypatch.setattr(sys, "argv", ["run_pilot_pipeline.py", *argv])
    run_pilot_pipeline.main()
    return calls


def test_visual_phase_uses_code_generator_under_zero_quota(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(
        monkeypatch,
        [
            "--phase",
            "visual",
            "--shotlist",
            "data/scripts/ep001.json",
            "--production-mix",
            "zero_quota",
        ],
    )
    names = [name for name, _ in calls]
    assert "generate_code_videos.py" in names
    assert "google_flow_bot.py" not in names  # quota premium removido
    assert "auth_gate.py" not in names

    code_args = next(args for name, args in calls if name == "generate_code_videos.py")
    assert "--script" in code_args
    assert code_args[code_args.index("--script") + 1] == "data/scripts/ep001.json"
    assert "--profile" in code_args and "draft" in code_args
    assert "--all" in code_args


def test_code_video_step_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(
        monkeypatch,
        ["--step", "code-video", "--shotlist", "data/scripts/ep001.json"],
    )
    assert [name for name, _ in calls] == ["generate_code_videos.py"]
    assert "--all" in calls[0][1]


def test_teaser_propagates_teaser_not_all(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture(
        monkeypatch,
        [
            "--phase",
            "visual",
            "--teaser",
            "--shotlist",
            "data/scripts/ep001.json",
            "--production-mix",
            "zero_quota",
        ],
    )
    code_args = next(args for name, args in calls if name == "generate_code_videos.py")
    assert "--teaser" in code_args
    assert "--all" not in code_args


def test_render_prefers_code_video_clip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src import render_pilot_video as render

    code_clip = tmp_path / "code_scene_03.mp4"
    code_clip.write_bytes(b"CODE")
    broll = tmp_path / "broll"
    broll.mkdir()
    (broll / "scene_3.mp4").write_bytes(b"LEGACY")

    captured: dict[str, object] = {}

    def fake_single_clip(**kwargs: object) -> bool:
        captured["candidates"] = kwargs.get("clip_candidates")
        return True

    monkeypatch.setattr(render, "BROLL_DIR", broll)
    monkeypatch.setattr(render, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setattr(render, "render_single_clip", fake_single_clip)

    ok = render.render_scene_video(
        ffmpeg_bin="ffmpeg",
        scene_id="scene_03",
        duration=10.0,
        output_mp4=tmp_path / "out" / "scene.mp4",
        code_video_clip=code_clip,
    )
    assert ok is True
    candidates = captured["candidates"]
    assert isinstance(candidates, list)
    assert candidates[0] == code_clip
    # O clipe legado não é usado como par A/B quando o code-video existe.
    assert all("scene_3.mp4" not in str(c) for c in candidates)


def test_get_shot_candidates_normalizes_scene_ids(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src import render_pilot_video as render

    monkeypatch.setattr(render, "BROLL_DIR", tmp_path)
    a_candidates, _b = render.get_shot_candidates("scene_01")
    # O mismatch histórico scene_1 vs scene_01 precisa estar coberto.
    assert tmp_path / "scene_1.mp4" in a_candidates
    assert tmp_path / "scene_01.mp4" in a_candidates
