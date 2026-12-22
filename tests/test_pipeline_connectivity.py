"""Behavioral tests for DarkFactory pipeline connectivity (IMP-0016 Block D / ADR-024).

These replace the previous ``inspect.getsource`` assertions: each contract is now
verified through observable behavior (captured commands, resolved paths, exit
codes and dry-run side effects) instead of implementation source text.

Covered contracts:
1. Booster CLI forwards ``--topic`` to the algorithm package.
2. Orchestrator wires ``--video``/``--title`` for youtube_publisher.
3. Orchestrator passes ``--engine kokoro`` for local TTS.
4. Cross-platform venv interpreter resolution with ``sys.executable`` fallback.
5. ``render_pilot_video`` exits non-zero when assembly fails.
6. Screenplay resolution prefers the Nolan manifest.
7. ``music_flow_bot`` takes ffmpeg from the standard facade.
8. Motion pipeline dry-run skips heavy renders.
9. Dashboard CORS is restricted to local origins and configurable via env.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _write_script(
    path: Path, scenes: list[dict] | None = None, title: str = "test"
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"title": title, "scenes": scenes or []}), encoding="utf-8"
    )
    return path


def test_youtube_algorithm_booster_cli_accepts_topic(monkeypatch):
    """``--topic`` must flow into the algorithm package as the English title."""
    from src import youtube_algorithm_booster as booster_mod

    captured: dict = {}
    monkeypatch.setattr(
        sys, "argv", ["youtube_algorithm_booster.py", "--topic", "O Incidente de X"]
    )
    monkeypatch.setattr(
        booster_mod.YouTubeAlgorithmBooster,
        "build_complete_algorithm_package",
        lambda self, **kwargs: captured.update(kwargs) or {"ok": True},
    )

    booster_mod.main()

    assert captured["english_title"] == "O Incidente de X"


def _capture_orchestrator(monkeypatch, argv: list[str]) -> list[tuple[str, list[str]]]:
    import run_pilot_pipeline

    calls: list[tuple[str, list[str]]] = []

    def _fake_run_script(
        script: str, dry_run: bool = False, extra_args: list | None = None
    ) -> bool:
        calls.append((script, list(extra_args or [])))
        return True

    monkeypatch.setattr(run_pilot_pipeline, "run_script", _fake_run_script)
    monkeypatch.setattr(sys, "argv", ["run_pilot_pipeline.py", *argv])
    run_pilot_pipeline.main()
    return calls


def test_youtube_publisher_args_wired_in_orchestrator(monkeypatch):
    """The publish step must receive ``--video`` and ``--title`` (topic wins)."""
    calls = _capture_orchestrator(
        monkeypatch, ["--step", "publish", "--topic", "Tema X"]
    )

    assert calls and calls[0][0] == "youtube_publisher.py"
    extra = calls[0][1]
    assert "--video" in extra
    assert extra[extra.index("--title") + 1] == "Tema X"


def test_orchestrator_passes_kokoro_on_local_tts(monkeypatch):
    """Local TTS must run the Kokoro engine."""
    calls = _capture_orchestrator(monkeypatch, ["--step", "tts-local"])

    assert calls and calls[0][0] == "generate_pilot_audio.py"
    assert calls[0][1][:2] == ["--engine", "kokoro"]


def test_orchestrator_resolves_venv_python(tmp_path):
    """Interpreter resolution must support both venv layouts and fall back safely."""
    import run_pilot_pipeline

    resolve = getattr(run_pilot_pipeline, "_resolve_python_executable")

    win_root = tmp_path / "win"
    win_py = win_root / "venv" / "Scripts" / "python.exe"
    win_py.parent.mkdir(parents=True)
    win_py.write_text("", encoding="utf-8")
    assert Path(resolve(win_root)).resolve() == win_py.resolve()

    posix_root = tmp_path / "posix"
    posix_py = posix_root / ".venv" / "bin" / "python"
    posix_py.parent.mkdir(parents=True)
    posix_py.write_text("", encoding="utf-8")
    assert Path(resolve(posix_root)).resolve() == posix_py.resolve()

    empty_root = tmp_path / "empty"
    empty_root.mkdir()
    assert Path(resolve(empty_root)).resolve() == Path(sys.executable).resolve()

    assert Path(run_pilot_pipeline.PYTHON_EXE).is_file()


def test_render_pilot_video_exits_nonzero_on_assembly_failure(tmp_path, monkeypatch):
    """A failed final assembly must terminate with exit code 1, never silently."""
    from src import render_pilot_video as render

    scripts = tmp_path / "scripts"
    _write_script(scripts / "nolan_soviet_glitch.json", scenes=[{"scene_id": 1}])

    monkeypatch.setattr(render, "SCRIPTS_DIR", scripts)
    monkeypatch.setattr(render, "BROLL_DIR", tmp_path / "broll")
    monkeypatch.setattr(render, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setattr(render, "LUTS_DIR", tmp_path / "luts")
    monkeypatch.setattr(render, "MASTERED_DIR", tmp_path / "mastered")
    monkeypatch.setattr(render, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(render, "SUBS_DIR", tmp_path / "subs")
    monkeypatch.setattr(render, "get_ffmpeg_binary", lambda: "ffmpeg")
    monkeypatch.setattr(render, "ensure_cinematic_lut", lambda: None)
    monkeypatch.setattr(render, "render_scene_video", lambda **kwargs: True)
    monkeypatch.setattr(render, "assemble_final_video", lambda **kwargs: False)
    monkeypatch.setattr(sys, "argv", ["render_pilot_video.py"])

    with pytest.raises(SystemExit) as exc_info:
        render.main()

    assert exc_info.value.code == 1


def test_screenplay_manifest_resolution_prefers_nolan_json(tmp_path, monkeypatch):
    """Both resolvers must prefer the Nolan manifest over the legacy pilot one."""
    from src import generate_motion_assets as motion
    from src import render_pilot_video as render

    scripts = tmp_path / "scripts"
    nolan = _write_script(scripts / "nolan_soviet_glitch.json")
    pilot = _write_script(scripts / "pilot_soviet_glitch.json")

    monkeypatch.setattr(motion, "SCRIPTS_DIR", scripts)
    monkeypatch.setattr(render, "SCRIPTS_DIR", scripts)

    assert motion.resolve_script_path() == nolan
    assert render.resolve_script_path() == nolan

    nolan.unlink()
    assert motion.resolve_script_path() == pilot
    assert render.resolve_script_path() == pilot

    pilot.unlink()
    with pytest.raises(FileNotFoundError):
        motion.resolve_script_path()


def test_music_flow_bot_uses_clean_ffmpeg_facade(tmp_path, monkeypatch):
    """The bot must take ffmpeg from the shared facade, not a hardcoded path."""
    from src import music_flow_bot

    monkeypatch.setattr(music_flow_bot, "get_ffmpeg_binary", lambda: "/clean/ffmpeg")

    bot = music_flow_bot.GoogleFlowMusicBot(session_dir=tmp_path / "session")

    assert bot.ffmpeg_bin == "/clean/ffmpeg"


def test_generate_motion_assets_dry_run_flag_wired(tmp_path, monkeypatch):
    """Dry-run must count simulated assets without invoking heavy renderers."""
    from src import generate_motion_assets as motion

    script = _write_script(
        tmp_path / "script.json",
        scenes=[
            {
                "scene_id": 1,
                "visual_style_type": "TACTICAL_MAP_MOTION",
                "overlay_recipe": ["hud"],
                "estimated_duration_sec": 5,
            },
            {
                "scene_id": 2,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 5,
            },
        ],
    )

    def _boom(*args, **kwargs):
        raise AssertionError("heavy renderer must not run during dry-run")

    for name in (
        "generate_tactical_map_for_scene",
        "generate_hyperframes_clip_for_scene",
        "generate_4k_archival_photo_for_scene",
    ):
        if hasattr(motion.MotionAssetPipeline, name):
            monkeypatch.setattr(motion.MotionAssetPipeline, name, _boom)
    monkeypatch.setattr(motion, "MAPS_DIR", tmp_path / "maps")

    pipeline = motion.MotionAssetPipeline(
        output_dir=tmp_path / "out",
        broll_dir=tmp_path / "broll",
        dry_run=True,
        enable_cinetic=False,
        enable_argon=False,
    )
    result = pipeline.process_all_scenes(script)

    assert result["scenes_processed"] == 2
    assert result["maps_rendered"] == 1
    assert result["overlays_rendered"] == 1
    assert result["cinetic_rendered"] == 0
    assert list((tmp_path / "broll").glob("*.mp4")) == []


def test_dashboard_cors_restricted_to_local_origins():
    """CORS must never combine wildcard origins with credentials."""
    import src.dashboard.app as app_module

    cors = [
        m
        for m in app_module.app.user_middleware
        if getattr(m, "cls", None).__name__ == "CORSMiddleware"
    ]
    assert cors, "dashboard must configure CORSMiddleware"
    options = cors[0].kwargs
    assert "*" not in options.get("allow_origins", [])
    assert "http://localhost:8502" in options["allow_origins"]
    assert "http://127.0.0.1:8502" in options["allow_origins"]


def test_dashboard_cors_origins_configurable(monkeypatch):
    """DASHBOARD_ALLOWED_ORIGINS must override the local defaults (CSV)."""
    import src.dashboard.app as app_module

    monkeypatch.delenv("DASHBOARD_ALLOWED_ORIGINS", raising=False)
    assert app_module._allowed_origins() == [
        "http://localhost:8502",
        "http://127.0.0.1:8502",
    ]

    monkeypatch.setenv(
        "DASHBOARD_ALLOWED_ORIGINS", "http://a.example, http://b.example"
    )
    assert app_module._allowed_origins() == ["http://a.example", "http://b.example"]
