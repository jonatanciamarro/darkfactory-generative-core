"""Unit tests for the pilot pipeline recovery checkpoints (IMP-0015)."""

from __future__ import annotations

import json
from pathlib import Path

from src.pipeline_checkpoints import PipelineCheckpointStore


def test_store_persists_completion_across_instances(tmp_path: Path) -> None:
    path = tmp_path / "checkpoints.json"
    sig = PipelineCheckpointStore.signature("render_pilot_video.py", ["--teaser"])

    store = PipelineCheckpointStore(path)
    assert store.is_completed("render_pilot_video.py", sig) is False
    store.mark_completed("render_pilot_video.py", sig, duration_sec=12.5)

    reloaded = PipelineCheckpointStore(path)
    assert reloaded.is_completed("render_pilot_video.py", sig) is True
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["steps"]["render_pilot_video.py"]["duration_sec"] == 12.5


def test_signature_is_stable_and_input_sensitive() -> None:
    base = PipelineCheckpointStore.signature("a.py", ["--x", "1"])
    assert base == PipelineCheckpointStore.signature("a.py", ["--x", "1"])
    assert base != PipelineCheckpointStore.signature("a.py", ["--x", "2"])
    assert base != PipelineCheckpointStore.signature("a.py", ["--x", "1"], dry_run=True)
    assert base != PipelineCheckpointStore.signature("b.py", ["--x", "1"])


def test_failed_step_is_not_completed(tmp_path: Path) -> None:
    store = PipelineCheckpointStore(tmp_path / "checkpoints.json")
    sig = PipelineCheckpointStore.signature("google_flow_bot.py")
    store.mark_failed("google_flow_bot.py", sig, error="network timeout")
    assert store.is_completed("google_flow_bot.py", sig) is False


def test_mismatched_signature_requires_rerun(tmp_path: Path) -> None:
    store = PipelineCheckpointStore(tmp_path / "checkpoints.json")
    store.mark_completed(
        "tts.py", PipelineCheckpointStore.signature("tts.py", ["--engine", "kokoro"])
    )
    assert (
        store.is_completed(
            "tts.py",
            PipelineCheckpointStore.signature("tts.py", ["--engine", "cosyvoice"]),
        )
        is False
    )


def test_corrupted_checkpoint_file_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "checkpoints.json"
    path.write_text("{not valid json", encoding="utf-8")
    store = PipelineCheckpointStore(path)
    assert store.completed_steps() == []
    store.mark_completed("step.py", "sig")
    assert PipelineCheckpointStore(path).is_completed("step.py", "sig") is True


def test_reset_clears_all_checkpoints(tmp_path: Path) -> None:
    path = tmp_path / "checkpoints.json"
    store = PipelineCheckpointStore(path)
    store.mark_completed("step.py", "sig")
    store.reset()
    assert store.completed_steps() == []
    assert PipelineCheckpointStore(path).completed_steps() == []


def test_orchestrator_resume_skips_completed_steps(tmp_path, monkeypatch) -> None:
    """--resume must skip completed steps; plain runs and --fresh must execute them."""
    import sys

    import run_pilot_pipeline

    checkpoint_path = tmp_path / "checkpoints.json"
    monkeypatch.setattr(run_pilot_pipeline, "CHECKPOINT_PATH", checkpoint_path)
    calls: list[str] = []

    def _fake_run_script(
        script: str, dry_run: bool = False, extra_args: list | None = None
    ) -> bool:
        calls.append(script)
        return True

    monkeypatch.setattr(run_pilot_pipeline, "run_script", _fake_run_script)
    signature = PipelineCheckpointStore.signature(
        "generate_pilot_audio.py", ["--engine", "kokoro"]
    )
    PipelineCheckpointStore(checkpoint_path).mark_completed(
        "generate_pilot_audio.py", signature
    )

    monkeypatch.setattr(
        sys, "argv", ["run_pilot_pipeline.py", "--step", "tts-local", "--resume"]
    )
    run_pilot_pipeline.main()
    assert calls == [], "completed step must be skipped under --resume"

    monkeypatch.setattr(sys, "argv", ["run_pilot_pipeline.py", "--step", "tts-local"])
    run_pilot_pipeline.main()
    assert calls == ["generate_pilot_audio.py"], "plain run must re-execute the step"

    calls.clear()
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_pilot_pipeline.py", "--step", "tts-local", "--resume", "--fresh"],
    )
    run_pilot_pipeline.main()
    assert calls == ["generate_pilot_audio.py"], (
        "--fresh must clear checkpoints before resuming"
    )
