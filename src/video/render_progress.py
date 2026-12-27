"""Estimativa pré-render e barra de progresso honesta para motion graphics.

Contrato (IMP-0021):

- **Trabalho** é medido em *work units*: ``frames x (W*H / 1080p) x custo-da-engine``.
  Uma cena de 90 frames Playwright (Argon) pesa mais que 90 frames vetoriais
  (mapa), e um still 4K pesa 4x um frame 1080p. Nada de ``cenas_concluidas/total``
  disfarçado de percentual.
- A **estimativa é calculada antes do loop** sobre o plano de jobs real — jobs
  já em cache (pulados) não entram no total. Sem histórico, o rótulo é
  ``UNCALIBRATED`` e a faixa é larga (0.5x-2.5x); com >=3 amostras/engine o
  throughput esperado é a mediana do histórico e a faixa aperta (0.7x-1.4x).
- A **barra é alimentada por frames realmente renderizados** (callback das
  engines). Frames avançam no máximo 95% do peso do job: os 5% restantes são
  mux/mirror do FFmpeg, creditados apenas no ``complete_job``. O percentual é
  monotônico e o ETA é recalculado pelo throughput observado na execução.
- Snapshot JSON atômico (throttled) + histórico persistido de tempos reais:
  cada renderização calibra a próxima. Dry-run nunca registra amostras.
"""

from __future__ import annotations

import json
import logging
import os
import statistics
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, fields
from pathlib import Path
from typing import IO, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger("darkfactory.render_progress")

REFERENCE_PIXELS = 1920 * 1080
#: Fração do peso de um job creditada pelos frames; o resto é mux/mirror pós-loop.
FRAME_WEIGHT = 0.95
_CALIBRATED_SAMPLES = 3
_UNCALIBRATED_LOW, _UNCALIBRATED_HIGH = 0.5, 2.5
_CALIBRATED_LOW, _CALIBRATED_HIGH = 0.7, 1.4
_OBSERVED_LOW, _OBSERVED_HIGH = 0.75, 1.35

FrameProgressCallback = Callable[[int, int], None]

#: Custo relativo por frame 1080p (sem calibração; calibrado pelo histórico).
ENGINE_COST_FACTORS: dict[str, float] = {
    "tactical_map": 0.6,
    "hyperframes": 0.8,
    "netflix_investigative": 1.5,
    "cinetic_episode": 1.2,
    "argon_documentary": 2.0,
    "seedvr_4k_still": 1.0,
    "tactical_overlay": 0.3,
}

#: Throughput padrão (work units/segundo) usado enquanto não há histórico.
DEFAULT_WORK_UNITS_PER_SEC: dict[str, float] = {
    "tactical_map": 10.0,
    "hyperframes": 8.0,
    "netflix_investigative": 5.0,
    "cinetic_episode": 6.0,
    "argon_documentary": 2.0,
    "seedvr_4k_still": 2.0,
    "tactical_overlay": 20.0,
}
_DEFAULT_ENGINE_RATE = 8.0


class _FrozenDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RenderJobSpec(_FrozenDTO):
    """Um job de renderização planejado (uma engine x uma cena)."""

    job_id: str
    engine: str
    scene_id: int = Field(ge=0)
    duration_sec: float = Field(default=0.0, ge=0.0)
    fps: int = Field(default=1, ge=1)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    frames: int = Field(ge=1)
    work_units: float = Field(gt=0.0)


class EngineEstimate(_FrozenDTO):
    engine: str
    jobs: int = Field(ge=0)
    work_units: float = Field(ge=0.0)
    expected_sec: float = Field(ge=0.0)
    low_sec: float = Field(ge=0.0)
    high_sec: float = Field(ge=0.0)
    work_units_per_sec: float = Field(gt=0.0)
    samples: int = Field(ge=0)
    calibrated: bool = False


class RenderEstimate(_FrozenDTO):
    """Estimativa pré-render: sempre faixa + selo de calibração, nunca um ponto seco."""

    jobs: tuple[RenderJobSpec, ...]
    skipped_cached_jobs: int = Field(ge=0)
    total_work_units: float = Field(ge=0.0)
    expected_sec: float = Field(ge=0.0)
    low_sec: float = Field(ge=0.0)
    high_sec: float = Field(ge=0.0)
    calibrated: bool = False
    breakdown: dict[str, EngineEstimate] = Field(default_factory=dict)


