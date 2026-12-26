"""Estimativa pré-render + barra de progresso honesta para motion (IMP-0021).

Contratos em teste:
- Estimativa ANTES do loop, só com jobs reais (cache pulado não conta como trabalho).
- Percentual ponderado por unidades de trabalho (frames x pixels x custo-engine),
  nunca por contagem simples de cenas/jobs.
- Barra alimentada por frames reais renderizados; nenhum job chega a 100% antes
  do complete (faltam mux/mirror); percentual monotônico.
- ETA recalculado pelo throughput observado na execução, com faixa de incerteza;
  sem histórico a estimativa é rotulada UNCALIBRATED e a faixa é larga.
- Callbacks de frame das engines do Step 3.5 são opcionais (default None).
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from src.video.render_progress import (
    RenderProgressTracker,
    RenderTimingHistory,
    estimate_render,
    format_duration,
    format_estimate,
    format_progress_line,
    make_render_job,
    work_units_for,
)


def _job(
    job_id: str,
    engine: str,
    scene_id: int,
    frames: int,
    width: int = 1920,
    height: int = 1080,
):
    return make_render_job(
        job_id=job_id,
        engine=engine,
        scene_id=scene_id,
        duration_sec=frames / 30.0,
        fps=30,
        width=width,
        height=height,
    )


class _FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


# --------------------------------------------------------------------- estimativa


def test_estimate_uncalibrated_has_wide_range_and_is_labelled():
    jobs = [
        _job("scene1:argon_documentary", "argon_documentary", 1, frames=300),
        _job("scene2:tactical_map", "tactical_map", 2, frames=120),
    ]
    est = estimate_render(jobs, history=None, skipped_cached_jobs=3)

    assert est.calibrated is False
    assert est.skipped_cached_jobs == 3
    assert est.total_work_units == pytest.approx(sum(j.work_units for j in jobs))
    assert est.expected_sec > 0
    assert est.low_sec == pytest.approx(est.expected_sec * 0.5)
    assert est.high_sec == pytest.approx(est.expected_sec * 2.5)
    assert est.breakdown["argon_documentary"].samples == 0
    assert est.breakdown["tactical_map"].work_units > 0

    text = format_estimate(est)
    assert "UNCALIBRATED" in text
    assert str(len(jobs)) in text


def test_estimate_calibrated_by_recorded_history_is_tighter():
    jobs = [_job("scene1:argon_documentary", "argon_documentary", 1, frames=100)]
    work = jobs[0].work_units

    history = RenderTimingHistory.__new__(RenderTimingHistory)
    history.path = None  # type: ignore[assignment]
    history._samples = [
        {"engine": "argon_documentary", "work_units": work, "elapsed_sec": 5.0},
        {"engine": "argon_documentary", "work_units": work, "elapsed_sec": 5.0},
        {"engine": "argon_documentary", "work_units": work, "elapsed_sec": 5.0},
    ]

    est = estimate_render(jobs, history=history)

    assert est.calibrated is True
    assert est.expected_sec == pytest.approx(5.0)
    assert est.low_sec == pytest.approx(3.5)
    assert est.high_sec == pytest.approx(7.0)
    assert "CALIBRATED" in format_estimate(est)


def test_work_units_scale_with_frames_pixels_and_engine_cost():
    small = work_units_for("tactical_map", frames=30, width=1920, height=1080)
    more_frames = work_units_for("tactical_map", frames=60, width=1920, height=1080)
    more_pixels = work_units_for("tactical_map", frames=30, width=3840, height=2160)
    argon = work_units_for("argon_documentary", frames=30, width=1920, height=1080)

    assert more_frames == pytest.approx(small * 2)
    assert more_pixels == pytest.approx(small * 4)
    assert argon > small  # Playwright screenshot/frame custa mais que vetor procedural


def test_history_tolerates_corrupt_file_and_persists_median_throughput(tmp_path: Path):
    corrupt = tmp_path / "history.json"
    corrupt.write_text("{not json", encoding="utf-8")
    history = RenderTimingHistory(corrupt)
    assert history.throughput("argon_documentary") == (None, 0)

    history.record("argon_documentary", work_units=100.0, elapsed_sec=10.0)  # 10/s
    history.record("argon_documentary", work_units=100.0, elapsed_sec=20.0)  # 5/s
    history.record("argon_documentary", work_units=100.0, elapsed_sec=5.0)  # 20/s

    rate, samples = RenderTimingHistory(corrupt).throughput("argon_documentary")
    assert samples == 3
    assert rate == pytest.approx(10.0)  # mediana, não média


def test_format_duration():
    assert format_duration(0) == "00:00"
    assert format_duration(65) == "01:05"
    assert format_duration(3661) == "1:01:01"
    assert format_duration(None) == "--:--"


# --------------------------------------------------------------------- tracker


def test_percent_is_weighted_by_work_not_job_count():
    small = _job("scene1:tactical_map", "tactical_map", 1, frames=10)
    big = _job("scene2:tactical_map", "tactical_map", 2, frames=90)
    clock = _FakeClock()
    tracker = RenderProgressTracker([small, big], clock=clock, emit_terminal=False)

    tracker.start_job(small.job_id)
    tracker.complete_job(small.job_id, elapsed_sec=1.0)

    snap = tracker.snapshot()
    # 10 vs 90 frames: completar o pequeno vale 10%, não 50%.
    assert snap.percent == pytest.approx(10.0)
    assert snap.jobs_completed == 1


def test_frame_progress_never_reaches_100_until_job_completes():
    job = _job("scene1:tactical_map", "tactical_map", 1, frames=100)
    tracker = RenderProgressTracker([job], clock=_FakeClock(), emit_terminal=False)

    tracker.start_job(job.job_id)
    tracker.advance_frames(job.job_id, frames_done=100)

    snap = tracker.snapshot()
    assert snap.percent < 100.0  # frames prontos, mas mux/mirror ainda pendentes
    assert snap.percent == pytest.approx(95.0)

    tracker.complete_job(job.job_id, elapsed_sec=2.0)
    assert tracker.snapshot().percent == pytest.approx(100.0)


def test_percent_is_monotonic_and_clamped():
    job = _job("scene1:tactical_map", "tactical_map", 1, frames=100)
    tracker = RenderProgressTracker([job], clock=_FakeClock(), emit_terminal=False)

    tracker.start_job(job.job_id)
    tracker.advance_frames(job.job_id, frames_done=50)
    peak = tracker.snapshot().percent
    tracker.advance_frames(job.job_id, frames_done=10)  # engine reiniciando contador
    assert tracker.snapshot().percent == pytest.approx(peak)
    tracker.advance_frames(job.job_id, frames_done=10_000)
    assert tracker.snapshot().percent <= 95.0


def test_eta_recalibrates_from_observed_throughput():
    job_a = _job("scene1:argon_documentary", "argon_documentary", 1, frames=100)
    job_b = _job("scene2:argon_documentary", "argon_documentary", 2, frames=100)
    clock = _FakeClock()
    tracker = RenderProgressTracker([job_a, job_b], clock=clock, emit_terminal=False)

    initial = tracker.snapshot()
    assert initial.eta_expected_sec is not None and initial.eta_expected_sec > 0

    tracker.start_job(job_a.job_id)
    clock.now += 10.0
    tracker.advance_frames(job_a.job_id, frames_done=100)
    tracker.complete_job(job_a.job_id)  # elapsed medido pelo relógio: 10s

    tracker.start_job(job_b.job_id)
    clock.now += 2.5  # metade dos frames em 2.5s => 2x mais rápido que o job A
    tracker.advance_frames(job_b.job_id, frames_done=50)

    snap = tracker.snapshot()
    assert snap.eta_expected_sec is not None
    assert snap.eta_low_sec is not None and snap.eta_high_sec is not None
    assert snap.eta_low_sec <= snap.eta_expected_sec <= snap.eta_high_sec
    # Restam ~105 work-units (50 frames + reserva mux) a 40/s observados ≈ 2.6s
    assert snap.eta_expected_sec == pytest.approx(2.625, abs=0.4)
    assert snap.eta_expected_sec < (initial.eta_expected_sec or 0) / 2


def test_snapshot_json_is_written_and_reflects_state(tmp_path: Path):
    job = _job("scene7:argon_documentary", "argon_documentary", 7, frames=60)
    snap_path = tmp_path / "render_progress.json"
    tracker = RenderProgressTracker(
        [job], clock=_FakeClock(), snapshot_path=snap_path, emit_terminal=False
    )

    tracker.start_job(job.job_id)
    tracker.advance_frames(job.job_id, frames_done=30)
    tracker.complete_job(job.job_id, elapsed_sec=3.0)

    data = json.loads(snap_path.read_text(encoding="utf-8"))
    assert data["percent"] == pytest.approx(100.0)
    assert data["status"] == "finished"
    assert data["jobs_completed"] == 1
    assert data["current_job_id"] is None


def test_terminal_line_shows_engine_scene_frames_and_eta_range():
    jobs = [
        _job("scene3:argon_documentary", "argon_documentary", 3, frames=90),
        _job("scene4:argon_documentary", "argon_documentary", 4, frames=90),
    ]
    tracker = RenderProgressTracker(jobs, clock=_FakeClock(), emit_terminal=False)
    tracker.start_job(jobs[0].job_id)
    tracker.advance_frames(jobs[0].job_id, frames_done=45)

    line = format_progress_line(tracker.snapshot())
    assert (
        "50.0%" not in line
    )  # job 1/2 pela metade ≠ 50% do trabalho total... frames iguais: ~23.8%
    assert "argon_documentary" in line
    assert "45/90" in line
    assert "ETA" in line


def test_terminal_stream_receives_bar_when_enabled():
    job = _job("scene1:tactical_map", "tactical_map", 1, frames=10)
    stream = io.StringIO()
    tracker = RenderProgressTracker(
        [job],
        clock=_FakeClock(),
        stream=stream,
        emit_terminal=True,
        min_emit_interval=0.0,
    )
    tracker.start_job(job.job_id)
    tracker.advance_frames(job.job_id, frames_done=5)
    tracker.complete_job(job.job_id, elapsed_sec=1.0)
    tracker.finish()

    out = stream.getvalue()
    assert "%" in out
    assert "100.0%" in out


def test_failed_job_does_not_block_finish_or_fake_completion():
    job_a = _job("scene1:tactical_map", "tactical_map", 1, frames=10)
    job_b = _job("scene2:tactical_map", "tactical_map", 2, frames=10)
    tracker = RenderProgressTracker(
        [job_a, job_b], clock=_FakeClock(), emit_terminal=False
    )

    tracker.start_job(job_a.job_id)
    tracker.fail_job(job_a.job_id, elapsed_sec=0.5, error="ffmpeg exploded")
    tracker.start_job(job_b.job_id)
    tracker.complete_job(job_b.job_id, elapsed_sec=1.0)

    snap = tracker.snapshot()
    assert snap.jobs_failed == 1
    assert snap.jobs_completed == 1
    assert snap.percent == pytest.approx(100.0)  # 100% do trabalho tentado
    assert snap.status == "finished"


# --------------------------------------------------------------------- engines: callback opcional


def test_hyperframes_engine_reports_real_frame_progress(tmp_path: Path):
    from src.video.hyperframes_engine import HyperFramesMotionEngine

    calls: list[tuple[int, int]] = []
    engine = HyperFramesMotionEngine(output_dir=tmp_path)
    result = engine.render_motion_clip(
        template="tactical_hud",
        title="FRAME TELEMETRY",
        subtitle="progress callback",
        output_path=tmp_path / "clip.mp4",
        duration_sec=1.0,
        width=320,
        height=180,
        fps=10,
        force_procedural=True,
        muted=True,
        on_frame=lambda done, total: calls.append((done, total)),
    )
    assert result.success is True
    assert calls, "engine deve reportar frames renderizados"
    assert calls[-1] == (10, 10)
    assert [done for done, _ in calls] == sorted(done for done, _ in calls)


def test_map_animator_reports_real_frame_progress(tmp_path: Path):
    from src.video.map_animator import MapAnimator, MapPin

    calls: list[tuple[int, int]] = []
    animator = MapAnimator(output_dir=tmp_path / "maps")
    res = animator.render_map_animation(
        title="PROGRESS MAP",
        pins=[MapPin(label="A", lat=55.0, lon=37.0, timestamp_sec=0.1)],
        duration_sec=1.0,
        width=320,
        height=180,
        fps=10,
        editorial_12fps=False,
        on_frame=lambda done, total: calls.append((done, total)),
    )
    assert res.success is True
    assert calls[-1] == (10, 10)


def test_cinetic_clip_reports_real_frame_progress(tmp_path: Path):
    import cv2
    import numpy as np

    from src.video.cinetic_episode_motion import (
        CineticEpisodeMotionEngine,
        CineticSceneConfig,
    )

    broll = tmp_path / "broll"
    broll.mkdir()
    img = np.full((1080, 1920, 3), 40, dtype=np.uint8)
    cv2.imwrite(str(broll / "scene_1.jpg"), img)

    calls: list[tuple[int, int]] = []
    engine = CineticEpisodeMotionEngine(
        broll_dir=broll, output_dir=tmp_path / "out", sfx_dir=tmp_path / "sfx", fps=10
    )
    cfg = CineticSceneConfig(
        scene_id=1,
        headline="FIVE MISSILES DETECTED",
        accent_word="MISSILES",
        duration_sec=1.0,
    )
    out = engine.render_scene_motion_clip(
        cfg,
        mirror_to_broll=False,
        on_frame=lambda done, total: calls.append((done, total)),
    )
    assert out.is_file()
    assert calls[-1] == (10, 10)


def test_netflix_clip_reports_real_frame_progress(tmp_path: Path):
    import cv2
    import numpy as np

    from src.video.netflix_investigative_motion import (
        DossierConfig,
        MotionArchetype,
        NetflixInvestigativeMotionEngine,
        NetflixInvestigativeSceneDTO,
    )

    broll = tmp_path / "broll"
    broll.mkdir()
    img = np.full((1080, 1920, 3), 50, dtype=np.uint8)
    cv2.imwrite(str(broll / "scene_1.jpg"), img)

    calls: list[tuple[int, int]] = []
    engine = NetflixInvestigativeMotionEngine(
        broll_dir=broll, output_dir=tmp_path / "out", sfx_dir=tmp_path / "sfx", fps=10
    )
    dto = NetflixInvestigativeSceneDTO(
        scene_id=1,
        archetype=MotionArchetype.TACTILE_CLASSIFIED_DOSSIER,
        duration_sec=1.0,
        output_mp4_path=str(tmp_path / "out" / "clip.mp4"),
        dossier_config=DossierConfig(
            case_number="CASE 1",
            stamp_headline="CONFIDENCIAL",
            pinned_photo_path=str(broll / "scene_1.jpg"),
        ),
        mirror_to_broll=False,
    )
    out = engine.render_scene_clip(
        dto, on_frame=lambda done, total: calls.append((done, total))
    )
    assert out.is_file()
    assert calls[-1] == (10, 10)


# --------------------------------------------------------------------- Step 3.5 wiring


def _write_script(path: Path, scenes: list[dict]) -> Path:
    path.write_text(json.dumps({"title": "T", "scenes": scenes}), encoding="utf-8")
    return path


def test_step35_plan_skips_cached_and_virtual_replacements(tmp_path: Path):
    from src.generate_motion_assets import MotionAssetPipeline

    broll = tmp_path / "broll"
    out = tmp_path / "motion"
    broll.mkdir(parents=True)
    out.mkdir(parents=True)
    (broll / "scene_2.mp4").write_bytes(b"x")  # cinético da cena 2 já existe
    (out / "argon_scene_2.mp4").write_bytes(b"x")  # argon da cena 2 já existe

    pipeline = MotionAssetPipeline(
        output_dir=out, broll_dir=broll, dry_run=False, force=False
    )
    scenes = [
        {
            "scene_id": 1,
            "visual_style_type": "TACTICAL_MAP_MOTION",
            "estimated_duration_sec": 4.0,
            "overlay_recipe": {"template": "tactical_hud"},
        },
        {
            "scene_id": 2,
            "visual_style_type": "HERO_AI_DUAL_SHOT",
            "estimated_duration_sec": 5.0,
        },
    ]
    jobs, skipped = pipeline.build_render_plan(scenes)
    ids = {j.job_id for j in jobs}

    assert "scene1:tactical_map" in ids
    assert "scene1:tactical_overlay" in ids
    assert "scene1:argon_documentary" in ids
    # Mapa planejado gera scene_1.mp4 em broll antes do bloco cinético: sem job duplicado.
    assert "scene1:netflix_investigative" not in ids
    assert "scene2:netflix_investigative" not in ids
    assert "scene2:argon_documentary" not in ids
    assert skipped >= 3


def test_step35_plan_exact_jobs_skipped_and_archival_not_virtual(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """IMP-0025 slice 3 characterization: exact plan order/counts.

    Pins that a primary map clip makes the Cinetic job virtual (skipped),
    while an archival still does NOT (it copies a .jpg, not the broll mp4).
    """
    import src.generate_motion_assets as gm
    from src.generate_motion_assets import MotionAssetPipeline

    maps_dir = tmp_path / "maps"
    images_dir = tmp_path / "images4k"
    maps_dir.mkdir()
    images_dir.mkdir()
    monkeypatch.setattr(gm, "MAPS_DIR", maps_dir)
    monkeypatch.setattr(gm, "IMAGES_4K_DIR", images_dir)
    broll = tmp_path / "broll"
    out = tmp_path / "motion"
    broll.mkdir(parents=True)
    out.mkdir(parents=True)

    pipeline = MotionAssetPipeline(
        output_dir=out, broll_dir=broll, dry_run=False, force=False
    )
    scenes = [
        {
            "scene_id": 1,
            "visual_style_type": "TACTICAL_MAP_MOTION",
            "estimated_duration_sec": 4.0,
            "overlay_recipe": {"template": "tactical_hud"},
        },
        {
            "scene_id": 2,
            "visual_style_type": "HERO_AI_DUAL_SHOT",
            "estimated_duration_sec": 5.0,
        },
        {
            "scene_id": 3,
            "visual_style_type": "ARCHIVAL_KEN_BURNS",
            "estimated_duration_sec": 4.0,
        },
    ]

    jobs, skipped = pipeline.build_render_plan(scenes)

    assert [j.job_id for j in jobs] == [
        "scene1:tactical_map",
        "scene1:tactical_overlay",
        "scene1:argon_documentary",
        "scene2:netflix_investigative",
        "scene2:argon_documentary",
        "scene3:seedvr_4k_still",
        "scene3:netflix_investigative",
        "scene3:argon_documentary",
    ]
    assert skipped == 1  # only scene1 netflix (virtual via map clip)


def test_step35_plan_hyperframes_template_cache_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """IMP-0025 slice 3 characterization: hyperframes cache path per template."""
    import src.generate_motion_assets as gm
    from src.generate_motion_assets import MotionAssetPipeline

    maps_dir = tmp_path / "maps"
    images_dir = tmp_path / "images4k"
    maps_dir.mkdir()
    images_dir.mkdir()
    monkeypatch.setattr(gm, "MAPS_DIR", maps_dir)
    monkeypatch.setattr(gm, "IMAGES_4K_DIR", images_dir)
    broll = tmp_path / "broll"
    out = tmp_path / "motion"
    broll.mkdir(parents=True)
    out.mkdir(parents=True)
    (out / "hyperframes_scene_5_declassified_dossier.mp4").write_bytes(b"x")
    (out / "hyperframes_scene_6_blueprint_notebook.mp4").write_bytes(b"x")

    pipeline = MotionAssetPipeline(
        output_dir=out, broll_dir=broll, dry_run=False, force=False
    )
    scenes = [
        {"scene_id": 5, "visual_style_type": "DECLASSIFIED_DOSSIER", "estimated_duration_sec": 4.0},
        {"scene_id": 6, "visual_style_type": "custom_blueprint", "estimated_duration_sec": 4.0},
    ]

    jobs, skipped = pipeline.build_render_plan(scenes)

    ids = {j.job_id for j in jobs}
    assert "scene5:hyperframes" not in ids
    assert "scene6:hyperframes" not in ids
    assert ids == {"scene5:argon_documentary", "scene6:argon_documentary"}
    # 2 hyperframes cached + 2 netflix virtual (primary clip creates broll mp4)
    assert skipped == 4


def test_step35_dry_run_reports_estimate_and_finishes_at_100(tmp_path: Path):
    from src.generate_motion_assets import MotionAssetPipeline

    script = _write_script(
        tmp_path / "script.json",
        [
            {
                "scene_id": 1,
                "visual_style_type": "TACTICAL_MAP_MOTION",
                "estimated_duration_sec": 4.0,
                "overlay_recipe": {"template": "tactical_hud"},
            },
            {
                "scene_id": 2,
                "visual_style_type": "HERO_AI_DUAL_SHOT",
                "estimated_duration_sec": 5.0,
            },
        ],
    )
    out = tmp_path / "motion"
    pipeline = MotionAssetPipeline(
        output_dir=out, broll_dir=tmp_path / "broll", dry_run=True, force=True
    )
    results = pipeline.process_all_scenes(script)

    # cena1: map+overlay+netflix+argon; cena2: netflix+argon
    assert results["render_jobs_planned"] == 6
    assert results["render_estimate_expected_sec"] > 0
    assert results["render_estimate_low_sec"] <= results["render_estimate_expected_sec"]
    assert (
        results["render_estimate_high_sec"] >= results["render_estimate_expected_sec"]
    )

    snap = json.loads((out / "render_progress.json").read_text(encoding="utf-8"))
    assert snap["percent"] == pytest.approx(100.0)
    assert snap["jobs_completed"] == 6

    # Dry-run não pode poluir o histórico de calibração com tempos fictícios.
    hist_path = out / "render_timing_history.json"
    if hist_path.is_file():
        assert json.loads(hist_path.read_text(encoding="utf-8"))["samples"] == []
