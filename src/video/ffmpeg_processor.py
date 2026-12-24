"""DarkFactory Video Processing Engine using FFmpeg & FFprobe.

Provides high-performance video validation, audio stripping, transcoding (H.264 & ProRes),
poster extraction, and seamless perfect loop creation.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.executable_resolver import resolve_executable

# Reconfigure stdout/stderr to UTF-8 on Windows (ADR-01)
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001, S110
        pass

logger = logging.getLogger("FFmpegProcessor")


@dataclass
class VideoProperties:
    """Technical properties extracted from a video file via ffprobe."""

    path: Path
    width: int
    height: int
    duration_seconds: float
    fps: float
    video_codec: str
    audio_codec: str | None
    has_audio: bool
    bitrate_kbps: int
    filesize_bytes: int
    aspect_ratio: str  # e.g., "16:9", "9:16", "custom"

    @property
    def is_4k(self) -> bool:
        return (self.width >= 3840 and self.height >= 2160) or (
            self.width >= 2160 and self.height >= 3840
        )

    @property
    def is_fhd(self) -> bool:
        return (self.width >= 1920 and self.height >= 1080) or (
            self.width >= 1080 and self.height >= 1920
        )

    @property
    def is_vertical(self) -> bool:
        return self.height > self.width


def get_ffmpeg_binary() -> str:
    """Return the path to the ffmpeg executable (IMP-0020 resolver)."""
    ffmpeg_path = resolve_executable("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path
    raise FileNotFoundError("FFmpeg executable not found in system PATH.")


def get_ffprobe_binary() -> str:
    """Return the path to the ffprobe executable (IMP-0020 resolver)."""
    ffprobe_path = resolve_executable("ffprobe")
    if ffprobe_path:
        return ffprobe_path
    raise FileNotFoundError("FFprobe executable not found in system PATH.")


def _aspect_ratio_for(width: int, height: int) -> str:
    """Map dimensions to the canonical aspect-ratio label."""
    if width <= 0 or height <= 0:
        return "custom"
    ratio = width / height
    if abs(ratio - (16 / 9)) < 0.05:
        return "16:9"
    if abs(ratio - (9 / 16)) < 0.05:
        return "9:16"
    if abs(ratio - (4 / 3)) < 0.05:
        return "4:3"
    if abs(ratio - 1.0) < 0.05:
        return "1:1"
    return "custom"


def _parse_ffmpeg_duration(text: str) -> float:
    """Parse the ``Duration: HH:MM:SS.xx`` field from `ffmpeg -i` output."""
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if not match:
        return 0.0
    return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))


def probe_duration_with_ffmpeg(path: Path | str) -> float:
    """Return media duration via `ffmpeg -i` stderr; 0.0 when unparseable."""
    proc = subprocess.run(
        [get_ffmpeg_binary(), "-hide_banner", "-i", str(Path(path))],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    return _parse_ffmpeg_duration(proc.stderr or "")


def _probe_video_with_ffmpeg(path: Path) -> VideoProperties:
    """Fallback probe parsing `ffmpeg -i` stderr when ffprobe is unavailable."""
    proc = subprocess.run(
        [get_ffmpeg_binary(), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    text = proc.stderr or ""
    video_match = re.search(r"Video:\s*([A-Za-z0-9_]+).*?(\d{2,5})x(\d{2,5})", text)
    if not video_match:
        raise ValueError(f"No video stream found in {path}")
    duration_sec = _parse_ffmpeg_duration(text)
    fps = 30.0
    fps_match = re.search(r"Video:.*?(\d+(?:\.\d+)?)\s*fps", text)
    if fps_match:
        fps = float(fps_match.group(1))
    audio_match = re.search(r"Audio:\s*([A-Za-z0-9_]+)", text)
    bitrate_match = re.search(r"bitrate:\s*(\d+)\s*kb/s", text)
    width = int(video_match.group(2))
    height = int(video_match.group(3))
    return VideoProperties(
        path=path,
        width=width,
        height=height,
        duration_seconds=round(duration_sec, 2),
        fps=round(fps, 2),
        video_codec=video_match.group(1),
        audio_codec=audio_match.group(1) if audio_match else None,
        has_audio=audio_match is not None,
        bitrate_kbps=int(bitrate_match.group(1)) if bitrate_match else 0,
        filesize_bytes=path.stat().st_size,
        aspect_ratio=_aspect_ratio_for(width, height),
    )


def probe_video(video_path: Path | str) -> VideoProperties:
    """Inspect video properties via ffprobe JSON output."""
    path = Path(video_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    try:
        ffprobe_bin = get_ffprobe_binary()
    except FileNotFoundError:
        return _probe_video_with_ffmpeg(path)

    ffprobe_cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]

    try:
        res = subprocess.run(
            ffprobe_cmd, capture_output=True, text=True, check=True, timeout=15.0
        )
        info = json.loads(res.stdout)
    except subprocess.SubprocessError as e:
        logger.error(f"Failed to probe video {path}: {e}")
        raise RuntimeError(f"Error probing video {path}: {e}") from e

    video_stream: dict[str, Any] | None = None
    audio_stream: dict[str, Any] | None = None

    for stream in info.get("streams", []):
        codec_type = stream.get("codec_type")
        if codec_type == "video" and not video_stream:
            video_stream = stream
        elif codec_type == "audio" and not audio_stream:
            audio_stream = stream

    if not video_stream:
        raise ValueError(f"No video stream found in {path}")

    width = int(video_stream.get("width", 0))
    height = int(video_stream.get("height", 0))

    # FPS parsing (e.g. "30/1" or "29.97")
    r_frame_rate = video_stream.get("r_frame_rate", "30/1")
    try:
        if "/" in r_frame_rate:
            num, den = r_frame_rate.split("/")
            fps = float(num) / float(den) if float(den) != 0 else 30.0
        else:
            fps = float(r_frame_rate)
    except Exception:  # noqa: BLE001
        fps = 30.0

    # Duration parsing
    duration_str = info.get("format", {}).get("duration") or video_stream.get(
        "duration", "0"
    )
    try:
        duration_sec = float(duration_str)
    except Exception:  # noqa: BLE001
        duration_sec = 0.0

    filesize = path.stat().st_size
    bitrate_str = info.get("format", {}).get("bit_rate", "0")
    try:
        bitrate_kbps = int(int(bitrate_str) / 1000)
    except Exception:  # noqa: BLE001
        bitrate_kbps = 0

    video_codec = video_stream.get("codec_name", "unknown")
    audio_codec = audio_stream.get("codec_name") if audio_stream else None
    has_audio = audio_stream is not None

    aspect_ratio = _aspect_ratio_for(width, height)

    return VideoProperties(
        path=path,
        width=width,
        height=height,
        duration_seconds=round(duration_sec, 2),
        fps=round(fps, 2),
        video_codec=video_codec,
        audio_codec=audio_codec,
        has_audio=has_audio,
        bitrate_kbps=bitrate_kbps,
        filesize_bytes=filesize,
        aspect_ratio=aspect_ratio,
    )


def extract_poster_frame(
    video_path: Path | str,
    output_image_path: Path | str,
    time_offset_percent: float = 0.5,
) -> Path:
    """Extract a representative JPEG frame (poster) from video at time_offset_percent (default 50%)."""
    in_path = Path(video_path).resolve()
    out_path = Path(output_image_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    props = probe_video(in_path)
    seek_time = max(0.1, props.duration_seconds * time_offset_percent)

    cmd = [
        get_ffmpeg_binary(),
        "-y",
        "-ss",
        f"{seek_time:.2f}",
        "-i",
        str(in_path),
        "-vframes",
        "1",
        "-q:v",
        "2",
        str(out_path),
    ]

    res = subprocess.run(cmd, capture_output=True, timeout=20.0)  # noqa: PLW1510
    if res.returncode != 0:
        logger.error(
            f"FFmpeg poster extraction failed: {res.stderr.decode('utf-8', errors='ignore')}"
        )
        raise RuntimeError(f"Failed to extract poster frame from {in_path}")

    return out_path


def transcode_to_h264_master(
    input_path: Path | str,
    output_path: Path | str,
    crf: int = 18,
    preset: str = "medium",
    mute_audio: bool = True,
) -> Path:
    """Transcode/master video to high-quality H.264 MP4 (Rec.709, YUV420p, FastStart).

    Applies mandatory stock footage mastering:
      - Removes unwanted/noisy AI audio track (-an) if mute_audio=True
      - Conforms pixel format to standard yuv420p
      - Enables +faststart for instantaneous web streaming and agency metadata inspection
    """
    in_path = Path(input_path).resolve()
    out_path = Path(output_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    temp_out = out_path.with_suffix(f".tmp.{os.getpid()}{out_path.suffix}")

    cmd = [
        get_ffmpeg_binary(),
        "-y",
        "-threads",
        "4",
        "-i",
        str(in_path),
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level",
        "5.1",
        "-preset",
        preset,
        "-threads",
        "2",
        "-x264-params",
        "threads=2:lookahead-threads=1",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]

    if mute_audio:
        cmd.append("-an")
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])

    cmd.append(str(temp_out))

    logger.info(f"Transcoding video to H.264 Master: {in_path.name} -> {out_path.name}")
    res = subprocess.run(cmd, capture_output=True, timeout=300.0)  # noqa: PLW1510
    if res.returncode != 0:
        if temp_out.exists():
            temp_out.unlink()
        err_msg = res.stderr.decode("utf-8", errors="ignore")
        logger.error(f"FFmpeg transcode failed: {err_msg}")
        raise RuntimeError(f"FFmpeg transcode failed for {in_path}: {err_msg[:300]}")

    if temp_out.exists():
        temp_out.replace(out_path)
    return out_path


def transcode_to_prores_master(
    input_path: Path | str,
    output_path: Path | str,
    profile: int = 3,  # 3 = ProRes 422 HQ
) -> Path:
    """Transcode video to Apple ProRes 422 HQ MOV for mastering and NLE interchange."""
    in_path = Path(input_path).resolve()
    out_path = Path(output_path).resolve()
    if out_path.suffix.lower() != ".mov":
        out_path = out_path.with_suffix(".mov")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    temp_out = out_path.with_suffix(f".tmp.{os.getpid()}.mov")

    cmd = [
        get_ffmpeg_binary(),
        "-y",
        "-threads",
        "4",
        "-i",
        str(in_path),
        "-c:v",
        "prores_ks",
        "-profile:v",
        str(profile),
        "-pix_fmt",
        "yuv422p10le",
        "-an",
        str(temp_out),
    ]

    logger.info(
        f"Transcoding video to Apple ProRes 422 HQ: {in_path.name} -> {out_path.name}"
    )
    res = subprocess.run(cmd, capture_output=True, timeout=600.0)  # noqa: PLW1510
    if res.returncode != 0:
        if temp_out.exists():
            temp_out.unlink()
        err_msg = res.stderr.decode("utf-8", errors="ignore")
        logger.error(f"FFmpeg ProRes transcode failed: {err_msg}")
        raise RuntimeError(f"FFmpeg ProRes failed for {in_path}: {err_msg[:300]}")

    if temp_out.exists():
        temp_out.replace(out_path)
    return out_path


def create_seamless_loop(
    input_path: Path | str, output_path: Path | str, crossfade_sec: float = 1.0
) -> Path:
    """Seamless Perfect Loop Engine: uses FFmpeg xfade filter to crossfade end into beginning.

    Creates an endless loop perfect for background video assets, UI animations, and motion textures.
    """
    in_path = Path(input_path).resolve()
    out_path = Path(output_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    props = probe_video(in_path)
    duration = props.duration_seconds
    if duration <= crossfade_sec * 2:
        raise ValueError(
            f"Video duration ({duration}s) too short for {crossfade_sec}s crossfade."
        )

    cut_time = duration - crossfade_sec
    temp_out = out_path.with_suffix(f".tmp.{os.getpid()}{out_path.suffix}")

    fps = props.fps or 30.0
    # FFmpeg filtergraph:
    # 1. split=2 avoids pipe deadlock on single input stream
    # 2. v1: beginning until cut_time with constant fps
    # 3. v2: last crossfade_sec with constant fps
    # 4. xfade: blend v2 into v1 over crossfade_sec
    filter_complex = (
        f"[0:v]split=2[in1][in2];"
        f"[in1]trim=0:{cut_time:.3f},setpts=PTS-STARTPTS,fps={fps}[v1];"
        f"[in2]trim={cut_time:.3f}:{duration:.3f},setpts=PTS-STARTPTS,fps={fps}[v2];"
        f"[v2][v1]xfade=transition=fade:duration={crossfade_sec:.3f}:offset=0[outv]"
    )

    cmd = [
        get_ffmpeg_binary(),
        "-y",
        "-threads",
        "4",
        "-i",
        str(in_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "[outv]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-movflags",
        "+faststart",
        str(temp_out),
    ]

    logger.info(f"Generating Seamless Loop ({crossfade_sec}s fade): {in_path.name}")
    res = subprocess.run(cmd, capture_output=True, timeout=180.0)  # noqa: PLW1510
    if res.returncode != 0:
        if temp_out.exists():
            temp_out.unlink()
        err_msg = res.stderr.decode("utf-8", errors="ignore")
        logger.error(f"FFmpeg loop generation failed: {err_msg}")
        raise RuntimeError(f"FFmpeg loop generation failed: {err_msg[:300]}")

    if temp_out.exists():
        temp_out.replace(out_path)
    return out_path


def time_stretch_audio_complex_pro(
    input_audio_path: Path | str,
    output_audio_path: Path | str,
    tempo: float = 0.92,
    pitch: float = 1.0,
    preserve_formants: bool = True,
) -> Path:
    """Ableton Live 'Complex Pro' Warp Engine for Speech and Voiceovers.

    Employs FFmpeg's librubberband in Phase Vocoder mode:
      - formant=preserved: Preserves human vocal tract formants (zero chipmunk/demon effect)
      - transients=smooth: Treats vocal signals as continuous harmonic flows (zero metallic/robotic flutter)
      - window=long: Expanded FFT window for pristine resolution of chest/baritone fundamental frequencies
      - smoothing=on: Inter-frame spectral smoothing eliminating phase comb filtering
      - pitchq=quality: Maximum phase-vocoder precision
    """
    in_path = Path(input_audio_path).resolve()
    out_path = Path(output_audio_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    formant_str = "preserved" if preserve_formants else "shifted"
    filter_expr = (
        f"rubberband=tempo={tempo:.3f}:pitch={pitch:.3f}:"
        f"formant={formant_str}:transients=smooth:window=long:smoothing=on:pitchq=quality"
    )

    temp_out = out_path.with_suffix(f".tmp.{os.getpid()}{out_path.suffix}")

    cmd_with_optional = [
        get_ffmpeg_binary(),
        "-y",
        "-i",
        str(in_path),
        "-af",
        filter_expr,
        "-c:a",
        "libmp3lame" if out_path.suffix.lower() == ".mp3" else "pcm_s16le",
        "-b:a",
        "320k" if out_path.suffix.lower() == ".mp3" else None,
        str(temp_out),
    ]
    cmd = [c for c in cmd_with_optional if c is not None]

    logger.info(
        f"Applying Complex Pro Voice Warp (tempo={tempo:.2f}, pitch={pitch:.2f}): {in_path.name}"
    )
    res = subprocess.run(cmd, capture_output=True, timeout=120.0)  # noqa: PLW1510
    if res.returncode != 0:
        if temp_out.exists():
            temp_out.unlink()
        err_msg = res.stderr.decode("utf-8", errors="ignore")
        logger.error(f"Complex Pro warp failed: {err_msg}")
        raise RuntimeError(f"FFmpeg Complex Pro warp failed: {err_msg[:300]}")

    if temp_out.exists():
        temp_out.replace(out_path)
    return out_path


def decode_audio_pcm_mono(
    audio_path: Path | str,
    target_sr: int = 16000,
) -> tuple[Any, int]:
    """Decode WAV/MP3/FLAC/AAC audio to normalized mono float32 PCM samples."""
    import wave

    import numpy as np

    src = Path(audio_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Audio file not found: {src}")

    if src.suffix.lower() == ".wav":
        try:
            with wave.open(str(src), "rb") as wf:
                channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                sr = wf.getframerate()
                if sampwidth not in (1, 2, 4):
                    raise ValueError(f"Unsupported WAV sample width: {sampwidth}")
                raw = wf.readframes(wf.getnframes())
            dtype = (
                np.int16
                if sampwidth == 2
                else (np.int32 if sampwidth == 4 else np.uint8)
            )
            arr = np.frombuffer(raw, dtype=dtype).astype(np.float32)
            if sampwidth == 2:
                arr /= 32768.0
            elif sampwidth == 4:
                arr /= 2147483648.0
            else:
                arr = (arr - 128.0) / 128.0
            if channels > 1:
                arr = arr.reshape(-1, channels).mean(axis=1)
            if sr == target_sr or target_sr <= 0:
                return arr, sr
        except (wave.Error, EOFError, ValueError, RuntimeError):
            pass

    sr_out = target_sr if target_sr > 0 else 16000
    cmd = [
        get_ffmpeg_binary(),
        "-v",
        "error",
        "-i",
        str(src),
        "-ac",
        "1",
        "-ar",
        str(sr_out),
        "-f",
        "s16le",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, timeout=60.0)  # noqa: PLW1510
    if res.returncode != 0 or not res.stdout:
        err_msg = res.stderr.decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"FFmpeg PCM decode failed for {src.name}: {err_msg}")
    samples = np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    return samples, sr_out


def probe_audio_duration(
    audio_path: Path | str,
    fallback_word_count: int | None = None,
) -> float:
    """Measure exact duration in seconds via WAV header, ffprobe, or explicit word fallback."""
    import wave

    src = Path(audio_path).resolve()
    if src.is_file() and src.suffix.lower() == ".wav":
        try:
            with wave.open(str(src), "rb") as wf:
                sr = wf.getframerate()
                if sr > 0:
                    return round(wf.getnframes() / float(sr), 3)
        except (wave.Error, EOFError, ValueError):
            pass

    if src.is_file():
        try:
            cmd = [
                get_ffprobe_binary(),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(src),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=10.0)  # noqa: PLW1510
            if res.returncode == 0 and res.stdout.strip():
                val = float(res.stdout.strip())
                if val > 0:
                    return round(val, 3)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            logger.warning("ffprobe audio duration failed for %s: %s", src.name, exc)

    try:
        ffmpeg_duration = probe_duration_with_ffmpeg(src)
    except (OSError, subprocess.SubprocessError):
        ffmpeg_duration = 0.0
    if ffmpeg_duration > 0:
        return round(ffmpeg_duration, 3)

    if fallback_word_count is not None:
        return max(1.0, round(fallback_word_count / 2.5, 2))
    raise RuntimeError(f"Unable to probe audio duration for {src}")
