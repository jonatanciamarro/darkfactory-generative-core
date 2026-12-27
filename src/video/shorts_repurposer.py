"""DarkFactory — Vertical 9:16 Shorts Repurposer & Clean Muted B-Roll Engine.

Converts 16:9 documentary masters or standalone scripts into vertical 9:16 Reels/Shorts
with salience-guided horizontal framing, word-synced kinetic captions inside mobile
UI safe-zones, and optional clean muted (-an) vertical B-roll cutouts.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import uuid
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.video.ffmpeg_processor import (
    VideoProperties,
    get_ffmpeg_binary,
    probe_audio_duration,
    probe_video,
)
from src.video.hyperframes_engine import HyperFramesMotionEngine
from src.video.kinetic_captions import KineticCaptionEngine, KineticCaptionResult
from src.video.motion_qa import PLATFORM_SAFE_ZONES
from src.video.voice_aligner import VoiceAligner

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001, S110
        pass

logger = logging.getLogger("darkfactory.video.shorts_repurposer")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_SHORTS_DIR = BASE_DIR / "data" / "final" / "shorts"


def _slugify(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", (text or "").strip().lower()).strip("_")[:64] or "short_clip"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
        tmp.replace(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


@dataclass
class ShortsRepurposeResult:
    """Complete output contract of a 9:16 Shorts repurpose run."""

    success: bool
    title: str
    style: str
    safe_zone_profile: str
    short_video_path: str | None = None
    ass_path: str | None = None
    clean_broll_path: str | None = None
    clean_broll_muted: bool = True
    manifest_path: str | None = None
    width: int = 1080
    height: int = 1920
    duration_sec: float = 0.0
    window_start_sec: float = 0.0
    window_end_sec: float = 0.0
    salient_center_x: float = 0.5
    safe_zone_passed: bool = False
    overlap_audit: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _RepurposePreparation:
    """Resolved inputs/window for one repurpose run (IMP-0025 slice 5)."""

    title: str
    style_key: str
    safe_zone_profile: str
    out_root: Path
    slug: str
    src_video: Path | None
    audio_file: Path | None
    win_start: float
    win_end: float
    win_dur: float
    shifted_timings: list[dict[str, Any]]
    width: int
    height: int
    fps: int
    export_clean_broll: bool

@dataclass(frozen=True, slots=True)
class _TimingResolveRequest:
    script: str
    title: str
    audio_file: Path | None
    master_dur: float
    word_timings: list[dict[str, Any]] | None
    word_triggers: list[dict[str, Any]] | None


@dataclass(frozen=True, slots=True)
class _RepurposeRequest:
    title: str
    script: str
    source_video_path: str | Path | None
    audio_path: str | Path | None
    output_dir: str | Path | None
    style: str
    safe_zone_profile: str
    target_duration_sec: float
    width: int
    height: int
    fps: int
    word_timings: list[dict[str, Any]] | None
    word_triggers: list[dict[str, Any]] | None
    export_clean_broll: bool



@dataclass(frozen=True)
class _RepurposeOptions:
    """Options bundle for repurpose_to_vertical_short (IMP-0025 slice 12)."""

    script: str = ""
    source_video_path: str | Path | None = None
    audio_path: str | Path | None = None
    output_dir: str | Path | None = None
    style: str = "editorial_karaoke"
    safe_zone_profile: str = "youtube_shorts"
    target_duration_sec: float = 15.0
    width: int = 1080
    height: int = 1920
    fps: int = 24
    word_timings: list[dict[str, Any]] | None = None
    word_triggers: list[dict[str, Any]] | None = None
    export_clean_broll: bool = True

    @classmethod
    def from_legacy(cls, legacy: dict[str, Any]) -> _RepurposeOptions:
        valid = {f.name for f in fields(cls)}
        unknown = sorted(set(legacy) - valid)
        if unknown:
            raise TypeError(
                f"repurpose_to_vertical_short got unexpected keyword argument(s): {', '.join(unknown)}"
            )
        return cls(**legacy)


class ShortsRepurposerEngine:
    """Repurposes 16:9 episodes or generates vertical 9:16 Shorts + clean muted B-roll."""

    def __init__(self, output_dir: str | Path | None = None) -> None:
        self.output_dir = Path(output_dir) if output_dir else DEFAULT_SHORTS_DIR
        self.caption_engine = KineticCaptionEngine()

    @staticmethod
    def detect_salient_center_x(
        video_path: str | Path,
        start_sec: float = 0.0,
        window_sec: float = 10.0,
        samples: int = 6,
    ) -> float:
        """Compute normalized horizontal energy centroid [0.25..0.75] for smart 9:16 cropping."""
        src = Path(video_path)
        if not src.is_file():
            return 0.5

        cap = cv2.VideoCapture(str(src))
        try:
            fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
            total_dur = frame_count / max(1.0, fps)
            if total_dur <= 0.05:
                return 0.5

            s0 = max(0.0, min(start_sec, max(0.0, total_dur - 0.5)))
            s1 = min(total_dur, s0 + max(0.5, window_sec))
            xs: list[float] = []
            for idx in range(max(2, samples)):
                t = s0 + (s1 - s0) * (idx / max(1, samples - 1))
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
                gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
                energy = np.abs(gx) + np.abs(gy)
                col_profile = np.mean(energy, axis=0)
                total_e = float(np.sum(col_profile))
                if total_e > 1e-6:
                    coords = np.linspace(0.0, 1.0, len(col_profile), dtype=np.float32)
                    centroid = float(np.sum(coords * col_profile) / total_e)
                    xs.append(centroid)
            if not xs:
                return 0.5
            avg_x = sum(xs) / len(xs)
            return round(max(0.25, min(0.75, avg_x)), 4)
        finally:
            cap.release()

    @staticmethod
    def select_peak_window(
        word_timings: list[dict[str, Any]],
        word_triggers: list[dict[str, Any]],
        total_duration_sec: float,
        target_duration_sec: float = 25.0,
    ) -> tuple[float, float]:
        """Select highest trigger/narrative density sub-window within a master video."""
        dur = max(0.5, float(total_duration_sec))
        win = min(dur, max(2.0, float(target_duration_sec)))
        if dur <= win + 0.5 or not word_triggers:
            return 0.0, round(win, 3)

        best_start = 0.0
        best_score = -1.0
        step = max(0.5, win / 6.0)
        cursor = 0.0
        while cursor + win <= dur + 1e-4:
            end = min(dur, cursor + win)
            trig_hits = sum(
                1
                for tr in word_triggers
                if cursor <= float(tr.get("timestamp_sec", -1.0)) <= end
            )
            word_hits = sum(
                1
                for wt in word_timings
                if cursor <= float(wt.get("start_sec", -1.0)) <= end
            )
            score = trig_hits * 5.0 + word_hits * 0.25
            if score > best_score:
                best_score = score
                best_start = cursor
            cursor += step
        return round(best_start, 3), round(min(dur, best_start + win), 3)


    @staticmethod
    def _crop_9x16_to_mp4(
        source_video: Path,
        output_video: Path,
        start_sec: float,
        duration_sec: float,
        center_x_norm: float,
        target_w: int,
        target_h: int,
        strip_audio: bool,
        audio_override: Path | None = None,
    ) -> tuple[bool, str | None]:
        """Crop source frame around salient center_x and scale to exact 9:16 MP4."""
        props = probe_video(source_video)
        src_w, src_h = max(2, props.width), max(2, props.height)
        target_ratio = target_w / max(1, target_h)
        crop_h = src_h
        crop_w = round(crop_h * target_ratio)
        if crop_w > src_w:
            crop_w = src_w
            crop_h = max(2, round(crop_w / target_ratio))

        # Make crop dimensions even for yuv420p
        crop_w = max(2, crop_w - (crop_w % 2))
        crop_h = max(2, crop_h - (crop_h % 2))
        max_x = max(0, src_w - crop_w)
        cx_px = round(center_x_norm * src_w)
        crop_x = max(0, min(max_x, cx_px - crop_w // 2))
        crop_y = max(0, (src_h - crop_h) // 2)

        vf = f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale={int(target_w)}:{int(target_h)}:flags=lanczos"
        cmd: list[str] = [
            get_ffmpeg_binary(),
            "-y",
            "-v",
            "error",
            "-nostats",
            "-ss",
            f"{max(0.0, start_sec):.3f}",
            "-t",
            f"{max(0.5, duration_sec):.3f}",
            "-i",
            source_video.as_posix(),
        ]
        if strip_audio:
            cmd.extend(["-vf", vf, "-an"])
        elif audio_override and audio_override.is_file():
            cmd.extend(
                [
                    "-ss",
                    f"{max(0.0, start_sec):.3f}",
                    "-t",
                    f"{max(0.5, duration_sec):.3f}",
                    "-i",
                    audio_override.as_posix(),
                    "-vf",
                    vf,
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:a",
                    "aac",
                    "-shortest",
                ]
            )
        else:
            cmd.extend(["-vf", vf])

        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                output_video.as_posix(),
            ]
        )

        try:
            proc = subprocess.run(  # noqa: PLW1510
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=180,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            return False, str(exc)
        if proc.returncode != 0 or not output_video.is_file() or output_video.stat().st_size == 0:
            err = proc.stderr.decode("utf-8", errors="replace")[-400:] if proc.stderr else "FFmpeg error"
            return False, err
        return True, None

    def _validate_repurpose_inputs(
        self, title: str, style: str, safe_zone_profile: str, output_dir_value: str | Path | None
    ) -> tuple[str, str, Path, str]:
        if not title or not title.strip():
            raise ValueError("Short title cannot be empty.")
        style_key = self.caption_engine._validate_style(style)
        zone_key = (safe_zone_profile or "youtube_shorts").strip().lower()
        if zone_key not in PLATFORM_SAFE_ZONES:
            raise ValueError(
                f"Unknown safe_zone_profile '{safe_zone_profile}'. Valid: {sorted(PLATFORM_SAFE_ZONES)}"
            )
        out_root = Path(output_dir_value) if output_dir_value else self.output_dir
        out_root.mkdir(parents=True, exist_ok=True)
        return style_key, zone_key, out_root, _slugify(title)

    @staticmethod
    def _missing_input_result(
        title: str, style_key: str, zone_key: str, src_video: Path | None, audio_file: Path | None
    ) -> ShortsRepurposeResult | None:
        if src_video is not None and not src_video.is_file():
            return ShortsRepurposeResult(
                success=False, title=title, style=style_key, safe_zone_profile=zone_key,
                error=f"Source video not found: {src_video}",
            )
        if audio_file is not None and not audio_file.is_file():
            return ShortsRepurposeResult(
                success=False, title=title, style=style_key, safe_zone_profile=zone_key,
                error=f"Audio file not found: {audio_file}",
            )
        return None

    @staticmethod
    def _resolve_master_duration(
        src_video: Path | None, audio_file: Path | None, script: str, target_duration_sec: float
    ) -> float:
        if src_video is not None:
            return max(0.5, float(probe_video(src_video).duration_seconds))
        if audio_file is not None:
            return max(1.0, probe_audio_duration(audio_file, fallback_word_count=len(script.split())))
        return max(2.0, float(target_duration_sec))

    @staticmethod
    def _align_word_timings(
        audio_file: Path, script: str, resolved_triggers: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        aligned = VoiceAligner().align_transcript(audio_path=audio_file, transcript=script, save_srt=False)
        timings = [wt.to_dict() for wt in aligned.word_timings]
        if resolved_triggers:
            return timings, resolved_triggers
        return timings, [tr.to_dict() for tr in aligned.word_triggers]

    def _resolve_word_timings(
        self, req: _TimingResolveRequest,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        resolved_timings: list[dict[str, Any]] = list(req.word_timings or [])
        resolved_triggers: list[dict[str, Any]] = list(req.word_triggers or [])
        if not resolved_timings:
            if req.audio_file is not None and req.script.strip():
                return self._align_word_timings(req.audio_file, req.script, resolved_triggers)
            if req.script.strip():
                resolved_timings = self.caption_engine.timings_from_script(
                    req.script, total_duration_sec=req.master_dur
                )
            else:
                resolved_timings = self.caption_engine.timings_from_script(
                    req.title, total_duration_sec=req.master_dur
                )
        return resolved_timings, resolved_triggers

    def _shift_timings_to_window(
        self, resolved_timings: list[dict[str, Any]], win_start: float, win_end: float,
        win_dur: float, fallback_text: str,
    ) -> list[dict[str, Any]]:
        shifted_timings: list[dict[str, Any]] = []
        for wt in resolved_timings:
            ws = float(wt.get("start_sec", 0.0))
            we = float(wt.get("end_sec", ws + 0.2))
            if we >= win_start and ws <= win_end:
                shifted_timings.append(
                    {
                        "word": wt["word"],
                        "start_sec": round(max(0.0, ws - win_start), 3),
                        "end_sec": round(max(0.06, min(win_dur, we - win_start)), 3),
                    }
                )
        if not shifted_timings:
            return self.caption_engine.timings_from_script(fallback_text, total_duration_sec=win_dur)
        return shifted_timings

    def _prepare_repurpose(
        self, req: _RepurposeRequest,
    ) -> _RepurposePreparation | ShortsRepurposeResult:
        """Validate inputs, resolve timings, and select the peak window."""
        style_key, zone_key, out_root, slug = self._validate_repurpose_inputs(
            req.title, req.style, req.safe_zone_profile, req.output_dir
        )
        src_video = Path(req.source_video_path) if req.source_video_path else None
        audio_file = Path(req.audio_path) if req.audio_path else None
        missing = self._missing_input_result(req.title, style_key, zone_key, src_video, audio_file)
        if missing is not None:
            return missing
        master_dur = self._resolve_master_duration(src_video, audio_file, req.script, req.target_duration_sec)
        resolved_timings, resolved_triggers = self._resolve_word_timings(_TimingResolveRequest(
            script=req.script, title=req.title, audio_file=audio_file, master_dur=master_dur,
            word_timings=req.word_timings, word_triggers=req.word_triggers,
        ))
        win_start, win_end = self.select_peak_window(
            word_timings=resolved_timings, word_triggers=resolved_triggers,
            total_duration_sec=master_dur, target_duration_sec=req.target_duration_sec,
        )
        win_dur = max(0.5, round(win_end - win_start, 3))
        shifted_timings = self._shift_timings_to_window(
            resolved_timings, win_start, win_end, win_dur, req.script or req.title
        )
        return _RepurposePreparation(
            title=req.title, style_key=style_key, safe_zone_profile=zone_key, out_root=out_root, slug=slug,
            src_video=src_video, audio_file=audio_file, win_start=win_start, win_end=win_end, win_dur=win_dur,
            shifted_timings=shifted_timings, width=req.width, height=req.height, fps=req.fps,
            export_clean_broll=req.export_clean_broll,
        )

    def _crop_base_vertical(
        self, prep: _RepurposePreparation
    ) -> tuple[Path, Path | None, float] | ShortsRepurposeResult:
        src_video = prep.src_video
        assert src_video is not None
        salient_x = self.detect_salient_center_x(src_video, start_sec=prep.win_start, window_sec=prep.win_dur)
        clean_broll_path = prep.out_root / f"{prep.slug}_clean_broll_9x16.mp4" if prep.export_clean_broll else None
        base_vertical_path = prep.out_root / f"{prep.slug}_vertical_base.mp4"
        target_path = clean_broll_path if clean_broll_path is not None else base_vertical_path
        ok_crop, crop_err = self._crop_9x16_to_mp4(
            source_video=src_video, output_video=target_path, start_sec=prep.win_start, duration_sec=prep.win_dur,
            center_x_norm=salient_x, target_w=prep.width, target_h=prep.height, strip_audio=True,
        )
        if not ok_crop:
            error_prefix = "9:16 B-roll crop failed: " if prep.export_clean_broll else "9:16 crop failed: "
            return ShortsRepurposeResult(
                success=False, title=prep.title, style=prep.style_key, safe_zone_profile=prep.safe_zone_profile,
                salient_center_x=salient_x, error=f"{error_prefix}{crop_err}",
            )
        return target_path, clean_broll_path, salient_x

    def _render_procedural_base(
        self, prep: _RepurposePreparation
    ) -> tuple[Path, Path | None, float] | ShortsRepurposeResult:
        hf = HyperFramesMotionEngine(output_dir=prep.out_root)
        clean_title = re.sub(r"[^A-Za-z0-9\s\-:]", " ", prep.title).strip() or "Signal Dossier"
        base_target = prep.out_root / (
            f"{prep.slug}_clean_broll_9x16.mp4" if prep.export_clean_broll else f"{prep.slug}_vertical_base.mp4"
        )
        comp = hf.render_motion_clip(
            template="vertical_dossier_short", title=clean_title.upper()[:32], subtitle="SIGNAL DOSSIER BRIEF",
            output_path=base_target, duration_sec=prep.win_dur, width=prep.width, height=prep.height, fps=prep.fps,
            force_procedural=True, muted=True,
        )
        if not comp.success or not comp.output_video_path:
            return ShortsRepurposeResult(
                success=False, title=prep.title, style=prep.style_key, safe_zone_profile=prep.safe_zone_profile,
                error=comp.error or "Procedural 9:16 render failed",
            )
        clean_broll_path = comp.output_video_path if prep.export_clean_broll else None
        return comp.output_video_path, clean_broll_path, 0.5

    def _build_base_vertical(
        self, prep: _RepurposePreparation
    ) -> tuple[Path, Path | None, float] | ShortsRepurposeResult:
        if prep.src_video is not None:
            return self._crop_base_vertical(prep)
        return self._render_procedural_base(prep)

    @staticmethod
    def _audio_extract_source(prep: _RepurposePreparation) -> Path | None:
        if prep.audio_file is not None and prep.win_start > 0.01:
            return prep.audio_file
        if prep.audio_file is None and prep.src_video is not None and probe_video(prep.src_video).has_audio:
            return prep.src_video
        return None

    def _extract_window_audio(
        self, prep: _RepurposePreparation
    ) -> tuple[Path | None, Path | None]:
        """Extract the windowed audio slice; falls back to the original audio on failure."""
        effective_audio: Path | None = prep.audio_file
        trimmed_audio_tmp: Path | None = None
        audio_extract_src = self._audio_extract_source(prep)
        if audio_extract_src is not None:
            trimmed_audio_tmp = prep.out_root / f"{prep.slug}_win_audio_{uuid.uuid4().hex[:6]}.m4a"
            extract_cmd = [
                get_ffmpeg_binary(), "-y", "-v", "error", "-nostats", "-ss", f"{prep.win_start:.3f}",
                "-t", f"{prep.win_dur:.3f}", "-i", audio_extract_src.as_posix(), "-vn", "-c:a", "aac",
                "-b:a", "160k", trimmed_audio_tmp.as_posix(),
            ]
            try:
                aproc = subprocess.run(extract_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)  # noqa: PLW1510
                if aproc.returncode == 0 and trimmed_audio_tmp.is_file() and trimmed_audio_tmp.stat().st_size > 0:
                    effective_audio = trimmed_audio_tmp
            except (subprocess.SubprocessError, OSError) as exc:
                logger.warning("Audio slice extraction skipped (%s)", exc)
        return effective_audio, trimmed_audio_tmp

    def _render_captioned_with_cleanup(
        self, prep: _RepurposePreparation, base_vertical_path: Path, final_short_path: Path,
        effective_audio: Path | None, trimmed_audio_tmp: Path | None,
    ) -> KineticCaptionResult:
        try:
            return self.caption_engine.render_captioned_video(
                input_video_path=base_vertical_path, output_video_path=final_short_path,
                word_timings=prep.shifted_timings, style=prep.style_key,
                safe_zone_profile=prep.safe_zone_profile, audio_path=effective_audio,
            )
        finally:
            if trimmed_audio_tmp is not None:
                trimmed_audio_tmp.unlink(missing_ok=True)
            if not prep.export_clean_broll and base_vertical_path.is_file():
                base_vertical_path.unlink(missing_ok=True)

    @staticmethod
    def _final_short_props(final_short_path: Path, caption_success: bool) -> VideoProperties | None:
        if caption_success and final_short_path.is_file():
            return probe_video(final_short_path)
        return None

    def _finalize_result(
        self, prep: _RepurposePreparation, final_short_path: Path, caption_res: KineticCaptionResult,
        clean_broll_path: Path | None, salient_x: float,
    ) -> ShortsRepurposeResult:
        broll_muted = True
        if clean_broll_path and clean_broll_path.is_file():
            broll_muted = not probe_video(clean_broll_path).has_audio
        out_props = self._final_short_props(final_short_path, caption_res.success)
        manifest_path = prep.out_root / f"{prep.slug}_short_manifest.json"
        result = ShortsRepurposeResult(
            success=caption_res.success, title=prep.title, style=prep.style_key,
            safe_zone_profile=prep.safe_zone_profile, short_video_path=caption_res.video_path,
            ass_path=caption_res.ass_path,
            clean_broll_path=clean_broll_path.as_posix() if clean_broll_path else None,
            clean_broll_muted=broll_muted, manifest_path=manifest_path.as_posix(),
            width=out_props.width if out_props else prep.width, height=out_props.height if out_props else prep.height,
            duration_sec=out_props.duration_seconds if out_props else prep.win_dur,
            window_start_sec=prep.win_start, window_end_sec=prep.win_end, salient_center_x=salient_x,
            safe_zone_passed=bool(caption_res.overlap_audit.get("passed", False)),
            overlap_audit=caption_res.overlap_audit, error=caption_res.error,
        )
        _atomic_write_json(manifest_path, result.to_dict())
        return result

    def repurpose_to_vertical_short(
        self, title: str,
        options: _RepurposeOptions | None = None, **legacy_kwargs: Any,
    ) -> ShortsRepurposeResult:
        """Produce a 9:16 kinetic-captioned Short plus optional clean (-an) vertical B-roll.

        Preferred form passes a _RepurposeOptions bundle; legacy keyword
        arguments (script=, width=, ...) are still accepted.
        """
        if options is not None and legacy_kwargs:
            raise TypeError(
                "repurpose_to_vertical_short: pass either options= or legacy keyword arguments, not both"
            )
        resolved = options if options is not None else _RepurposeOptions.from_legacy(legacy_kwargs)
        return self._repurpose_with_options(title, resolved)

    def _repurpose_with_options(
        self, title: str, opts: _RepurposeOptions
    ) -> ShortsRepurposeResult:
        prepared = self._prepare_repurpose(_RepurposeRequest(
            title=title, script=opts.script, source_video_path=opts.source_video_path,
            audio_path=opts.audio_path, output_dir=opts.output_dir, style=opts.style,
            safe_zone_profile=opts.safe_zone_profile,
            target_duration_sec=opts.target_duration_sec, width=opts.width, height=opts.height,
            fps=opts.fps, word_timings=opts.word_timings, word_triggers=opts.word_triggers,
            export_clean_broll=opts.export_clean_broll,
        ))
        if isinstance(prepared, ShortsRepurposeResult):
            return prepared
        base = self._build_base_vertical(prepared)
        if isinstance(base, ShortsRepurposeResult):
            return base
        base_vertical_path, clean_broll_path, salient_x = base
        effective_audio, trimmed_audio_tmp = self._extract_window_audio(prepared)
        final_short_path = prepared.out_root / f"{prepared.slug}_short_9x16.mp4"
        caption_res = self._render_captioned_with_cleanup(
            prepared, base_vertical_path, final_short_path, effective_audio, trimmed_audio_tmp
        )
        return self._finalize_result(prepared, final_short_path, caption_res, clean_broll_path, salient_x)
