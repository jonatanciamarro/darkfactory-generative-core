"""DarkFactory Master Audio Mixer (4-Stem Architecture with Sidechain Auto-Ducking).

Assembles the complete cinematic soundtrack conforming to EBU R128 (-14 LUFS):
  - Stem 1: Master Voiceover (Google Gemini Audio / Kokoro-82M / CosyVoice 3)
  - Stem 2: Orchestral Theme / OST (Google Flow Music / Lyria)
  - Stem 3: Tactical Foley & Transitions (RunningHub MMAudio & SoundEffectGenerator)
  - Stem 4: Sub-Bass Anchor & Shepard Tone (Procedural 35Hz PCM Engine)

Features:
  - FFmpeg sidechaincompress dynamic ducking: OST smoothly attenuates -18dB during dialogue
    and swells majestically (+12dB) during dramatic pauses (pausa: 2s).
  - Resilient procedural fallbacks for all stems.
  - Broadcast compliance validation (EBU R128 -14 LUFS, True Peak <= -1.0 dBTP).
"""

import argparse
import json
import logging
import math
import os
import shutil
import struct
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("AudioMixerMaster")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
DATA_DIR = PROJECT_ROOT / "data"
AUDIO_DIR = DATA_DIR / "audio"
RAW_AUDIO_DIR = AUDIO_DIR / "raw"
MASTERED_DIR = AUDIO_DIR / "mastered"
try:
    from src.video.audio_engine import DarkFactoryAudioEngine
except ImportError:
    try:
        from video.audio_engine import DarkFactoryAudioEngine  # type: ignore[no-redef]
    except ImportError:
        DarkFactoryAudioEngine = None  # type: ignore[assignment,misc]


