#!/usr/bin/env python3
"""DarkFactory Pilot Audio Engine.

Generates broadcast-mastered neural narration for the pilot documentary using:
1. Kokoro-82M ONNX (Local Zero-Cost Neural Engine) — Default: bm_george (BBC / Nolan style)
2. Dynamic voice selection (--voice bm_george / bm_lewis / am_adam)
3. Broadcast EQ & Compression filter chain (Ableton Live Complex Pro curve, -14 LUFS)
4. Synchronized SRT Subtitles
5. Edge-TTS RyanNeural (en-GB) fallback proxy
"""
import argparse
import asyncio
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

logger = logging.getLogger("generate_pilot_audio")

# Force UTF-8 on Windows stdout/stderr (ADR-01)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
SCRIPTS_DIR = PROJECT_ROOT / "data" / "scripts"
AUDIO_DIR = PROJECT_ROOT / "data" / "audio"
SUBS_DIR = PROJECT_ROOT / "data" / "subtitles"
MODEL_DIR = PROJECT_ROOT / "data" / "models" / "kokoro"

# Fallback path to local models if not inside PROJECT_ROOT/data/models
if not (MODEL_DIR / "kokoro-v0_19.onnx").exists():
    ALT_MODEL_DIR = PROJECT_ROOT.parent / "data" / "models" / "kokoro"
    if (ALT_MODEL_DIR / "kokoro-v0_19.onnx").exists():
        MODEL_DIR = ALT_MODEL_DIR

SCRIPT_FILE = SCRIPTS_DIR / "pilot_soviet_glitch.json"
DEFAULT_VOICE = "bm_george"
DEFAULT_SPEED = 0.98

from dataclasses import dataclass as _dataclass


@_dataclass(frozen=True, slots=True)
class _SceneSynthesisInput:
    s_id: Any
    text: str
    voice: str
    speed: float
    scene_raw: Path
    scene_mp3: Path
    raw_dir: Path


@_dataclass(slots=True)
class _SceneProcessContext:
    voice: str
    speed: float
    dry_run: bool
    kokoro: Any
    active_engine: str | None
    router: Any
    project_id: str
    durations: list[float]
    scene_mastered_files: list[Path]


@_dataclass(frozen=True, slots=True)
class _IntroMasterContext:
    full_text: str
    voice: str
    speed: float
    kokoro: Any
    full_raw: Path
    full_wav: Path
    full_mp3: Path
    generic_wav: Path
    generic_mp3: Path


@_dataclass(frozen=True, slots=True)
class _IntroSynthesisRequest:
    voice: str
    speed: float
    dry_run: bool
    kokoro: Any
    full_text: str
    raw_dir: Path
    scenes: list[dict[str, Any]]
    durations: list[float]


@_dataclass(frozen=True, slots=True)
class _PipelineSummary:
    voice: str
    full_wav: Path
    full_mp3: Path
    full_srt: Path
    durations: list[float]
    scenes_count: int



def get_ffmpeg_bin() -> str:
    """Finds ffmpeg executable."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as _exc_imp24:  # noqa: BLE001
            logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
        candidates = [
            PROJECT_ROOT / "venv" / "Lib" / "site-packages" / "imageio_ffmpeg" / "binaries" / "ffmpeg-win-x86_64-v9.0.2.exe",
            Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
            Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
        ]
        for c in candidates:
            if c.is_file():
                return str(c)
    return ffmpeg_bin or "ffmpeg"


def get_audio_duration_probe(file_path: Path) -> float:
    """Probe audio duration in seconds via FFmpeg."""
    cmd = [get_ffmpeg_bin(), "-i", str(file_path), "-f", "null", "-"]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")  # noqa: PLW1510
    if res.returncode != 0:
        logger.warning(f"FFmpeg audio duration probe failed on {file_path}: {res.stderr}")
        return 0.0
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            try:
                part = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = part.split(":")
                return float(h) * 3600 + float(m) * 60 + float(s)
            except Exception:  # noqa: BLE001
                break
    return 0.0


def format_srt_time(seconds: float) -> str:
    """Format seconds into SRT timestamp: HH:MM:SS,mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def generate_srt(scenes: list[dict], durations: list[float], output_srt: Path) -> str:
    """Generates broadcast documentary SRT subtitles aligned to scene timings."""
    srt_entries = []
    current_time = 0.0
    counter = 1

    for scene, dur in zip(scenes, durations):
        text = scene["audio_text"]
        clauses = []
        for sentence in text.replace("...", ".").split(". "):
            sentence = sentence.strip()
            if not sentence:
                continue
            if not sentence.endswith("."):
                sentence += "."
            if len(sentence) > 60 and ", " in sentence:
                parts = sentence.split(", ", 1)
                clauses.append(parts[0].strip() + ",")
                clauses.append(parts[1].strip())
            else:
                clauses.append(sentence)

        total_chars = sum(len(c) for c in clauses)
        scene_start = current_time

        for clause in clauses:
            portion = len(clause) / max(total_chars, 1)
            clause_dur = dur * portion
            start_str = format_srt_time(current_time)
            end_str = format_srt_time(current_time + clause_dur - 0.08)

            srt_entries.append(f"{counter}\n{start_str} --> {end_str}\n{clause}\n")
            current_time += clause_dur
            counter += 1

        current_time = scene_start + dur

    full_srt = "\n".join(srt_entries)
    with open(output_srt, "w", encoding="utf-8") as f:
        f.write(full_srt)
    return full_srt


