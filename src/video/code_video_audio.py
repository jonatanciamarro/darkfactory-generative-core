"""Áudio por cena do Code Video Generator (IMP-0037 / ADR-029).

Narração Kokoro ONNX local (default, vozes PT-BR v1.0) com fallback Edge-TTS,
cama procedural OST + Foley/SFX + sub-bass (reutilizando o mixer zero_quota do
repositório) e mixagem FFmpeg com ducking e loudnorm -14 LUFS / -1 dBTP.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.audio_mixer_master import (
    create_procedural_foley_stem,
    create_procedural_ost_drone,
    create_procedural_sub_bass_stem,
    get_audio_duration,
    get_ffmpeg_binary,
)
from src.video.code_video_contracts import (
    DEFAULT_EDGE_VOICE,
    DEFAULT_KOKORO_SPEED,
    DEFAULT_KOKORO_VOICE,
    NARRATION_TAIL_SEC,
    AudioStems,
    CodeVideoAudioResult,
)
from src.video.kokoro_voices import ensure_kokoro_v1, lang_for_voice

logger = logging.getLogger("CodeVideoAudio")

CommandRunner = Callable[[list[str]], Any]
StemFactory = Callable[[str, Path, float], None]
NarrationRunner = Callable[[str, Path, str], float]

TARGET_LUFS = -14.0
TARGET_TRUE_PEAK = -1.0
NARRATION_DELAY_MS = 250


class CodeVideoAudioError(RuntimeError):
    """Falha irrecuperável na síntese/mixagem de áudio da cena."""


@dataclass(frozen=True)
class NarrationOutcome:
    path: Path | None
    duration_sec: float
    engine_used: str
    warnings: tuple[str, ...] = ()


def plan_scene_duration(scene_duration_sec: float, narration_duration_sec: float) -> float:
    """Duração final da cena: cabe a narração medida + cauda, sem encurtar a cena."""
    scene = max(1.0, float(scene_duration_sec))
    if narration_duration_sec <= 0:
        return round(scene, 3)
    return round(max(scene, float(narration_duration_sec) + NARRATION_TAIL_SEC), 3)


# ---------------------------------------------------------------------------
# Narração
# ---------------------------------------------------------------------------


def _kokoro_runner(text: str, out_path: Path, voice: str) -> float:
    from kokoro_onnx import Kokoro  # import tardio (modelo pesado)

    model_path, voices_path = ensure_kokoro_v1()
    kokoro = Kokoro(str(model_path), str(voices_path))
    samples, sample_rate = kokoro.create(
        text,
        voice=voice or DEFAULT_KOKORO_VOICE,
        speed=DEFAULT_KOKORO_SPEED,
        lang=lang_for_voice(voice or DEFAULT_KOKORO_VOICE),
    )
    import soundfile as sf

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), samples, sample_rate)
    return len(samples) / float(sample_rate)


def _edge_runner(text: str, out_path: Path, voice: str) -> float:
    import edge_tts

    async def _synthesize() -> None:
        communicate = edge_tts.Communicate(
            text, voice or DEFAULT_EDGE_VOICE, rate="-2%", pitch="-1Hz"
        )
        buffer = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                buffer.extend(chunk["data"])
        out_path.write_bytes(bytes(buffer))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_synthesize())
    return get_audio_duration(get_ffmpeg_binary(), out_path)


def synthesize_narration(
    text: str,
    work_dir: Path,
    *,
    engine: str = "kokoro",
    voice: str = DEFAULT_KOKORO_VOICE,
    language: str = "pt-BR",
    kokoro_runner: NarrationRunner | None = None,
    edge_runner: NarrationRunner | None = None,
    allow_edge_fallback: bool = True,
) -> NarrationOutcome:
    """Sintetiza a narração da cena; Kokoro é o default, Edge é fallback."""
    clean = (text or "").strip()
    if not clean or engine == "none":
        return NarrationOutcome(path=None, duration_sec=0.0, engine_used="none")

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    run_kokoro = kokoro_runner or _kokoro_runner
    run_edge = edge_runner or _edge_runner

    if engine == "kokoro":
        wav_path = work_dir / "narration.wav"
        try:
            duration = float(run_kokoro(clean, wav_path, voice or DEFAULT_KOKORO_VOICE))
            return NarrationOutcome(wav_path, duration, "kokoro")
        except Exception as exc:
            if not allow_edge_fallback:
                raise CodeVideoAudioError(f"Kokoro falhou: {exc}") from exc
            logger.warning("Kokoro indisponível (%s); fallback Edge-TTS.", type(exc).__name__)
            mp3_path = work_dir / "narration.mp3"
            duration = float(run_edge(clean, mp3_path, DEFAULT_EDGE_VOICE))
            return NarrationOutcome(
                mp3_path,
                duration,
                "edge",
                (f"Kokoro indisponível ({type(exc).__name__}); narração via Edge-TTS.",),
            )

    if engine == "edge":
        mp3_path = work_dir / "narration.mp3"
        duration = float(run_edge(clean, mp3_path, voice or DEFAULT_EDGE_VOICE))
        return NarrationOutcome(mp3_path, duration, "edge")

    raise CodeVideoAudioError(f"Engine de TTS desconhecida: {engine}")


# ---------------------------------------------------------------------------
# Mixagem
# ---------------------------------------------------------------------------


def build_scene_mix_command(
    ffmpeg_bin: str,
    *,
    duration: float,
    narration: Path | None,
    ost: Path,
    foley: Path,
    sub: Path | None,
    out: Path,
    target_lufs: float = TARGET_LUFS,
    true_peak: float = TARGET_TRUE_PEAK,
    narration_delay_ms: int = NARRATION_DELAY_MS,
) -> list[str]:
    """Monta o comando FFmpeg do mix 3/4-stem com ducking e loudnorm."""
    inputs: list[tuple[str, Path]] = []
    if narration is not None:
        inputs.append(("voice", Path(narration)))
    inputs.append(("ost", Path(ost)))
    inputs.append(("foley", Path(foley)))
    if sub is not None:
        inputs.append(("sub", Path(sub)))

    command = [ffmpeg_bin, "-y"]
    for _, path in inputs:
        command += ["-i", str(path)]

    index = {name: i for i, (name, _) in enumerate(inputs)}
    chains: list[str] = []

    def normalized(label_in: str, label_out: str, delay_ms: int | None = None) -> None:
        delay = f",adelay={delay_ms}|{delay_ms}" if delay_ms else ""
        chains.append(
            f"[{index[label_in]}:a]aresample=48000,"
            f"aformat=sample_fmts=fltp:channel_layouts=stereo{delay}[{label_out}]"
        )

    if narration is not None:
        normalized("voice", "vox", narration_delay_ms)
    normalized("ost", "ostm")
    normalized("foley", "fol")
    if sub is not None:
        normalized("sub", "subm")

    if narration is not None:
        chains.append(
            "[ostm][vox]sidechaincompress=threshold=0.08:ratio=5:attack=150:release=450[od]"
        )
        bed_inputs = "[od][fol]" + ("[subm]" if sub is not None else "")
        bed_count = 2 + (1 if sub is not None else 0)
        bed_weights = "1 0.7" + (" 0.85" if sub is not None else "")
        chains.append(
            f"{bed_inputs}amix=inputs={bed_count}:weights={bed_weights}:normalize=0[bed]"
        )
        chains.append("[vox][bed]amix=inputs=2:weights=1 0.9:normalize=0[mix]")
    else:
        bed_inputs = "[o][f]" + ("[s]" if sub is not None else "")
        bed_count = 2 + (1 if sub is not None else 0)
        bed_weights = "1 0.7" + (" 0.85" if sub is not None else "")
        chains.append(
            f"{bed_inputs}amix=inputs={bed_count}:weights={bed_weights}:normalize=0[mix]"
        )

    chains.append(
        f"[mix]loudnorm=I={target_lufs}:TP={true_peak}:LRA=7:print_format=summary[loud]"
    )

    command += [
        "-filter_complex",
        ";".join(chains),
        "-map",
        "[loud]",
        "-t",
        f"{float(duration):.3f}",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(out),
    ]
    return command


def build_mux_command(
    ffmpeg_bin: str,
    *,
    video: Path,
    audio: Path,
    out: Path,
    duration: float,
) -> list[str]:
    """Comando de mux: vídeo copiado, áudio AAC."""
    return [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-t",
        f"{float(duration):.3f}",
        "-movflags",
        "+faststart",
        str(out),
    ]


def _default_runner(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _default_stem_factory(kind: str, path: Path, duration: float) -> None:
    if kind == "ost":
        create_procedural_ost_drone(path, duration)
    elif kind == "foley":
        create_procedural_foley_stem(path, duration)
    elif kind == "sub":
        create_procedural_sub_bass_stem(path, duration)
    else:  # pragma: no cover - guarda de programação
        raise ValueError(f"stem desconhecido: {kind}")


def generate_bed_and_mix(
    work_dir: Path,
    *,
    final_duration_sec: float,
    narration_path: Path | None,
    narration_duration_sec: float = 0.0,
    ffmpeg_bin: str | None = None,
    stem_factory: StemFactory | None = None,
    command_runner: CommandRunner | None = None,
    include_sub_bass: bool = True,
) -> CodeVideoAudioResult:
    """Gera stems procedurais e o mix final da cena (``scene_mix.wav``)."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = ffmpeg_bin or get_ffmpeg_binary()
    make_stem = stem_factory or _default_stem_factory
    run_command = command_runner or _default_runner

    stem_duration = float(final_duration_sec) + 2.0
    ost_path = work_dir / "ost.wav"
    foley_path = work_dir / "foley.wav"
    sub_path = work_dir / "sub_bass.wav"
    mix_path = work_dir / "scene_mix.wav"

    make_stem("ost", ost_path, stem_duration)
    make_stem("foley", foley_path, stem_duration)
    effective_sub: Path | None = None
    if include_sub_bass:
        try:
            make_stem("sub", sub_path, stem_duration)
            effective_sub = sub_path
        except Exception as exc:  # noqa: BLE001 - sub é opcional
            logger.warning("Sub-bass procedural ignorado: %s", exc)

    command = build_scene_mix_command(
        ffmpeg,
        duration=final_duration_sec,
        narration=narration_path,
        ost=ost_path,
        foley=foley_path,
        sub=effective_sub,
        out=mix_path,
    )
    proc = run_command(command)
    if getattr(proc, "returncode", 1) != 0 or not mix_path.is_file():
        stderr = getattr(proc, "stderr", "") or ""
        raise CodeVideoAudioError(
            f"Mixagem da cena falhou (exit={getattr(proc, 'returncode', '?')}): "
            f"{str(stderr)[-800:]}"
        )

    return CodeVideoAudioResult(
        engine_used="kokoro+procedural",
        narration_duration_sec=float(narration_duration_sec),
        final_duration_sec=float(final_duration_sec),
        stems=AudioStems(
            narration_path=str(narration_path) if narration_path else None,
            ost_path=str(ost_path),
            sfx_path=str(foley_path),
            sub_path=str(effective_sub) if effective_sub else None,
            mix_path=str(mix_path),
        ),
    )


def mux_scene_audio(
    *,
    visual_path: Path,
    audio_path: Path,
    output_path: Path,
    duration_sec: float,
    ffmpeg_bin: str | None = None,
    command_runner: CommandRunner | None = None,
) -> None:
    """Muxa o vídeo mudo com o mix da cena."""
    ffmpeg = ffmpeg_bin or get_ffmpeg_binary()
    run_command = command_runner or _default_runner
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = build_mux_command(
        ffmpeg,
        video=visual_path,
        audio=audio_path,
        out=output_path,
        duration=duration_sec,
    )
    proc = run_command(command)
    if getattr(proc, "returncode", 1) != 0 or not output_path.is_file():
        stderr = getattr(proc, "stderr", "") or ""
        raise CodeVideoAudioError(
            f"Mux da cena falhou: {str(stderr)[-800:]}"
        )