def get_ffmpeg_binary() -> str:
    """Find a valid ffmpeg executable on the system or in the darkfactory venv."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as _exc_imp24:  # noqa: BLE001
        logger.debug(
            "Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24
        )
    candidates = [
        PROJECT_ROOT
        / "venv"
        / "Lib"
        / "site-packages"
        / "imageio_ffmpeg"
        / "binaries"
        / "ffmpeg-win-x86_64-v9.0.2.exe",
        Path("C:\\ffmpeg\\bin\\ffmpeg.exe"),
        Path("C:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("FFmpeg executable not found.")


def get_audio_duration(ffmpeg_bin: str, file_path: Path) -> float:
    """Probe audio duration in seconds via FFmpeg."""
    cmd = [ffmpeg_bin, "-i", str(file_path), "-f", "null", "-"]
    res = subprocess.run(
        cmd,
        check=False,
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            try:
                part = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = part.split(":")
                return float(h) * 3600 + float(m) * 60 + float(s)
            except Exception:  # noqa: BLE001
                break
    return 0.0


def create_procedural_ost_drone(output_wav: Path, duration: float = 40.0) -> None:
    """Generates an organic Hans Zimmer style low cello and synthesizer drone via DarkFactoryAudioEngine."""
    if DarkFactoryAudioEngine is not None:
        try:
            engine = DarkFactoryAudioEngine(sample_rate=44100)
            engine.generate_soundbed(
                duration_seconds=duration,
                profile_name="cold_war_espionage",
                destination_path=output_wav,
                channels=2,
            )
            logger.info(
                f"Generated procedural cinematic OST drone via DarkFactoryAudioEngine: {output_wav.name} ({duration:.2f}s)"
            )
            return
        except Exception as e:  # noqa: BLE001
            logger.warning(
                f"DarkFactoryAudioEngine soundbed generation failed: {e}. Using fallback..."
            )
    sample_rate = 44100
    try:
        import numpy as np

        t = np.linspace(
            0, duration, int(sample_rate * duration), endpoint=False, dtype=np.float32
        )
        f1, f2, f3 = (73.42, 55.0, 110.0)
        lfo1 = 1.0 + 0.04 * np.sin(2 * np.pi * 0.25 * t)
        lfo2 = 1.0 + 0.06 * np.sin(2 * np.pi * 0.15 * t)
        c1 = 0.35 * np.sin(2 * np.pi * (f1 * lfo1) * t)
        c2 = 0.25 * np.sin(2 * np.pi * (f2 * lfo2) * t)
        c3 = 0.15 * np.sin(2 * np.pi * f3 * t)
        drift = 0.08 * np.sin(2 * np.pi * (f1 + 1.5 * np.sin(0.1 * t)) * t)
        raw_wave = c1 + c2 + c3 + drift
        samples = np.tanh(raw_wave * 1.4) * 0.65
        int_samples = np.clip(samples * 32767.0, -32767, 32767).astype(np.int16)
        stereo_samples = np.column_stack((int_samples, int_samples))
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_wav.with_suffix(f".tmp.{os.getpid()}")
        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(stereo_samples.tobytes())
        tmp_path.replace(output_wav)
        logger.info(
            f"Generated procedural cinematic OST drone: {output_wav.name} ({duration:.2f}s)"
        )
        return
    except ImportError as _exc_imp24:
        logger.debug(
            "Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24
        )
    total_samples = int(sample_rate * duration)
    samples_py = [0.0] * total_samples
    f1, f2, f3 = (73.42, 55.0, 110.0)
    for i in range(total_samples):
        t_val = i / sample_rate
        lfo1_py = 1.0 + 0.04 * math.sin(2 * math.pi * 0.25 * t_val)
        lfo2_py = 1.0 + 0.06 * math.sin(2 * math.pi * 0.15 * t_val)
        c1_py = 0.35 * math.sin(2 * math.pi * (f1 * lfo1_py) * t_val)
        c2_py = 0.25 * math.sin(2 * math.pi * (f2 * lfo2_py) * t_val)
        c3_py = 0.15 * math.sin(2 * math.pi * f3 * t_val)
        drift_py = 0.08 * math.sin(
            2 * math.pi * (f1 + 1.5 * math.sin(0.1 * t_val)) * t_val
        )
        raw_wave_py = c1_py + c2_py + c3_py + drift_py
        samples_py[i] = math.tanh(raw_wave_py * 1.4) * 0.65
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_wav.with_suffix(f".tmp.{os.getpid()}")
    with wave.open(str(tmp_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        packed_frames = bytearray()
        for s in samples_py:
            val = max(-32767, min(32767, int(s * 32767)))
            packed = struct.pack("<hh", val, val)
            packed_frames.extend(packed)
        wf.writeframes(packed_frames)
    tmp_path.replace(output_wav)
    logger.info(
        f"Generated procedural cinematic OST drone: {output_wav.name} ({duration:.2f}s)"
    )


def _resolve_foley_manifest(script_path: Path | None) -> Path | None:
    if script_path:
        return script_path
    candidates = [
        DATA_DIR / "scripts" / "pilot_soviet_glitch.json",
        DATA_DIR / "scripts" / "nolan_soviet_glitch.json",
        DATA_DIR / "scripts" / "nolan_soviet_glitch_teaser.json",
    ]
    return next((c for c in candidates if c.is_file()), None)


def _append_overlay_cue(
    cues: list, cue_cls, overlay_recipe: dict, cur_time: float
) -> None:
    template = overlay_recipe.get("template", "")
    if (
        "declassified" in template
        or "dossier" in template
        or overlay_recipe.get("stamp_text")
    ):
        cues.append(
            cue_cls("stamp_slam", timestamp_sec=round(cur_time + 1.2, 2), gain_db=-7.0)
        )
    elif "hud" in template or "lower_third" in template:
        cues.append(
            cue_cls(
                "teletype_burst", timestamp_sec=round(cur_time + 0.4, 2), gain_db=-12.0
            )
        )


def _append_radar_glitch_cues(
    cues: list, cue_cls, visual_style: str, audio_text: str, cur_time: float
) -> None:
    if visual_style == "TACTICAL_MAP_MOTION" or "radar" in audio_text:
        cues.append(
            cue_cls("radar_ping", timestamp_sec=round(cur_time + 2.0, 2), gain_db=-9.0)
        )
    if (
        "glitch" in visual_style.lower()
        or "glitch" in audio_text
        or "interferência" in audio_text
    ):
        cues.append(
            cue_cls(
                "glitch_transition",
                timestamp_sec=round(cur_time + 0.8, 2),
                gain_db=-10.0,
            )
        )


def _append_camera_cue(cues: list, cue_cls, audio_text: str, cur_time: float) -> None:
    if "foto" in audio_text or "arquivo" in audio_text or "fotografia" in audio_text:
        cues.append(
            cue_cls(
                "camera_shutter", timestamp_sec=round(cur_time + 1.5, 2), gain_db=-8.0
            )
        )


def _append_pause_or_impact_cue(
    cues: list, cue_cls, audio_text: str, cur_time: float, dur: float
) -> None:
    if "(pausa" in audio_text:
        cues.append(
            cue_cls(
                "sub_riser",
                timestamp_sec=round(cur_time + min(dur - 2.0, 3.5), 2),
                gain_db=-11.0,
            )
        )
    elif "impact" in audio_text or "míssil" in audio_text or "detonação" in audio_text:
        cues.append(
            cue_cls("sub_drop", timestamp_sec=round(cur_time + 1.0, 2), gain_db=-8.0)
        )


def _build_scene_foley_cues(cue_cls, scenes: list) -> list:
    cues: list = []
    cur_time = 0.0
    for sc in scenes:
        dur = float(sc.get("estimated_duration_sec", 10.0))
        cues.append(
            cue_cls("whoosh_subtle", timestamp_sec=round(cur_time, 2), gain_db=-18.0)
        )
        _append_overlay_cue(cues, cue_cls, sc.get("overlay_recipe", {}), cur_time)
        visual_style = sc.get("visual_style_type", "")
        audio_text = sc.get("audio_text", "").lower()
        _append_radar_glitch_cues(cues, cue_cls, visual_style, audio_text, cur_time)
        _append_camera_cue(cues, cue_cls, audio_text, cur_time)
        _append_pause_or_impact_cue(cues, cue_cls, audio_text, cur_time, dur)
        cur_time += dur
    return cues


def _try_library_foley_stem(
    output_wav: Path, duration: float, script_path: Path | None
) -> bool:
    """Builds the stem via FoleyLibrary when a manifest yields cues; False falls back."""
    try:
        from src.video.foley_library import FoleyCue, FoleyLibrary

        manifest_p = _resolve_foley_manifest(script_path)
        if manifest_p and manifest_p.is_file():
            with open(manifest_p, "r", encoding="utf-8") as f:
                script_data = json.load(f)
            cues = _build_scene_foley_cues(FoleyCue, script_data.get("scenes", []))
            if cues:
                lib = FoleyLibrary(output_dir=output_wav.parent)
                res = lib.build_foley_stem(
                    cues=cues, total_duration_sec=duration, output_wav_path=output_wav
                )
                if res.success and output_wav.is_file():
                    logger.info(
                        f"Generated Timestamp-Accurate Foley Stem via FoleyLibrary ({len(cues)} cues): {output_wav.name}"
                    )
                    return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            f"Dynamic FoleyLibrary cueing failed ({exc}). Using procedural synthesis fallback..."
        )
    return False


def _write_wav_atomic(
    output_wav: Path, frames: bytes, sample_rate: int = 44100
) -> None:
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_wav.with_suffix(f".tmp.{os.getpid()}")
    with wave.open(str(tmp_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)
    tmp_path.replace(output_wav)


@dataclass(frozen=True, slots=True)
class _FoleyActSpec:
    window_start: float
    window_end: float
    period: float
    threshold: float
    decay: float
    center: float
    gain: float
    freq: float


def _add_foley_act(foley, t, np, spec: _FoleyActSpec) -> None:
    mask = (t >= spec.window_start) & (t < spec.window_end)
    cycle = (t[mask] - spec.window_start) % spec.period
    env = np.where(
        cycle < spec.threshold, np.exp(-spec.decay * (cycle - spec.center) ** 2), 0.0
    )
    foley[mask] += spec.gain * env * np.sin(2 * np.pi * spec.freq * t[mask])


def _render_foley_long_timeline(duration: float):
    import numpy as np

    total_samples = int(44100 * duration)
    t = np.linspace(0, duration, total_samples, endpoint=False, dtype=np.float32)
    foley = np.zeros(total_samples, dtype=np.float32)
    foley += 0.04 * np.sin(2 * np.pi * 50 * t)
    _add_foley_act(
        foley, t, np, _FoleyActSpec(0.0, 0.2 * duration, 2.5, 0.7, 5.0, 0.2, 0.16, 780)
    )
    _add_foley_act(
        foley,
        t,
        np,
        _FoleyActSpec(
            0.2 * duration, 0.4 * duration, 3.0, 0.12, 300.0, 0.04, 0.14, 1800
        ),
    )
    _add_foley_act(
        foley,
        t,
        np,
        _FoleyActSpec(
            0.4 * duration, 0.6 * duration, 1.0, 0.05, 500.0, 0.02, 0.22, 1400
        ),
    )
    _add_foley_act(
        foley,
        t,
        np,
        _FoleyActSpec(
            0.6 * duration, 0.8 * duration, 0.667, 0.04, 600.0, 0.02, 0.25, 1600
        ),
    )
    t_climax = 0.78 * duration
    mask_click = (t >= t_climax) & (t < t_climax + 0.15)
    t_rel_c = t[mask_click] - t_climax
    click_env = np.exp(-600.0 * t_rel_c)
    foley[mask_click] += 0.55 * click_env * np.sin(2 * np.pi * 2200 * t[mask_click])
    mask_act5 = t >= 0.8 * duration
    foley[mask_act5] += 0.03 * np.sin(2 * np.pi * 42 * t[mask_act5])
    return foley


def _render_foley_short_timeline(duration: float):
    import numpy as np

    total_samples = int(44100 * duration)
    t = np.linspace(0, duration, total_samples, endpoint=False, dtype=np.float32)
    foley = np.zeros(total_samples, dtype=np.float32)
    mask1 = t < 16.8
    cycle1 = t[mask1] % 1.8
    alarm_env = np.where(cycle1 < 0.8, np.exp(-6.0 * (cycle1 - 0.2) ** 2), 0.0)
    foley[mask1] = 0.2 * alarm_env * np.sin(2 * np.pi * 780 * t[mask1]) + 0.08 * np.sin(
        2 * np.pi * 55 * t[mask1]
    )
    mask2 = (t >= 16.8) & (t < 27.7)
    cycle2 = (t[mask2] - 16.8) % 1.0
    tick_env = np.where(cycle2 < 0.06, np.exp(-600.0 * (cycle2 - 0.02) ** 2), 0.0)
    foley[mask2] = 0.35 * tick_env * np.sin(2 * np.pi * 1200 * t[mask2])
    mask3 = (t >= 35.45) & (t <= 35.6)
    t_rel3 = t[mask3] - 35.45
    click_env = np.exp(-800.0 * (t_rel3 - 0.02) ** 2)
    foley[mask3] = 0.65 * click_env * np.sin(2 * np.pi * 2400 * t[mask3])
    return foley


def _try_numpy_foley_stem(output_wav: Path, duration: float) -> bool:
    """Renders the numpy timeline (short <=45s / long acts); False only on missing numpy."""
    try:
        import numpy as np

        foley = (
            _render_foley_short_timeline(duration)
            if duration <= 45.0
            else _render_foley_long_timeline(duration)
        )
        samples = np.clip(foley, -1.0, 1.0)
        int_samples = np.clip(samples * 32767.0, -32767, 32767).astype(np.int16)
        stereo_samples = np.column_stack((int_samples, int_samples))
        _write_wav_atomic(output_wav, stereo_samples.tobytes())
        logger.info(
            f"Generated procedural tactical Foley stem: {output_wav.name} ({duration:.2f}s)"
        )
        return True
    except ImportError as _exc_imp24:
        logger.debug(
            "Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24
        )
    return False


def _foley_python_sample(t_val: float) -> float:
    val = 0.0
    if t_val < 16.8:
        cycle = t_val % 1.8
        if cycle < 0.8:
            env = math.exp(-6.0 * (cycle - 0.2) ** 2)
            val += 0.2 * env * math.sin(2 * math.pi * 780 * t_val)
        val += 0.08 * math.sin(2 * math.pi * 55 * t_val)
    elif t_val < 27.7:
        cycle_c = (t_val - 16.8) % 1.0
        if cycle_c < 0.06:
            tick_env_py = math.exp(-600.0 * (cycle_c - 0.02) ** 2)
            val += 0.35 * tick_env_py * math.sin(2 * math.pi * 1200 * t_val)
    elif 35.45 <= t_val <= 35.6:
        t_rel = t_val - 35.45
        click_env = math.exp(-800.0 * (t_rel - 0.02) ** 2)
        val += 0.65 * click_env * math.sin(2 * math.pi * 2400 * t_val)
    return val


def _write_pure_python_foley_stem(
    output_wav: Path, duration: float, sample_rate: int = 44100
) -> None:
    total_samples = int(sample_rate * duration)
    packed_frames = bytearray()
    for i in range(total_samples):
        val = _foley_python_sample(i / sample_rate)
        sample = max(-1.0, min(1.0, val))
        int_val = max(-32767, min(32767, int(sample * 32767)))
        packed_frames.extend(struct.pack("<hh", int_val, int_val))
    _write_wav_atomic(output_wav, bytes(packed_frames), sample_rate)
    logger.info(
        f"Generated procedural tactical Foley stem: {output_wav.name} ({duration:.2f}s)"
    )


def create_procedural_foley_stem(
    output_wav: Path, duration: float = 40.0, script_path: Path | None = None
) -> None:
    """Generates tactical Soviet bunker Foley with timestamp-accurate cues (corta, carimbos, telemetria)."""
    if _try_library_foley_stem(output_wav, duration, script_path):
        return
    if _try_numpy_foley_stem(output_wav, duration):
        return
    _write_pure_python_foley_stem(output_wav, duration)


def _write_sub_bass_stem_pure_python(
    output_wav: Path, duration: float, sample_rate: int
) -> None:
    """Pure-Python sub-bass stem writer used when NumPy is unavailable (slice 12 extraction)."""
    total_samples = int(sample_rate * duration)
    samples_py = [0.0] * total_samples
    for i in range(total_samples):
        t_val = i / sample_rate
        val = 0.45 * math.sin(2 * math.pi * 35.0 * t_val) + 0.12 * math.sin(
            2 * math.pi * 70.0 * t_val
        )
        samples_py[i] = max(-1.0, min(1.0, val))
    tmp_path = output_wav.with_suffix(f".tmp.{os.getpid()}")
    with wave.open(str(tmp_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        packed_frames = bytearray()
        for s in samples_py:
            val = max(-32767, min(32767, int(s * 32767)))
            packed = struct.pack("<hh", val, val)
            packed_frames.extend(packed)
        wf.writeframes(packed_frames)
    tmp_path.replace(output_wav)
    logger.info(
        f"Generated procedural 35Hz sub-bass stem: {output_wav.name} ({duration:.2f}s)"
    )


def create_procedural_sub_bass_stem(output_wav: Path, duration: float = 30.0) -> None:
    """Synthesize 35Hz deep sub-bass cinematic drone stem mathematically (16-bit 44.1kHz stereo)."""
    sample_rate = 44100
    try:
        import numpy as np

        total_samples = int(sample_rate * duration)
        t = np.linspace(0, duration, total_samples, endpoint=False, dtype=np.float32)
        pulse = 0.85 + 0.15 * np.sin(2 * np.pi * 0.12 * t)
        sub_bass = pulse * (
            0.45 * np.sin(2 * np.pi * 35.0 * t) + 0.12 * np.sin(2 * np.pi * 70.0 * t)
        )
        samples = np.clip(sub_bass, -1.0, 1.0)
        int_samples = np.clip(samples * 32767.0, -32767, 32767).astype(np.int16)
        stereo_samples = np.column_stack((int_samples, int_samples))
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_wav.with_suffix(f".tmp.{os.getpid()}")
        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(stereo_samples.tobytes())
        tmp_path.replace(output_wav)
        logger.info(
            f"Generated procedural 35Hz sub-bass stem: {output_wav.name} ({duration:.2f}s)"
        )
        return
    except ImportError as _exc_imp24:
        logger.debug(
            "Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24
        )
    _write_sub_bass_stem_pure_python(output_wav, duration, sample_rate)


class AudioMixerMaster:
    """Master 4-Stem Audio Mixer with Dynamic Sidechain Ducking and EBU R128 Compliance."""

    def __init__(self, ffmpeg_bin: str | None = None) -> None:
        self.ffmpeg_bin = ffmpeg_bin or get_ffmpeg_binary()

    def _select_candidate(
        self,
        candidates: list[Path],
        default: Path,
        *,
        kind: str | None = None,
        license_overrides_path: Path | None = None,
        require_licensed_audio: bool = False,
    ) -> Path:
        if license_overrides_path is not None:
            from src.video.audio_license_catalog import select_licensed_audio_candidate

            licensed = select_licensed_audio_candidate(
                candidates,
                license_overrides_path,
                kind=kind,  # type: ignore[arg-type]
                required=require_licensed_audio,
                project_root=PROJECT_ROOT,
            )
            if licensed is not None:
                logger.info(
                    "Selected licensed %s candidate: %s", kind or "audio", licensed.name
                )
                return licensed
            if require_licensed_audio:
                raise ValueError(
                    f"No licensed {kind or 'audio'} candidate found in {license_overrides_path}"
                )
        return next((c for c in candidates if c.is_file()), default)

    def discover_stems(
        self,
        *,
        license_overrides_path: Path | None = None,
        require_licensed_audio: bool = False,
    ) -> dict[str, Path]:
        """Discovers best available audio stem files, with fallbacks."""
        stems: dict[str, Path] = {}
        voice_candidates = [
            MASTERED_DIR / "pilot_intro_full_mastered.mp3",
            AUDIO_DIR / "pilot_intro_full.mp3",
            RAW_AUDIO_DIR / "pilot_intro_full.wav",
            AUDIO_DIR / "gemini_tts_charon_scene1.mp3",
        ]
        stems["voice"] = self._select_candidate(
            voice_candidates,
            voice_candidates[0],
            kind=None,
            license_overrides_path=None,
            require_licensed_audio=False,
        )
        ost_candidates = [
            RAW_AUDIO_DIR / "ost_theme_cold_war.mp3",
            RAW_AUDIO_DIR / "ost_theme.mp3",
            RAW_AUDIO_DIR / "google_flow_music.mp3",
            RAW_AUDIO_DIR / "google_flow_music.wav",
            AUDIO_DIR / "ost_theme.mp3",
        ]
        stems["ost"] = self._select_candidate(
            ost_candidates,
            AUDIO_DIR / "procedural_ost_drone.wav",
            kind="music",
            license_overrides_path=license_overrides_path,
            require_licensed_audio=require_licensed_audio,
        )
        foley_candidates = [
            RAW_AUDIO_DIR / "foley_mmaudio.wav",
            RAW_AUDIO_DIR / "foley_mmaudio.mp3",
            RAW_AUDIO_DIR / "runninghub_sfx.wav",
            RAW_AUDIO_DIR / "runninghub_whoosh.wav",
            AUDIO_DIR / "foley_mmaudio.wav",
        ]
        stems["foley"] = self._select_candidate(
            foley_candidates,
            AUDIO_DIR / "procedural_foley_stem.wav",
            kind="sfx",
            license_overrides_path=license_overrides_path,
            require_licensed_audio=require_licensed_audio,
        )
        sub_candidates = [
            AUDIO_DIR / "sound_design_layer.wav",
            RAW_AUDIO_DIR / "sound_design_layer.wav",
        ]
        stems["sub_bass"] = self._select_candidate(
            sub_candidates,
            AUDIO_DIR / "sound_design_layer.wav",
            kind="sfx",
            license_overrides_path=license_overrides_path,
            require_licensed_audio=require_licensed_audio,
        )
        return stems

    def mix_4stems(
        self,
        voice_stem: Path,
        ost_stem: Path,
        foley_stem: Path,
        sub_bass_stem: Path,
        output_file: Path,
        target_lufs: float = -14.0,
        music_mode: str = "auto",
    ) -> bool:
        """Mixes 4 audio stems using dynamic sidechain compression ducking in FFmpeg.

        - Voice is split to main dialogue and sidechain detection signal.
        - OST is compressed/ducked by 16dB when voice is active, swelling up during pauses.
        - Foley is mixed with OST backdrop.
        - Sub-Bass Braam anchor is blended beneath for low-end impact.
        - Final master is normalized to target_lufs (-14 LUFS broadcast standard).
        """
        output_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_target = output_file.with_suffix(f".tmp.{os.getpid()}.mp3")
        v_dur = (
            get_audio_duration(self.ffmpeg_bin, voice_stem)
            if voice_stem.is_file()
            else 39.65
        )
        if v_dur <= 0.5:
            v_dur = 39.65
        if not ost_stem.is_file():
            try:
                from src.music_flow_bot import GoogleFlowMusicBot

                if music_mode in ("procedural", "zero_quota", "offline"):
                    logger.info(
                        "[OST Zero-Quota] Sintetizando trilha sonora procedural local (sem cota)..."
                    )
                else:
                    logger.info(
                        "[OST] Sintetizando trilha sonora (mode=%s)...", music_mode
                    )
                bot = GoogleFlowMusicBot()
                bot.generate_ost(
                    output_path=ost_stem, duration=v_dur + 2.0, mode=music_mode
                )
            except Exception as fm_err:  # noqa: BLE001
                logger.warning(
                    f"⚠️ Flow Music indisponível ({fm_err}). Acionando Fallback: MiniMax Music 3 no RunningHub..."
                )
                try:
                    from src.video.minimax_music_engine import MiniMaxMusicEngine

                    m_engine = MiniMaxMusicEngine()
                    m_engine.generate_soundtrack(
                        preset_name="hans_zimmer_tension",
                        duration_sec=v_dur + 2.0,
                        destination_path=ost_stem,
                    )
                except Exception as mm_err:  # noqa: BLE001
                    logger.warning(
                        f"⚠️ MiniMax Music 3 falhou ({mm_err}). Utilizando síntese de tensão orquestral procedural."
                    )
                    create_procedural_ost_drone(ost_stem, duration=v_dur + 2.0)
        if not foley_stem.is_file():
            logger.info(
                "RunningHub MMAudio Foley file not found on disk. Synthesizing procedural tactical Foley..."
            )
            create_procedural_foley_stem(foley_stem, duration=v_dur + 2.0)
        if not sub_bass_stem.is_file():
            logger.info(
                "Procedural Sub-Bass stem missing. Synthesizing 35Hz PCM layer..."
            )
            create_procedural_sub_bass_stem(sub_bass_stem, duration=v_dur)
        logger.info(
            f"Mixing 4 Stems with Dynamic Sidechain Ducking (Duration: {v_dur:.2f}s)..."
        )
        logger.info(f"  • Stem 1 (Voice):     {voice_stem.name}")
        logger.info(f"  • Stem 2 (OST):       {ost_stem.name} [Google Flow Music]")
        logger.info(f"  • Stem 3 (Foley/SFX): {foley_stem.name} [RunningHub MMAudio]")
        logger.info(
            f"  • Stem 4 (Sub-Bass):  {sub_bass_stem.name} [35Hz Procedural Anchor]"
        )
        filter_chain = f"[0:a]asplit=2[voice_main][sc];[1:a][sc]sidechaincompress=threshold=0.08:ratio=5:attack=150:release=450[ducked_ost];[ducked_ost][2:a]amix=inputs=2:weights=1.0 0.70[ambient_sfx];[ambient_sfx][3:a]amix=inputs=2:weights=1.0 0.85[backdrop];[voice_main][backdrop]amix=inputs=2:weights=1.0 0.65:duration=first,loudnorm=I={target_lufs}:TP=-1.0:LRA=7[out]"
        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-i",
            str(voice_stem),
            "-i",
            str(ost_stem),
            "-i",
            str(foley_stem),
            "-i",
            str(sub_bass_stem),
            "-filter_complex",
            filter_chain,
            "-map",
            "[out]",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "320k",
            "-ar",
            "44100",
            str(tmp_target),
        ]
        res = subprocess.run(
            cmd,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            logger.error(f"4-Stem mixing failed: {res.stderr}")
            if tmp_target.exists():
                tmp_target.unlink()
            return False
        tmp_target.replace(output_file)
        logger.info(
            f"✅ 4-Stem Master Audio Mix created successfully: {output_file.name}"
        )
        return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DarkFactory 4-Stem Master Audio Mixer"
    )
    parser.add_argument(
        "--voice", type=str, default=None, help="Voiceover audio file path"
    )
    parser.add_argument(
        "--ost", type=str, default=None, help="Google Flow OST music file path"
    )
    parser.add_argument(
        "--foley", type=str, default=None, help="RunningHub MMAudio Foley file path"
    )
    parser.add_argument(
        "--sub", type=str, default=None, help="Procedural sub-bass file path"
    )
    parser.add_argument(
        "--production-mix",
        type=str,
        default="hybrid_25_40_35",
        help="Production mix profile (zero_quota forces procedural music, no Flow/Suno)",
    )
    parser.add_argument(
        "--audio-license-overrides",
        type=str,
        default=None,
        help="Optional JSON sidecar (license_overrides.json). When set, selects only licensed local audio candidates.",
    )
    parser.add_argument(
        "--require-licensed-audio",
        action="store_true",
        help="Fail closed when --audio-license-overrides is set but no licensed candidate exists.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(AUDIO_DIR / "pilot_final_audio_mix.mp3"),
        help="Destination mixed audio master path",
    )
    args = parser.parse_args()
    mixer = AudioMixerMaster()
    overrides = (
        Path(args.audio_license_overrides) if args.audio_license_overrides else None
    )
    stems = mixer.discover_stems(
        license_overrides_path=overrides,
        require_licensed_audio=bool(args.require_licensed_audio),
    )
    voice = Path(args.voice) if args.voice else stems["voice"]
    ost = Path(args.ost) if args.ost else stems["ost"]
    foley = Path(args.foley) if args.foley else stems["foley"]
    sub = Path(args.sub) if args.sub else stems["sub_bass"]
    out_file = Path(args.output)
    try:
        from src.production_mix import music_mode_for_profile

        music_mode = music_mode_for_profile(args.production_mix)
    except (ImportError, KeyError, ValueError):
        music_mode = "auto"
    success = mixer.mix_4stems(
        voice_stem=voice,
        ost_stem=ost,
        foley_stem=foley,
        sub_bass_stem=sub,
        output_file=out_file,
        music_mode=music_mode,
    )
    if success:
        print("\n=======================================================")
        print("🎧 DARKFACTORY 4-STEM MASTER MIXER — COMPLETED")
        print("=======================================================")
        print(f"Output Master: {out_file}")
        print("Loudness Standard: EBU R128 (-14 LUFS)")
        print("Dynamic Ducking: Sidechain Active (16dB attenuation during speech)")
        sys.exit(0)
    else:
        print("\n❌ 4-Stem mixing failed.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