RenderProgressStatus = Literal["pending", "running", "finished"]


class RenderSnapshot(_FrozenDTO):
    """Estado serializável da barra (JSON atômico consumível pelo dashboard)."""

    status: RenderProgressStatus
    percent: float = Field(ge=0.0, le=100.0)
    jobs_total: int = Field(ge=0)
    jobs_completed: int = Field(ge=0)
    jobs_failed: int = Field(ge=0)
    current_job_id: str | None = None
    current_engine: str | None = None
    current_scene_id: int | None = None
    current_frames_done: int = Field(ge=0)
    current_frames_total: int = Field(ge=0)
    work_units_total: float = Field(ge=0.0)
    work_units_done: float = Field(ge=0.0)
    elapsed_sec: float = Field(ge=0.0)
    eta_low_sec: float | None = None
    eta_expected_sec: float | None = None
    eta_high_sec: float | None = None
    estimate_expected_sec: float = Field(ge=0.0)
    calibrated: bool = False


def work_units_for(engine: str, frames: int, width: int, height: int) -> float:
    """Unidades de trabalho de um job: frames x razão de pixels x custo da engine."""
    cost = ENGINE_COST_FACTORS.get(engine, 1.0)
    pixel_ratio = (max(1, width) * max(1, height)) / REFERENCE_PIXELS
    return max(1, frames) * pixel_ratio * cost


@dataclass(frozen=True)
class _RenderJobInput:
    """Bundle for make_render_job (IMP-0025 slice 12)."""

    job_id: str
    engine: str
    scene_id: int
    duration_sec: float
    fps: int
    width: int
    height: int

    @classmethod
    def from_legacy(cls, legacy: dict[str, Any]) -> _RenderJobInput:
        valid = {f.name for f in fields(cls)}
        unknown = sorted(set(legacy) - valid)
        if unknown:
            raise TypeError(
                f"make_render_job got unexpected keyword argument(s): {', '.join(unknown)}"
            )
        return cls(**legacy)