def master_audio(input_wav: Path, output_file: Path) -> None:
    """Applies documentary broadcast mastering (Ableton Live Complex Pro curve, -14 LUFS)."""
    filter_chain = (
        "highpass=f=60,"
        "equalizer=f=90:width_type=q:w=1.0:g=2.5,"
        "equalizer=f=350:width_type=q:w=1.5:g=-1.5,"
        "highshelf=f=3500:width_type=q:w=1.0:g=2.0,"
        "acompressor=threshold=-18dB:ratio=3:attack=15:release=120:makeup=2dB,"
        "loudnorm=I=-14:TP=-1.0:LRA=7"
    )

    cmd = [
        get_ffmpeg_bin(),
        "-y",
        "-i", str(input_wav),
        "-af", filter_chain,
    ]
    if output_file.suffix.lower() == ".mp3":
        cmd.extend(["-c:a", "libmp3lame", "-b:a", "320k", "-ar", "44100"])
    else:
        cmd.extend(["-c:a", "pcm_s24le", "-ar", "48000"])
    cmd.append(str(output_file))

    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")  # noqa: PLW1510
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg mastering error: {res.stderr}")


async def generate_scene_edge_fallback(text: str, output_mp3: Path, voice: str = "en-GB-RyanNeural") -> bytes:
    """Fallback to Edge-TTS if Kokoro is unavailable."""
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate="-2%", pitch="-1Hz")
    audio_data = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio_data.extend(chunk["data"])
    with open(output_mp3, "wb") as f:  # noqa: ASYNC230
        f.write(audio_data)
    return bytes(audio_data)


def _resolve_script_file(teaser: bool, script_path: str | Path | None = None) -> Path:
    if script_path:
        candidate = Path(script_path)
        if not candidate.is_absolute():
            candidate = PROJECT_ROOT / candidate
        if not candidate.exists():
            print(f"Error: Script file not found: {candidate}", file=sys.stderr)
            sys.exit(1)
        return candidate
    target_file = SCRIPT_FILE
    if teaser:
        teaser_file = SCRIPTS_DIR / "nolan_soviet_glitch_teaser.json"
        if teaser_file.exists():
            target_file = teaser_file
    if not target_file.exists():
        target_file = SCRIPTS_DIR / "nolan_soviet_glitch.json"
    if not target_file.exists():
        candidates = list(SCRIPTS_DIR.glob("*soviet_glitch*.json"))
        if candidates:
            target_file = candidates[0]
    if not target_file.exists():
        print(f"Error: Script file not found: {SCRIPT_FILE}", file=sys.stderr)
        sys.exit(1)
    return target_file


def _resolve_narrator_lock(
    project_id: str, preferred_engine: str, voice: str
) -> tuple[Any, str | None, str]:
    """Enforces MasterVoiceRouter single-narrator lock / engine preference."""
    router = None
    target_engine = None
    try:
        from src.video.voice_router import (
            ENGINE_COSYVOICE,
            ENGINE_KOKORO_LOCAL,
            MasterVoiceRouter,
        )

        router = MasterVoiceRouter(locks_persistence_path=AUDIO_DIR / "narrator_locks.json", output_dir=AUDIO_DIR)
        existing_lock = router.get_lock(project_id)
        if existing_lock:
            target_engine = existing_lock.engine
            voice = existing_lock.voice_id
            print(f"🔒 Enforcing existing narrator lock for '{project_id}': {target_engine} ({voice})")
        elif preferred_engine == "kokoro":
            target_engine = ENGINE_KOKORO_LOCAL
        elif preferred_engine == "cosyvoice":
            target_engine = ENGINE_COSYVOICE
            voice = "cosyvoice_instruct"
    except Exception as e:  # noqa: BLE001
        print(f"Voice router lock warning: {e}")
    return router, target_engine, voice