def make_render_job(
    spec: _RenderJobInput | None = None, **legacy_kwargs: Any
) -> RenderJobSpec:
    """Builds a RenderJobSpec from a spec bundle or legacy keyword arguments."""
    if spec is not None and legacy_kwargs:
        raise TypeError(
            "make_render_job: pass either options= or legacy keyword arguments, not both"
        )
    resolved = spec if spec is not None else _RenderJobInput.from_legacy(legacy_kwargs)
    frames = max(1, round(resolved.duration_sec * resolved.fps))
    return RenderJobSpec(
        job_id=resolved.job_id,
        engine=resolved.engine,
        scene_id=resolved.scene_id,
        duration_sec=resolved.duration_sec,
        fps=resolved.fps,
        width=resolved.width,
        height=resolved.height,
        frames=frames,
        work_units=work_units_for(resolved.engine, frames, resolved.width, resolved.height),
    )


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "--:--"
    total = max(0, round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class RenderTimingHistory:
    """Histórico persistido de tempos reais de renderização, por engine."""

    def __init__(self, path: Path | str | None) -> None:
        self.path: Path | None = Path(path) if path is not None else None
        self._samples: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if self.path is None or not self.path.is_file():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Render timing history corrupted, ignoring: %s", exc)
            return []
        if not isinstance(raw, dict) or not isinstance(raw.get("samples"), list):
            return []
        valid: list[dict[str, Any]] = []
        for item in raw["samples"]:
            if not isinstance(item, dict):
                continue
            try:
                engine = str(item["engine"])
                work = float(item["work_units"])
                elapsed = float(item["elapsed_sec"])
            except (KeyError, TypeError, ValueError):
                continue
            if work > 0 and elapsed > 0:
                valid.append(
                    {"engine": engine, "work_units": work, "elapsed_sec": elapsed}
                )
        return valid

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(f".tmp.{os.getpid()}")
        tmp.write_text(
            json.dumps({"version": 1, "samples": self._samples}, indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.path)

    def record(self, engine: str, work_units: float, elapsed_sec: float) -> bool:
        """Registra uma amostra real; tempos <= 0 (dry-run) são ignorados."""
        if work_units <= 0 or elapsed_sec <= 0:
            return False
        self._samples.append(
            {
                "engine": engine,
                "work_units": round(work_units, 3),
                "elapsed_sec": round(elapsed_sec, 3),
            }
        )
        # Cap por engine: medianas recentes calibram melhor que história infinita.
        by_engine: dict[str, list[dict[str, Any]]] = {}
        for sample in self._samples:
            by_engine.setdefault(str(sample["engine"]), []).append(sample)
        self._samples = [s for samples in by_engine.values() for s in samples[-50:]]
        self._save()
        return True

    def throughput(self, engine: str) -> tuple[float | None, int]:
        """(throughput mediano em work-units/s, nº de amostras) da engine."""
        rates = [
            float(s["work_units"]) / float(s["elapsed_sec"])
            for s in self._samples
            if s["engine"] == engine
            and float(s["work_units"]) > 0
            and float(s["elapsed_sec"]) > 0
        ]
        if not rates:
            return None, 0
        return statistics.median(rates), len(rates)

    def samples(self, engine: str | None = None) -> list[dict[str, Any]]:
        if engine is None:
            return list(self._samples)
        return [s for s in self._samples if s["engine"] == engine]


def _engine_rate(
    engine: str, history: RenderTimingHistory | None
) -> tuple[float, int, bool]:
    """(taxa efetiva, amostras, calibrada?) para uma engine."""
    if history is not None:
        rate, samples = history.throughput(engine)
        if rate is not None and rate > 0:
            return rate, samples, samples >= _CALIBRATED_SAMPLES
    return DEFAULT_WORK_UNITS_PER_SEC.get(engine, _DEFAULT_ENGINE_RATE), 0, False


def _estimate_engine_jobs(
    engine: str,
    engine_jobs: list[RenderJobSpec],
    history: RenderTimingHistory | None,
) -> tuple[EngineEstimate, float, float, float, float, bool]:
    """Estimate one engine's share of the plan (IMP-0025 slice 12 extraction)."""
    work = sum(j.work_units for j in engine_jobs)
    rate, samples, calibrated = _engine_rate(engine, history)
    exp = work / rate
    if calibrated:
        lo, hi = exp * _CALIBRATED_LOW, exp * _CALIBRATED_HIGH
    elif samples > 0:
        lo, hi = exp * 0.6, exp * 1.8
    else:
        lo, hi = exp * _UNCALIBRATED_LOW, exp * _UNCALIBRATED_HIGH
    entry = EngineEstimate(
        engine=engine,
        jobs=len(engine_jobs),
        work_units=work,
        expected_sec=exp,
        low_sec=lo,
        high_sec=hi,
        work_units_per_sec=rate,
        samples=samples,
        calibrated=calibrated,
    )
    return entry, work, exp, lo, hi, calibrated


def estimate_render(
    jobs: list[RenderJobSpec] | tuple[RenderJobSpec, ...],
    *,
    history: RenderTimingHistory | None = None,
    skipped_cached_jobs: int = 0,
) -> RenderEstimate:
    """Estima o tempo total do plano antes de qualquer renderização começar."""
    breakdown: dict[str, EngineEstimate] = {}
    by_engine: dict[str, list[RenderJobSpec]] = {}
    for job in jobs:
        by_engine.setdefault(job.engine, []).append(job)

    total_work = 0.0
    expected = low = high = 0.0
    all_calibrated = bool(by_engine)
    for engine, engine_jobs in by_engine.items():
        entry, work, exp, lo, hi, calibrated = _estimate_engine_jobs(
            engine, engine_jobs, history
        )
        all_calibrated = all_calibrated and calibrated
        breakdown[engine] = entry
        total_work += work
        expected += exp
        low += lo
        high += hi

    return RenderEstimate(
        jobs=tuple(jobs),
        skipped_cached_jobs=skipped_cached_jobs,
        total_work_units=total_work,
        expected_sec=expected,
        low_sec=low,
        high_sec=high,
        calibrated=all_calibrated,
        breakdown=breakdown,
    )


def format_estimate(estimate: RenderEstimate) -> str:
    """Bloco legível da estimativa pré-render (impresso antes do loop)."""
    seal = "CALIBRATED" if estimate.calibrated else "UNCALIBRATED"
    lines = [
        "Estimativa de renderização (antes de começar):",
        (
            f"  jobs: {len(estimate.jobs)} para renderizar, "
            f"{estimate.skipped_cached_jobs} pulados (cache já existente)"
        ),
        (
            f"  tempo estimado: {format_duration(estimate.expected_sec)} "
            f"(faixa {format_duration(estimate.low_sec)}–{format_duration(estimate.high_sec)}) [{seal}]"
        ),
    ]
    for engine in sorted(estimate.breakdown):
        b = estimate.breakdown[engine]
        flag = "CALIBRATED" if b.calibrated else "UNCALIBRATED"
        lines.append(
            f"  - {engine}: {b.jobs} job(s), {format_duration(b.expected_sec)} "
            f"({format_duration(b.low_sec)}–{format_duration(b.high_sec)}) "
            f"[{flag}, {b.samples} amostra(s)]"
        )
    return "\n".join(lines)


def format_progress_line(snapshot: RenderSnapshot, width: int = 24) -> str:
    """Uma linha de barra ASCII-segura (consoles Windows inclusos)."""
    ratio = min(1.0, max(0.0, snapshot.percent / 100.0))
    filled = round(ratio * width)
    bar = "#" * filled + "-" * (width - filled)
    where = (
        f"{snapshot.jobs_completed + snapshot.jobs_failed}/{snapshot.jobs_total} jobs"
    )
    if snapshot.current_job_id is not None:
        where += (
            f" | {snapshot.current_engine} cena {snapshot.current_scene_id} "
            f"frame {snapshot.current_frames_done}/{snapshot.current_frames_total}"
        )
    if snapshot.status == "finished":
        eta = "concluído"
    elif snapshot.eta_expected_sec is None:
        eta = (
            f"ETA --:-- (estimativa {format_duration(snapshot.estimate_expected_sec)})"
        )
    else:
        eta = (
            f"ETA {format_duration(snapshot.eta_expected_sec)} "
            f"({format_duration(snapshot.eta_low_sec)}–{format_duration(snapshot.eta_high_sec)})"
        )
    return (
        f"[{bar}] {snapshot.percent:5.1f}% | {where} | {eta} "
        f"| decorrido {format_duration(snapshot.elapsed_sec)}"
    )


@dataclass(frozen=True)
class _RenderTrackerOptions:
    """Settings bundle for RenderProgressTracker (IMP-0025 slice 12)."""

    estimate: RenderEstimate | None = None
    history: RenderTimingHistory | None = None
    snapshot_path: Path | str | None = None
    clock: Callable[[], float] = time.monotonic
    stream: IO[str] | None = None
    emit_terminal: bool | None = None
    min_emit_interval: float = 0.25
    record_history: bool = True

    @classmethod
    def from_legacy(cls, legacy: dict[str, Any]) -> _RenderTrackerOptions:
        valid = {f.name for f in fields(cls)}
        unknown = sorted(set(legacy) - valid)
        if unknown:
            raise TypeError(
                f"RenderProgressTracker got unexpected keyword argument(s): {', '.join(unknown)}"
            )
        return cls(**legacy)


class RenderProgressTracker:
    """Acompanha execução real do plano: frames -> percentual ponderado -> ETA observado."""

    def __init__(
        self,
        jobs: list[RenderJobSpec] | tuple[RenderJobSpec, ...] | None = None,
        *,
        options: _RenderTrackerOptions | None = None,
        **legacy_kwargs: Any,
    ) -> None:
        if jobs is None:
            jobs = legacy_kwargs.pop("jobs", None)
        if jobs is None:
            raise TypeError("RenderProgressTracker missing required argument: 'jobs'")
        if options is not None and legacy_kwargs:
            raise TypeError(
                "RenderProgressTracker: pass either options= or legacy keyword arguments, not both"
            )
        opts = options if options is not None else _RenderTrackerOptions.from_legacy(legacy_kwargs)
        self._jobs: dict[str, RenderJobSpec] = {j.job_id: j for j in jobs}
        self._estimate = opts.estimate or estimate_render(list(jobs), history=opts.history)
        self._history = opts.history
        self._snapshot_path = Path(opts.snapshot_path) if opts.snapshot_path else None
        self._clock = opts.clock
        self._stream: IO[str] = opts.stream if opts.stream is not None else sys.stdout
        emit_terminal = opts.emit_terminal
        if emit_terminal is None:
            is_tty = bool(getattr(self._stream, "isatty", lambda: False)())
            emit_terminal = (
                is_tty and os.environ.get("DARKFACTORY_RENDER_PROGRESS") != "off"
            )
        self._emit_terminal = emit_terminal
        self._min_emit_interval = max(0.0, opts.min_emit_interval)
        self._record_history = opts.record_history

        self._t0: float | None = None
        self._last_emit = 0.0
        self._percent_peak = 0.0
        self._current_id: str | None = None
        self._current_started: float | None = None
        self._current_frames = 0
        self._completed: set[str] = set()
        self._failed: dict[
            str, float
        ] = {}  # job_id -> work creditado na falha (fração consumida)
        self._run_rates: dict[
            str, list[float]
        ] = {}  # engine -> taxas dos jobs concluídos agora

    # ------------------------------------------------------------------ internals

    def _elapsed_total(self) -> float:
        if self._t0 is None:
            return 0.0
        return max(0.0, self._clock() - self._t0)

    def _current_fraction(self) -> float:
        if self._current_id is None:
            return 0.0
        job = self._jobs[self._current_id]
        return min(1.0, max(0.0, self._current_frames / max(1, job.frames)))

    def _credited_work(self) -> float:
        done = sum(self._jobs[jid].work_units for jid in self._completed)
        failed = sum(self._failed.values())
        current = 0.0
        if self._current_id is not None:
            current = (
                FRAME_WEIGHT
                * self._current_fraction()
                * self._jobs[self._current_id].work_units
            )
        return done + failed + current

    def _effective_total(self) -> float:
        """Total - restante dos jobs falhados (100% = conclusão do trabalho tentado)."""
        remainder = sum(
            self._jobs[jid].work_units - credited
            for jid, credited in self._failed.items()
        )
        return max(0.0, self._estimate.total_work_units - remainder)

    def _is_finished(self) -> bool:
        terminal = len(self._completed) + len(self._failed)
        return bool(self._jobs) and terminal >= len(self._jobs)

    def _observed_rate(self, engine: str) -> float | None:
        """Taxa da engine nesta execução: job corrente > concluídos agora > histórico/padrão."""
        if (
            self._current_id is not None
            and self._current_started is not None
            and self._jobs[self._current_id].engine == engine
            and self._current_frames > 0
        ):
            elapsed = self._clock() - self._current_started
            if elapsed > 0:
                job = self._jobs[self._current_id]
                return (self._current_fraction() * job.work_units) / elapsed
        rates = self._run_rates.get(engine)
        if rates:
            return statistics.median(rates)
        return None

    def _eta(self) -> tuple[float | None, float | None, float | None]:
        if self._is_finished():
            return 0.0, 0.0, 0.0
        remaining_by_engine: dict[str, float] = {}
        for jid, job in self._jobs.items():
            if jid in self._completed or jid in self._failed:
                continue
            if jid == self._current_id:
                remaining = (
                    1.0 - FRAME_WEIGHT * self._current_fraction()
                ) * job.work_units
            else:
                remaining = job.work_units
            remaining_by_engine[job.engine] = (
                remaining_by_engine.get(job.engine, 0.0) + remaining
            )
        if not remaining_by_engine:
            return 0.0, 0.0, 0.0

        expected = low = high = 0.0
        for engine, remaining in remaining_by_engine.items():
            observed = self._observed_rate(engine)
            if observed is not None and observed > 0:
                rate, lo_mult, hi_mult = observed, _OBSERVED_LOW, _OBSERVED_HIGH
            else:
                rate, samples, calibrated = _engine_rate(engine, self._history)
                if calibrated:
                    lo_mult, hi_mult = _CALIBRATED_LOW, _CALIBRATED_HIGH
                elif samples > 0:
                    lo_mult, hi_mult = 0.6, 1.8
                else:
                    lo_mult, hi_mult = _UNCALIBRATED_LOW, _UNCALIBRATED_HIGH
            exp = remaining / rate
            expected += exp
            low += exp * lo_mult
            high += exp * hi_mult
        return low, expected, high

    def _percent(self) -> float:
        total = self._effective_total()
        if total <= 0:
            return 100.0 if self._is_finished() else 0.0
        pct = min(100.0, 100.0 * self._credited_work() / total)
        if self._is_finished():
            pct = 100.0
        self._percent_peak = max(self._percent_peak, pct)
        return self._percent_peak

    # ------------------------------------------------------------------ api

    def frame_callback(self, job_id: str) -> FrameProgressCallback:
        """Callback pronto para passar às engines: ``on_frame=tracker.frame_callback(job_id)``."""

        def _on_frame(frames_done: int, _frames_total: int) -> None:
            self.advance_frames(job_id, frames_done)

        return _on_frame

    def start_job(self, job_id: str) -> None:
        if job_id not in self._jobs:
            raise KeyError(f"job não planejado: {job_id}")
        now = self._clock()
        if self._t0 is None:
            self._t0 = now
        self._current_id = job_id
        self._current_started = now
        self._current_frames = 0
        self.emit(force=True)

    def advance_frames(self, job_id: str, frames_done: int) -> None:
        if job_id != self._current_id:
            return
        # Engine pode reiniciar o contador (ex.: retry): nunca andar para trás.
        self._current_frames = max(self._current_frames, max(0, int(frames_done)))
        self.emit()

    def _close_job(self, job_id: str, elapsed_sec: float | None) -> float:
        if self._current_id == job_id and self._current_started is not None:
            measured = (
                elapsed_sec
                if elapsed_sec is not None
                else self._clock() - self._current_started
            )
        elif elapsed_sec is not None:
            measured = elapsed_sec
        else:
            measured = 0.0
        return max(0.0, measured)

    def complete_job(self, job_id: str, elapsed_sec: float | None = None) -> None:
        job = self._jobs[job_id]
        measured = self._close_job(job_id, elapsed_sec)
        self._completed.add(job_id)
        if measured > 0:
            self._run_rates.setdefault(job.engine, []).append(job.work_units / measured)
            if self._record_history and self._history is not None:
                self._history.record(job.engine, job.work_units, measured)
        if self._current_id == job_id:
            self._current_id = None
            self._current_started = None
            self._current_frames = 0
        self.emit(force=True)

    def fail_job(
        self, job_id: str, elapsed_sec: float | None = None, error: str = ""
    ) -> None:
        job = self._jobs[job_id]
        measured = self._close_job(job_id, elapsed_sec)
        fraction = self._current_fraction() if job_id == self._current_id else 0.0
        self._failed[job_id] = FRAME_WEIGHT * fraction * job.work_units
        if (
            measured > 0
            and self._record_history
            and self._history is not None
            and fraction > 0
        ):
            # Amostra parcial honesta: só o trabalho efetivamente consumido.
            self._history.record(job.engine, self._failed[job_id], measured)
        logger.warning("Render job %s falhou após %.2fs: %s", job_id, measured, error)
        if self._current_id == job_id:
            self._current_id = None
            self._current_started = None
            self._current_frames = 0
        self.emit(force=True)

    def snapshot(self) -> RenderSnapshot:
        current = self._jobs.get(self._current_id) if self._current_id else None
        low, expected, high = self._eta()
        status: RenderProgressStatus = (
            "finished"
            if self._is_finished()
            else (
                "running"
                if self._current_id is not None or self._completed or self._failed
                else "pending"
            )
        )
        return RenderSnapshot(
            status=status,
            percent=self._percent(),
            jobs_total=len(self._jobs),
            jobs_completed=len(self._completed),
            jobs_failed=len(self._failed),
            current_job_id=self._current_id,
            current_engine=current.engine if current else None,
            current_scene_id=current.scene_id if current else None,
            current_frames_done=self._current_frames if current else 0,
            current_frames_total=current.frames if current else 0,
            work_units_total=self._estimate.total_work_units,
            work_units_done=self._credited_work(),
            elapsed_sec=self._elapsed_total(),
            eta_low_sec=low,
            eta_expected_sec=expected,
            eta_high_sec=high,
            estimate_expected_sec=self._estimate.expected_sec,
            calibrated=self._estimate.calibrated,
        )

    def emit(self, force: bool = False) -> None:
        """Escreve barra no terminal e snapshot JSON, throttled (callbacks são por frame)."""
        now = self._clock()
        if (
            not force
            and self._min_emit_interval > 0
            and now - self._last_emit < self._min_emit_interval
        ):
            return
        self._last_emit = now
        snap = self.snapshot()
        if self._emit_terminal:
            self._stream.write("\r" + format_progress_line(snap))
            self._stream.flush()
        if self._snapshot_path is not None:
            self._snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._snapshot_path.with_suffix(f".tmp.{os.getpid()}")
            tmp.write_text(
                json.dumps(snap.model_dump(mode="json"), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp.replace(self._snapshot_path)

    def finish(self) -> RenderSnapshot:
        """Fecha a barra: snapshot final forçado; newline só em terminal interativo."""
        self.emit(force=True)
        snap = self.snapshot()
        if self._emit_terminal:
            self._stream.write("\n")
            self._stream.flush()
        return snap