def _init_kokoro_runtime() -> Any | None:
    onnx_path = MODEL_DIR / "kokoro-v0_19.onnx"
    voices_path = MODEL_DIR / "voices.bin"
    if onnx_path.is_file() and voices_path.is_file():
        try:
            from kokoro_onnx import Kokoro

            kokoro = Kokoro(str(onnx_path), str(voices_path))
            print("✅ Initialized Kokoro-82M ONNX local neural runtime.")
            return kokoro
        except Exception as e:  # noqa: BLE001
            print(f"⚠️ Kokoro ONNX init warning: {e}. Falling back to Edge-TTS proxy.")
    return None


def _synthesize_dry_run_scene(
    scene: dict[str, Any], s_id: Any, voice: str, scene_mp3: Path
) -> float:
    print(f"  -> [Dry-Run] Simulating Scene {s_id} with voice '{voice}'...")
    if scene_mp3.exists() and scene_mp3.stat().st_size > 1000:
        dur = get_audio_duration_probe(scene_mp3)
    else:
        dur = float(scene.get("estimated_duration_sec", 12.0))
        placeholder_res = subprocess.run(  # noqa: PLW1510
            [get_ffmpeg_bin(), "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(dur), str(scene_mp3)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        if placeholder_res.returncode != 0:
            raise RuntimeError(
                f"Dry-run placeholder generation failed for scene {s_id} "
                f"(ffmpeg exit {placeholder_res.returncode})"
            )
    print(f"     [OK-DryRun] Scene {s_id}: {dur:.2f}s | Saved: {scene_mp3.name}")
    return dur


def _try_cosyvoice_scene(
    ctx: _SceneSynthesisInput, emotion: str, active_engine: str | None,
) -> tuple[str, str] | None:
    """Tier 1: CosyVoice via RunningHub. Returns (engine, voice) or None to fall through."""
    if not (active_engine == "cosyvoice" or active_engine is None):
        return None
    try:
        print(f"  -> Attempting Tier 1: CosyVoice via RunningHub for Scene {ctx.s_id}...")
        from src.factory.runninghub_bot import run_narration_bot

        res = run_narration_bot(script=ctx.text, emotion=emotion, speed=ctx.speed)
        saved_files = res.get("saved_files", [])
        if not saved_files:
            raise RuntimeError("CosyVoice workflow returned empty saved_files")
        cosy_file = Path(saved_files[-1])
        if not cosy_file.exists() or cosy_file.stat().st_size < 1000:
            raise RuntimeError(f"CosyVoice audio output invalid: {cosy_file}")
        shutil.copy2(cosy_file, ctx.scene_raw)
        print(f"     ✅ Scene {ctx.s_id} generated via CosyVoice (RunningHub)!")
        return "cosyvoice", "cosyvoice_instruct"
    except Exception as e:  # noqa: BLE001
        if active_engine == "cosyvoice":
            raise RuntimeError(f"LOCKED NARRATOR FAILURE: Locked CosyVoice failed on Scene {ctx.s_id}: {e}")
        print(f"     ⚠️ CosyVoice unavailable ({e}). Falling back to Tier 2: Kokoro-82M ONNX local...")
        return None


def _synthesize_kokoro_or_edge_scene(
    ctx: _SceneSynthesisInput, kokoro: Any,
) -> tuple[str, str]:
    """Tier 2 (Kokoro ONNX) with Tier 3 (Edge-TTS proxy) fallback."""
    if kokoro is not None:
        print(f"  -> Generating Scene {ctx.s_id} via Kokoro-82M ONNX ({ctx.voice})...")
        import soundfile as sf

        lang = "en-gb" if ctx.voice.startswith("b") else "en-us"
        samples, sr = kokoro.create(ctx.text, voice=ctx.voice, speed=ctx.speed, lang=lang)
        sf.write(str(ctx.scene_raw), samples, sr)
        print(f"     ✅ Scene {ctx.s_id} generated via Kokoro-82M ONNX ({ctx.voice})")
        return "kokoro_local", ctx.voice

    # Tier 3: Edge-TTS Proxy
    scene_edge_raw = ctx.raw_dir / f"scene_{ctx.s_id}_edge_raw.mp3"
    if not ctx.scene_mp3.exists() or ctx.scene_mp3.stat().st_size < 1000:
        asyncio.run(generate_scene_edge_fallback(ctx.text, scene_edge_raw))
        try:
            master_audio(scene_edge_raw, ctx.scene_mp3)
        except Exception:  # noqa: BLE001
            shutil.copy2(scene_edge_raw, ctx.scene_mp3)
    return "edge_tts", "en-GB-RyanNeural"


def _establish_narrator_lock(
    router: Any,
    project_id: str,
    active_engine: str | None,
    engine_used: str | None,
    voice_used: str,
) -> str | None:
    # On Scene 1, establish single-narrator lock for the rest of the documentary
    if active_engine is None and engine_used:
        if router:
            router.lock_narrator(project_id, engine_used, voice_used)
            print(f"🔒 Locked documentary narrator for '{project_id}' to {engine_used} ({voice_used})")
        return engine_used
    return active_engine


def _record_scene_completion(router: Any, project_id: str, s_id: Any) -> None:
    if not router:
        return
    try:
        l = router.get_lock(project_id)
        if l and f"scene_{s_id}" not in l.scenes_completed:
            l.scenes_completed.append(f"scene_{s_id}")
            router._save_locks()
    except Exception as _exc_imp24:  # noqa: BLE001
        logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)


def _master_scene_audio(
    scene_raw: Path, scene_mastered: Path, scene_mp3: Path, scene: dict[str, Any]
) -> float:
    master_audio(scene_raw, scene_mastered)
    master_audio(scene_raw, scene_mp3)
    dur = get_audio_duration_probe(scene_mp3)
    if dur <= 0.0:
        dur = float(scene.get("estimated_duration_sec", 12.0))
    return dur


def _process_scene(scene: dict[str, Any], ctx: _SceneProcessContext) -> str | None:
    """Synthesizes one scene; returns the active narrator engine for the next."""
    s_id = scene["scene_id"]
    text = scene["audio_text"]
    emotion = scene.get("cosyvoice_instruct", "Speak with controlled urgency, deep baritone documentary tone.")

    raw_dir = AUDIO_DIR / "raw"
    scene_raw = raw_dir / f"scene_{s_id}_raw.wav"
    scene_mastered = AUDIO_DIR / f"scene_{s_id}.wav"
    scene_mp3 = AUDIO_DIR / f"scene_{s_id}.mp3"

    if ctx.dry_run:
        dur = _synthesize_dry_run_scene(scene, s_id, ctx.voice, scene_mp3)
        ctx.durations.append(dur)
        ctx.scene_mastered_files.append(scene_mp3)
        return ctx.active_engine

    # Real synthesis with CosyVoice-first -> Kokoro fallback hierarchy
    synth = _SceneSynthesisInput(
        s_id=s_id, text=text, voice=ctx.voice, speed=ctx.speed,
        scene_raw=scene_raw, scene_mp3=scene_mp3, raw_dir=raw_dir,
    )
    tier1 = _try_cosyvoice_scene(synth, emotion, ctx.active_engine)
    if tier1 is not None:
        engine_used, voice_used = tier1
    else:
        engine_used, voice_used = _synthesize_kokoro_or_edge_scene(synth, ctx.kokoro)

    ctx.active_engine = _establish_narrator_lock(
        ctx.router, ctx.project_id, ctx.active_engine, engine_used, voice_used
    )
    dur = _master_scene_audio(scene_raw, scene_mastered, scene_mp3, scene)
    ctx.durations.append(dur)
    ctx.scene_mastered_files.append(scene_mp3)
    _record_scene_completion(ctx.router, ctx.project_id, s_id)
    print(f"     [OK] Scene {s_id}: {dur:.2f}s | Saved: {scene_mp3.name}")
    return ctx.active_engine


def _master_full_intro_kokoro(ctx: _IntroMasterContext) -> None:
    import soundfile as sf

    lang = "en-gb" if ctx.voice.startswith("b") else "en-us"
    full_samples, full_sr = ctx.kokoro.create(ctx.full_text, voice=ctx.voice, speed=ctx.speed, lang=lang)
    sf.write(str(ctx.full_raw), full_samples, full_sr)
    master_audio(ctx.full_raw, ctx.full_wav)
    master_audio(ctx.full_raw, ctx.full_mp3)
    shutil.copy2(ctx.full_wav, ctx.generic_wav)
    shutil.copy2(ctx.full_mp3, ctx.generic_mp3)


def _synthesize_full_intro(req: _IntroSynthesisRequest) -> tuple[Path, Path, Path]:
    """Synthesizes and masters the full combined intro; returns (wav, mp3, srt)."""
    full_raw = req.raw_dir / f"pilot_{req.voice}_full_raw.wav"
    full_wav = AUDIO_DIR / f"pilot_{req.voice}_mastered.wav"
    full_mp3 = AUDIO_DIR / f"pilot_{req.voice}_mastered.mp3"
    full_srt = SUBS_DIR / f"pilot_{req.voice}_full.srt"

    # Also keep standard generic filenames for downstream editors
    generic_wav = AUDIO_DIR / "pilot_intro_mastered.wav"
    generic_mp3 = AUDIO_DIR / "pilot_intro_full.mp3"
    generic_srt = SUBS_DIR / "pilot_intro_full.srt"

    print(f"\n  -> Synthesizing and mastering full documentary intro ({req.voice})...")
    if req.dry_run and full_mp3.exists() and full_mp3.stat().st_size > 1000:
        print(f"     [OK-DryRun] Full intro master already exists: {full_mp3.name}")
    elif req.kokoro is not None and not req.dry_run:
        _master_full_intro_kokoro(_IntroMasterContext(
            full_text=req.full_text, voice=req.voice, speed=req.speed, kokoro=req.kokoro,
            full_raw=full_raw, full_wav=full_wav, full_mp3=full_mp3,
            generic_wav=generic_wav, generic_mp3=generic_mp3,
        ))
    elif not req.dry_run:
        full_edge_raw = req.raw_dir / "pilot_full_edge_raw.mp3"
        asyncio.run(generate_scene_edge_fallback(req.full_text, full_edge_raw))
        try:
            master_audio(full_edge_raw, full_mp3)
        except Exception:  # noqa: BLE001
            shutil.copy2(full_edge_raw, full_mp3)
        shutil.copy2(full_mp3, generic_mp3)

    # Subtitles
    generate_srt(req.scenes, req.durations, full_srt)
    shutil.copy2(full_srt, generic_srt)
    return full_wav, full_mp3, full_srt


def _print_pipeline_summary(summary: _PipelineSummary) -> None:
    print("\n✅ Broadcast Narration Pipeline Complete!")
    print(f"   Voice: {summary.voice}")
    print(f"   Master WAV (24-bit 48kHz): {summary.full_wav}")
    print(f"   Master MP3 (320kbps): {summary.full_mp3}")
    print(f"   Subtitles SRT: {summary.full_srt}")
    print(f"   Total Duration: {sum(summary.durations):.2f}s across {summary.scenes_count} scenes")


def _normalize_scene(scene: dict[str, Any], index: int) -> dict[str, Any]:
    normalized = dict(scene)
    if not normalized.get("audio_text"):
        normalized["audio_text"] = (
            normalized.get("narracao_ptbr")
            or normalized.get("narration")
            or normalized.get("text")
            or ""
        )
    if "scene" not in normalized:
        normalized["scene"] = index
    if not normalized.get("scene_id"):
        scene_num = normalized.get("scene", index)
        normalized["scene_id"] = f"scene_{int(scene_num):02d}"
    if "estimated_duration_sec" not in normalized and normalized.get("duracao_sec"):
        normalized["estimated_duration_sec"] = float(normalized["duracao_sec"])
    return normalized


def _load_pipeline_context(
    teaser: bool, preferred_engine: str, voice: str, speed: float, script_path: str | Path | None = None,
) -> tuple[list[dict[str, Any]], Any, str | None, str, str]:
    """Loads the script, resolves the narrator lock, and applies teaser slicing."""
    target_file = _resolve_script_file(teaser, script_path=script_path)
    with open(target_file, "r", encoding="utf-8") as f:
        script_data = json.load(f)
    project_id = script_data.get("project_id") or script_data.get("episode_id") or "pilot_soviet_glitch"
    # Enforce MasterVoiceRouter and Single-Narrator Lock
    router, target_engine, voice = _resolve_narrator_lock(project_id, preferred_engine, voice)
    scenes = [_normalize_scene(s, i) for i, s in enumerate(script_data.get("scenes", []), start=1) if isinstance(s, dict)]
    if teaser:
        scenes = scenes[:3]
    print(f"Loaded script: {script_data.get('title')} ({len(scenes)} scenes)")
    print(f"Voice: {voice} (Speed: {speed}x) | Target Engine: {target_engine or 'CosyVoice (RunningHub) -> Kokoro-82M ONNX Fallback'}")
    return scenes, router, target_engine, voice, project_id



class PilotAudioPipelineResult(BaseModel):
    """Typed result for pilot audio pipeline (IMP-0026 slice 3)."""

    model_config = ConfigDict(extra="allow")

    voice: str
    wav: str
    mp3: str
    srt: str
    durations: list[float]

    def __getitem__(self, key: str) -> Any:
        if key in self.__class__.model_fields:
            return getattr(self, key)
        extra = self.__pydantic_extra__ or {}
        if key in extra:
            return extra[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


def run_pipeline(
    voice: str = DEFAULT_VOICE, speed: float = DEFAULT_SPEED, dry_run: bool = False,
    teaser: bool = False, preferred_engine: str = "cosyvoice", script_path: str | Path | None = None,
) -> PilotAudioPipelineResult:
    """Executes full pilot audio synthesis, broadcast mastering, and SRT generation."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    SUBS_DIR.mkdir(parents=True, exist_ok=True)

    scenes, router, target_engine, voice, project_id = _load_pipeline_context(
        teaser, preferred_engine, voice, speed, script_path=script_path
    )

    kokoro = _init_kokoro_runtime()

    raw_dir = AUDIO_DIR / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    full_text_parts = []
    durations: list[float] = []
    scene_mastered_files: list[Path] = []

    active_engine = target_engine

    # Synthesize individual scenes
    for scene in scenes:
        full_text_parts.append(scene["audio_text"])
        active_engine = _process_scene(scene, _SceneProcessContext(
            voice=voice, speed=speed, dry_run=dry_run, kokoro=kokoro, active_engine=active_engine,
            router=router, project_id=project_id, durations=durations, scene_mastered_files=scene_mastered_files,
        ))

    # Synthesize Full Combined Intro
    full_wav, full_mp3, full_srt = _synthesize_full_intro(_IntroSynthesisRequest(
        voice=voice, speed=speed, dry_run=dry_run, kokoro=kokoro, full_text=" ".join(full_text_parts),
        raw_dir=raw_dir, scenes=scenes, durations=durations,
    ))
    _print_pipeline_summary(_PipelineSummary(
        voice=voice, full_wav=full_wav, full_mp3=full_mp3, full_srt=full_srt,
        durations=durations, scenes_count=len(scenes),
    ))
    return PilotAudioPipelineResult(voice=voice, wav=str(full_wav), mp3=str(full_mp3), srt=str(full_srt), durations=durations)


def main() -> None:
    parser = argparse.ArgumentParser(description="DarkFactory Pilot Audio Engine")
    parser.add_argument("--voice", type=str, default=DEFAULT_VOICE, help=f"Kokoro voice ID (default: {DEFAULT_VOICE}, or bm_lewis, am_adam)")
    parser.add_argument("--speed", type=float, default=DEFAULT_SPEED, help=f"Playback speed (default: {DEFAULT_SPEED})")
    parser.add_argument("--dry-run", action="store_true", help="Simulate fast audio generation using existing stems or silent plates")
    parser.add_argument("--teaser", action="store_true", help="Synthesize only 3-scene teaser")
    parser.add_argument("--engine", type=str, choices=["cosyvoice", "kokoro"], default="cosyvoice", help="Preferred TTS engine: cosyvoice (RunningHub Tier 1 with Kokoro fallback) or kokoro (direct local ONNX)")
    parser.add_argument("--script", type=str, default="", help="Path to script/shotlist JSON (defaults to pilot soviet glitch script)")
    args = parser.parse_args()

    run_pipeline(
        voice=args.voice,
        speed=args.speed,
        dry_run=args.dry_run,
        teaser=args.teaser,
        preferred_engine=args.engine,
        script_path=args.script or None,
    )


if __name__ == "__main__":
    main()
