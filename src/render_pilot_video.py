#!/usr/bin/env python3
"""DarkFactory Cinematic Video Renderer & Assembly Engine.

Renders and stitches the complete pilot documentary video:
1. Ingests video clips (scene_1.mp4, scene_2.mp4, scene_3.mp4) from data/broll/.
2. If only images exist (scene_1.jpg/png), generates an Anamorphic Ken-Burns camera move
   (slow cinematic push-in/drift, 35mm grain, color grading).
3. Applies smooth micro-transitions (0.15s dip-to-black cuts between scenes, 0.35s opening fade-in, 0.40s closing fade-out).
4. Employs a Cold War / Kodak 2383 historical documentary 3D LUT for cinematic grade (removes AI glossiness).
5. Adds 2.39:1 anamorphic cinema letterboxing (140px matte top and bottom).
6. Syncs scene visual durations frame-accurately with audio timestamps.
7. Binds mastered audio + procedural sound design mix (with opening sub-bass braam impact).
8. Burns in broadcast-standard documentary subtitles inside the lower letterbox matte.
9. Outputs final master to data/output/the_1983_soviet_glitch_final_1080p.mp4.
"""

import json
import logging
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# Force UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("VideoRenderer")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.production_mix import (
    DEFAULT_PRODUCTION_MIX,
    list_production_mix_profiles,
)

DATA_DIR = PROJECT_ROOT / "data"
SCRIPTS_DIR = DATA_DIR / "scripts"
AUDIO_DIR = DATA_DIR / "audio"
MASTERED_DIR = AUDIO_DIR / "mastered"
BROLL_DIR = DATA_DIR / "broll"
OUTPUT_DIR = DATA_DIR / "output"
SUBS_DIR = DATA_DIR / "subtitles"
LUTS_DIR = DATA_DIR / "luts"


def get_ffmpeg_binary() -> str:
    """Find a valid ffmpeg executable on the system or in the darkfactory venv."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as _exc_imp24:  # noqa: BLE001
        logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
    candidates = [
        PROJECT_ROOT
        / "venv"
        / "Lib"
        / "site-packages"
        / "imageio_ffmpeg"
        / "binaries"
        / "ffmpeg-win-x86_64-v9.0.2.exe",
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
        Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("FFmpeg binary not found.")


def ensure_cinematic_lut() -> Path:
    """Ensure the historical documentary 3D LUT exists, generating if needed."""
    lut_path = LUTS_DIR / "cold_war_documentary.cube"
    if not lut_path.exists():
        try:
            from scripts.tools.generate_cinematic_lut import (
                create_historical_documentary_lut,
            )

            create_historical_documentary_lut(lut_path)
            logger.info(f"Generated missing 3D LUT at {lut_path}")
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not auto-generate 3D LUT: {e}")
    return lut_path


def get_audio_duration(ffmpeg_bin: str, file_path: Path) -> float:
    """Probe audio duration in seconds."""
    cmd = [ffmpeg_bin, "-i", str(file_path), "-f", "null", "-"]
    res = subprocess.run(  # noqa: PLW1510
        cmd,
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


def create_procedural_broll_image(
    image_path: Path,
    scene_id: int,
    scene_title: str,
    scene_info: dict[str, Any] | None = None,
) -> None:
    """Generates an atmospheric dark Cold War documentary plate with tactical grid and telemetry."""
    from PIL import Image, ImageDraw

    width, height = 1920, 1080
    act_num = scene_info.get("act_number", 1) if scene_info else 1
    act_title = (
        scene_info.get("act_title", "DARKFACTORY") if scene_info else "DARKFACTORY"
    )
    style_type = (
        scene_info.get("visual_style_type", "HERO_AI_DUAL_SHOT")
        if scene_info
        else "HERO_AI_DUAL_SHOT"
    )
    ts_marker = (
        scene_info.get("timestamp_marker", f"SCENE 0{scene_id}")
        if scene_info
        else f"SCENE 0{scene_id}"
    )

    # Palette selection based on act and mood
    if act_num in (1, 3):  # Extreme tension
        bg_color = (12, 16, 24)
        accent_color = (239, 68, 68)  # Crimson
        secondary_color = (56, 189, 248)  # Tactical cyan
    elif act_num == 4:  # Climax zero point
        bg_color = (8, 10, 15)
        accent_color = (245, 158, 11)  # Amber
        secondary_color = (239, 68, 68)
    else:  # Genesis & Aftermath
        bg_color = (11, 15, 20)
        accent_color = (56, 189, 248)  # Cold War Cyan
        secondary_color = (245, 158, 11)

    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Tactical grid
    for x in range(0, width, 120):
        draw.line([(x, 0), (x, height)], fill=(24, 32, 45), width=1)
    for y in range(0, height, 120):
        draw.line([(0, y), (width, y)], fill=(24, 32, 45), width=1)

    # Outer border & crosshairs
    margin = 80
    draw.rectangle(
        [margin, margin, width - margin, height - margin], outline=(40, 50, 70), width=2
    )

    # Corner brackets
    for cx, cy in [
        (margin, margin),
        (width - margin, margin),
        (margin, height - margin),
        (width - margin, height - margin),
    ]:
        draw.rectangle([cx - 4, cy - 4, cx + 4, cy + 4], fill=accent_color)

    # Headers & Telemetry
    draw.text(
        (margin + 30, margin + 25),
        f"SOVIET AIR DEFENCE // CLASSIFIED ARCHIVE // {act_title.upper()}",
        fill=secondary_color,
    )
    draw.text(
        (margin + 30, margin + 60),
        f"TELEMETRY: {ts_marker.upper()}",
        fill=(240, 245, 250),
    )
    draw.text(
        (margin + 30, margin + 95),
        f"VISUAL CLUSTER: {style_type} [35MM ANAMORPHIC]",
        fill=(140, 160, 180),
    )

    # Center dramatic focal box
    draw.rectangle(
        [width // 2 - 250, height // 2 - 80, width // 2 + 250, height // 2 + 80],
        outline=accent_color,
        width=2,
    )
    draw.text(
        (width // 2, height // 2 - 20),
        f"DARKFACTORY SHOT 0{scene_id}",
        fill=accent_color,
        anchor="mm",
    )
    draw.text(
        (width // 2, height // 2 + 25),
        scene_title.upper()[:45],
        fill=(220, 230, 240),
        anchor="mm",
    )

    # Bottom status
    draw.text(
        (margin + 30, height - margin - 45),
        "STATUS: ARCHIVAL SYNCHRONIZATION // KODAK 2383 BLEACH BYPASS",
        fill=(100, 120, 140),
    )
    draw.text(
        (width - margin - 350, height - margin - 45),
        "COORDINATES: 54°54'57\"N 37°24'42\"E",
        fill=secondary_color,
    )

    img.save(image_path, "JPEG", quality=95)
    logger.info(f"Generated procedural cinematic plate: {image_path.name}")


def _scene_id_number(scene_id: Any) -> int | None:
    """Normaliza IDs legados (``3``, ``'scene_03'``, ``'scene_scene_01'``) para int."""
    if isinstance(scene_id, bool):
        return None
    if isinstance(scene_id, int):
        return scene_id
    match = re.search(r"\d+", str(scene_id))
    return int(match.group()) if match else None


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    result: list[Path] = []
    for path in paths:
        if path not in seen:
            seen.add(path)
            result.append(path)
    return result


def get_shot_candidates(scene_id: int) -> tuple[list[Path], list[Path]]:
    """Return prioritized lists of candidate video files for Shot A (drama) and Shot B (macro).

    Os candidatos normalizados por número vêm primeiro para corrigir o mismatch
    ``scene_1`` (motion) vs ``scene_01``/``scene_scene_01`` (render).
    """
    shot_a_candidates = [
        BROLL_DIR / f"cena {scene_id}.mp4",
        BROLL_DIR / f"cena_{scene_id}.mp4",
        BROLL_DIR / f"scene_{scene_id}.mp4",
        BROLL_DIR / f"scene {scene_id}.mp4",
        BROLL_DIR / f"cena {scene_id}.mov",
        BROLL_DIR / f"scene_{scene_id}.mov",
    ]
    shot_b_candidates = [
        BROLL_DIR / f"cena {scene_id}b.mp4",
        BROLL_DIR / f"cena_{scene_id}b.mp4",
        BROLL_DIR / f"cena_{scene_id}_b.mp4",
        BROLL_DIR / f"scene_{scene_id}b.mp4",
        BROLL_DIR / f"scene_{scene_id}_b.mp4",
        BROLL_DIR / f"scene {scene_id}b.mp4",
        BROLL_DIR / f"scene {scene_id}_b.mp4",
        BROLL_DIR / f"cena {scene_id}b.mov",
        BROLL_DIR / f"scene_{scene_id}_b.mov",
        BROLL_DIR / f"scene_{scene_id}b.mov",
    ]

    number = _scene_id_number(scene_id)
    normalized_a: list[Path] = []
    normalized_b: list[Path] = []
    if number is not None:
        for token in (str(number), f"{number:02d}"):
            normalized_a.extend(
                [
                    BROLL_DIR / f"scene_{token}.mp4",
                    BROLL_DIR / f"cena_{token}.mp4",
                    BROLL_DIR / f"scene {token}.mp4",
                    BROLL_DIR / f"cena {token}.mp4",
                    BROLL_DIR / f"scene_{token}.mov",
                ]
            )
            normalized_b.extend(
                [
                    BROLL_DIR / f"scene_{token}_b.mp4",
                    BROLL_DIR / f"scene_{token}b.mp4",
                    BROLL_DIR / f"scene_{token}_b.mov",
                ]
            )

    return (
        _dedupe_paths(normalized_a + shot_a_candidates),
        _dedupe_paths(normalized_b + shot_b_candidates),
    )


def render_scene_video(
    ffmpeg_bin: str,
    scene_id: int,
    duration: float,
    output_mp4: Path,
    is_first: bool = False,
    is_last: bool = False,
    transition_sec: float = 0.15,
    scene_info: dict[str, Any] | None = None,
    allow_procedural_fallback: bool = False,
    code_video_clip: Path | str | None = None,
) -> bool:
    """Renders a scene clip with adaptive speed-matching, overlays, and micro-transitions.

    Supports dual-shot composition (Shot A Drama + Shot B Macro) if both takes exist:
    - Splits the scene frame-accurately between Shot A and Shot B.
    If only one clip exists (Shot A or Shot B), dynamically stretches/compresses playback via setpts.

    When ``code_video_clip`` exists (IMP-0037), that self-contained LLM-code scene
    is used as the sole source, bypassing legacy A/B b-roll pairing.
    """
    shot_a_cands, shot_b_cands = get_shot_candidates(scene_id)
    if code_video_clip is not None and Path(code_video_clip).is_file():
        code_clip_path = Path(code_video_clip)
        shot_a_cands = [code_clip_path]
        shot_b_cands = []
    shot_a_src = next((c for c in shot_a_cands if c.is_file()), None)
    shot_b_src = next((c for c in shot_b_cands if c.is_file()), None)

    # Check for dual-shot B-roll composition when both Shot A and Shot B are available
    if shot_a_src and shot_b_src:
        t_split = 8.44 if scene_id == 1 else round(duration / 2.0, 2)
        dur_a = t_split
        dur_b = max(1.0, duration - t_split)
        logger.info(
            f"Dual-Shot B-Roll detected for Scene {scene_id}! "
            f"Splitting into Shot {scene_id}A ({dur_a:.2f}s) and Shot {scene_id}B ({dur_b:.2f}s)"
        )
        temp_a = OUTPUT_DIR / f"temp_scene_{scene_id}a.mp4"
        temp_b = OUTPUT_DIR / f"temp_scene_{scene_id}b.mp4"

        # Render Shot A
        ok_a = render_single_clip(
            ffmpeg_bin=ffmpeg_bin,
            clip_candidates=[shot_a_src],
            fallback_img_candidates=[
                BROLL_DIR / f"scene_{scene_id}.jpg",
                BROLL_DIR / f"scene_{scene_id}.png",
            ],
            scene_id=scene_id,
            duration=dur_a,
            output_mp4=temp_a,
            is_first=is_first,
            is_last=False,
            transition_sec=transition_sec,
            scene_info=scene_info,
            allow_procedural_fallback=allow_procedural_fallback,
        )
        # Render Shot B
        ok_b = render_single_clip(
            ffmpeg_bin=ffmpeg_bin,
            clip_candidates=[shot_b_src],
            fallback_img_candidates=[
                BROLL_DIR / f"scene_{scene_id}_b.jpg",
                BROLL_DIR / f"scene_{scene_id}b.jpg",
                BROLL_DIR / f"scene_{scene_id}_b.png",
            ],
            scene_id=scene_id,
            duration=dur_b,
            output_mp4=temp_b,
            is_first=False,
            is_last=is_last,
            transition_sec=transition_sec,
            scene_info=scene_info,
            allow_procedural_fallback=allow_procedural_fallback,
        )
        if ok_a and ok_b:
            concat_txt = OUTPUT_DIR / f"scene_{scene_id}_concat.txt"
            with open(concat_txt, "w", encoding="utf-8") as f:
                f.write(f"file '{temp_a.resolve().as_posix()}'\n")
                f.write(f"file '{temp_b.resolve().as_posix()}'\n")
            cmd_cat = [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(output_mp4),
            ]
            res = subprocess.run(  # noqa: PLW1510
                cmd_cat,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if temp_a.exists():
                temp_a.unlink()
            if temp_b.exists():
                temp_b.unlink()
            if concat_txt.exists():
                concat_txt.unlink()
            if res.returncode == 0:
                logger.info(
                    f"Successfully stitched Scene {scene_id} Dual-Shot (Shot {scene_id}A + Shot {scene_id}B)!"
                )
                return True

    # Standard single clip render with speed matching (Shot A candidates, then Shot B fallback)
    video_candidates = list(shot_a_cands) + list(shot_b_cands)

    # Check for tactical vector maps if style is TACTICAL_MAP_MOTION
    if scene_info and scene_info.get("visual_style_type") == "TACTICAL_MAP_MOTION":
        map_cands = [
            DATA_DIR
            / "final"
            / "motion_overlays"
            / "maps"
            / f"tactical_map_scene_{scene_id}.mp4",
            DATA_DIR
            / "final"
            / "motion_overlays"
            / "maps"
            / "map_north_atlantic_north_atlantic_corridor.mp4",
            DATA_DIR
            / "final"
            / "motion_overlays"
            / "maps"
            / "map_europe_cold_war_europe_theater.mp4",
            DATA_DIR
            / "final"
            / "motion_overlays"
            / "tactical_hud_bunker_diagnostic.mp4",
        ]
        valid_map = next((m for m in map_cands if m.is_file()), None)
        if valid_map:
            video_candidates.insert(0, valid_map)

    # Check for HyperFrames isometric blueprints or dossiers
    if scene_info and (
        scene_info.get("visual_style_type")
        in ("ANATOMY_ISOMETRIC", "DECLASSIFIED_DOSSIER")
        or "blueprint" in str(scene_info.get("visual_style_type", "")).lower()
    ):
        hf_cands = [
            DATA_DIR
            / "final"
            / "motion_overlays"
            / f"hyperframes_scene_{scene_id}_anatomy_isometric.mp4",
            DATA_DIR
            / "final"
            / "motion_overlays"
            / f"hyperframes_scene_{scene_id}_declassified_dossier.mp4",
            DATA_DIR
            / "final"
            / "motion_overlays"
            / f"hyperframes_scene_{scene_id}.mp4",
        ]
        valid_hf = next((h for h in hf_cands if h.is_file()), None)
        if valid_hf:
            video_candidates.insert(0, valid_hf)

    img_candidates = [
        DATA_DIR / "final" / "images_4k" / f"scene_{scene_id}_archival_4k.jpg",
        DATA_DIR / "final" / "images_4k" / f"scene_{scene_id}_4k_seedvr.jpg",
        BROLL_DIR / f"scene_{scene_id}.jpg",
        BROLL_DIR / f"scene_{scene_id}.png",
        BROLL_DIR / f"cena_{scene_id}.jpg",
        BROLL_DIR / f"cena {scene_id}.jpg",
    ]

    ok = render_single_clip(
        ffmpeg_bin=ffmpeg_bin,
        clip_candidates=video_candidates,
        fallback_img_candidates=img_candidates,
        scene_id=scene_id,
        duration=duration,
        output_mp4=output_mp4,
        is_first=is_first,
        is_last=is_last,
        transition_sec=transition_sec,
        scene_info=scene_info,
        allow_procedural_fallback=allow_procedural_fallback,
    )
    if not ok:
        return False

    # Apply Tactical Overlay (HUD, Lower-Third, or DECLASSIFIED stamp)
    if scene_info and scene_info.get("overlay_recipe"):
        try:
            from src.video.tactical_graphics import (
                LowerThirdData,
                TacticalGraphicsEngine,
            )

            tg = TacticalGraphicsEngine(default_width=1920, default_height=1080)
            overlay_cfg = scene_info["overlay_recipe"]
            template = overlay_cfg.get("template", "tactical_hud")
            temp_overlay = OUTPUT_DIR / f"temp_overlay_{scene_id}.png"

            if template == "tactical_hud":
                tg.create_tactical_hud_overlay(
                    output_png_path=temp_overlay,
                    coordinates=overlay_cfg.get(
                        "coordinates", "54°54'57\"N 37°24'42\"E"
                    ),
                    target_name=scene_info.get(
                        "timestamp_marker", "TARGET: SERPUKHOV-15 BUNKER"
                    ),
                    warning_status=overlay_cfg.get(
                        "stamp_text", "DEFCON 2 // EARLY WARNING MISSILE RADAR"
                    ),
                )
            elif template == "declassified_dossier":
                tg.create_declassified_stamp_overlay(
                    output_png_path=temp_overlay,
                    stamp_text=overlay_cfg.get(
                        "stamp_text", "TOP SECRET // DECLASSIFIED"
                    ),
                    sub_text=scene_info.get(
                        "timestamp_marker", "ARCHIVE ORDER NO. 49-B // EYES ONLY"
                    ),
                )
            elif template in (
                "lower_third",
                "blueprint_notebook",
                "anatomy_mechanical",
            ):
                lt_data = overlay_cfg.get("lower_third_data", {})
                tg.create_cinematic_lower_third(
                    output_png_path=temp_overlay,
                    data=LowerThirdData(
                        title=lt_data.get("title", f"SCENE 0{scene_id}"),
                        subtitle=lt_data.get(
                            "subtitle", scene_info.get("act_title", "DARKFACTORY")
                        ),
                        coordinates=lt_data.get(
                            "coordinates", "54.9158° N, 37.4116° E"
                        ),
                        date_timestamp=lt_data.get(
                            "date_timestamp",
                            scene_info.get("timestamp_marker", "26 SEP 1983"),
                        ),
                        classification=lt_data.get(
                            "classification", "TOP SECRET // LEVEL 1 SPECIAL PROTOCOL"
                        ),
                    ),
                )

            if temp_overlay.exists():
                temp_overlaid_mp4 = OUTPUT_DIR / f"temp_ov_{scene_id}.mp4"
                ok_ov = tg.apply_overlay_to_video(
                    input_video_path=output_mp4,
                    overlay_png_path=temp_overlay,
                    output_video_path=temp_overlaid_mp4,
                    start_time_sec=0.2,
                    duration_sec=max(1.0, duration - 0.4),
                    ffmpeg_bin=ffmpeg_bin,
                )
                if ok_ov and temp_overlaid_mp4.exists():
                    shutil.move(str(temp_overlaid_mp4), str(output_mp4))
                if temp_overlay.exists():
                    temp_overlay.unlink()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not apply overlay to Scene {scene_id}: {e}")

    return True


def render_single_clip(
    ffmpeg_bin: str,
    clip_candidates: list[Path],
    fallback_img_candidates: list[Path],
    scene_id: int,
    duration: float,
    output_mp4: Path,
    is_first: bool = False,
    is_last: bool = False,
    transition_sec: float = 0.15,
    scene_info: dict[str, Any] | None = None,
    allow_procedural_fallback: bool = False,
) -> bool:
    """Renders a single video clip or image with adaptive speed-matching and micro-transitions."""
    video_src = next((c for c in clip_candidates if c.is_file()), None)
    actual_img = next((c for c in fallback_img_candidates if c.is_file()), None)

    if not video_src and not actual_img:
        if allow_procedural_fallback:
            fallback_img = BROLL_DIR / f"scene_{scene_id}.jpg"
            create_procedural_broll_image(
                fallback_img, scene_id, f"Scene {scene_id}", scene_info=scene_info
            )
            actual_img = fallback_img
        else:
            quarantine_dir = (
                DATA_DIR / "quarantine" / f"scene_{scene_id}_missing_footage"
            )
            quarantine_dir.mkdir(parents=True, exist_ok=True)
            report = {
                "scene_id": scene_id,
                "error": "Missing real AI video footage in data/broll/. Procedural fallback is permanently disabled in DarkFactory production unless --allow-procedural-fallback or --production-mix zero_quota is used.",
                "searched_clips": [str(c) for c in clip_candidates],
                "timestamp": time.time(),
            }
            (quarantine_dir / "quarantine_report.json").write_text(
                json.dumps(report, indent=2), encoding="utf-8"
            )
            raise RuntimeError(
                f"CRITICAL: Scene {scene_id} has no real AI video footage in {BROLL_DIR}. "
                f"Procedural fallback is disabled for this production profile. "
                f"Use --production-mix zero_quota/--allow-procedural-fallback, add local broll/archive assets, "
                f"or generate premium clips via 'python src/google_flow_bot.py'. Quarantine: {quarantine_dir}"
            )

    fps = 30
    total_frames = int(duration * fps)

    fade_in = 0.35 if is_first else transition_sec
    fade_out = 0.40 if is_last else transition_sec
    fade_filter = f"fade=t=in:st=0:d={fade_in:.2f},fade=t=out:st={duration - fade_out:.3f}:d={fade_out:.2f}"

    if video_src:
        # Check source duration for adaptive speed matching
        src_dur = get_audio_duration(ffmpeg_bin, video_src)
        if src_dur > 0.5:
            pts_factor = duration / src_dur
            logger.info(
                f"Adaptive Speed-Matching for Scene {scene_id}: source {src_dur:.2f}s -> target {duration:.2f}s "
                f"(playback speed: {1.0 / pts_factor:.2f}x, pts_factor={pts_factor:.4f})"
            )
            speed_filter = f"setpts={pts_factor:.4f}*PTS,"
        else:
            speed_filter = ""

        logger.info(
            f"Using live b-roll video for Scene {scene_id}: {video_src.name} (dur: {duration:.2f}s)"
        )
        vf_pipeline = (
            f"{speed_filter}"
            f"scale=1920:1080:force_original_aspect_ratio=increase,"
            f"crop=1920:1080,"
            f"fps={fps},"
            f"{fade_filter},"
            f"format=yuv420p"
        )
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(video_src),
            "-t",
            f"{duration:.3f}",
            "-vf",
            vf_pipeline,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-an",
            str(output_mp4),
        ]
    else:
        assert actual_img is not None
        logger.info(
            f"Applying Anamorphic Ken-Burns zoom on image: {actual_img.name} (dur: {duration:.2f}s)"
        )
        zoom_expr = "min(zoom+0.0004,1.15)"
        vf_pipeline = (
            f"scale=8000:-1,"
            f"zoompan=z='{zoom_expr}':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps={fps},"
            f"{fade_filter},"
            f"format=yuv420p"
        )
        cmd = [
            ffmpeg_bin,
            "-y",
            "-loop",
            "1",
            "-i",
            str(actual_img),
            "-t",
            f"{duration:.3f}",
            "-vf",
            vf_pipeline,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-r",
            str(fps),
            "-an",
            str(output_mp4),
        ]

    res = subprocess.run(  # noqa: PLW1510
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        logger.error(f"Scene {scene_id} render failed: {res.stderr}")
        return False
    return True


def assemble_final_video(
    ffmpeg_bin: str,
    scene_videos: list[Path],
    audio_file: Path,
    srt_file: Path | None,
    output_video: Path,
    apply_lut: bool = True,
    apply_letterbox: bool = True,
    color_profile: str = "kodak_2383",
    burn_subtitles: bool = False,
) -> bool:
    """Concatenates scene clips, applies 3D LUT grade & 2.39:1 letterbox, muxes audio and optionally burns subtitles."""
    concat_list = OUTPUT_DIR / "video_concat_list.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        f.writelines(f"file '{v.resolve().as_posix()}'\n" for v in scene_videos)

    temp_stitched = OUTPUT_DIR / "temp_stitched.mp4"
    cmd_concat = [
        ffmpeg_bin,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-c",
        "copy",
        str(temp_stitched),
    ]
    res_concat = subprocess.run(  # noqa: PLW1510
        cmd_concat,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res_concat.returncode != 0:
        logger.error(
            f"FFmpeg video concat failed (code {res_concat.returncode}): {res_concat.stderr}"
        )
        return False

    logger.info(
        "Applying Historical Documentary Color Grade, 2.39:1 Cinema Letterbox & Master Processing..."
    )
    vf_filters = []

    # 1. Historical Documentary Color Grade (CinematicColorGrader with Kodak 2383 / Film Grain)
    if apply_lut:
        try:
            from src.video.cinematic_color import CinematicColorGrader

            grader = CinematicColorGrader(ffmpeg_bin=ffmpeg_bin)
            lut_path = ensure_cinematic_lut()
            lut_arg = lut_path if lut_path.is_file() else None
            grade_filter = grader.build_filter_graph(
                profile=color_profile,
                film_grain=True,
                letterbox_239=False,
                custom_lut_path=lut_arg,
            )
            vf_filters.append(grade_filter)
            logger.info(
                f"Using CinematicColorGrader profile '{color_profile}' with analog film grain."
            )
        except Exception as exc:  # noqa: BLE001
            lut_path = ensure_cinematic_lut()
            if lut_path.is_file():
                lut_clean = lut_path.resolve().as_posix().replace(":", "\\:")
                vf_filters.append(f"lut3d=file='{lut_clean}'")
                logger.info(
                    "Using 3D LUT: Kodak 2383 / Cold War Bleach-Bypass profile."
                )
            else:
                # High-grade fallback filter chain
                fallback_grade = (
                    "eq=contrast=1.10:brightness=-0.01:saturation=0.88,"
                    "colorbalance=rs=-0.03:gs=0.03:bs=0.01:rh=0.03:gh=0.01:bh=-0.03"
                )
                vf_filters.append(fallback_grade)
                logger.info(f"Using native FFmpeg Colorbalance fallback: {exc}")

    # 2. Cinema Letterbox (2.39:1 Anamorphic Scope = 140px black bars on 1080p canvas)
    if apply_letterbox:
        letterbox_cmd = "drawbox=x=0:y=0:w=iw:h=140:color=black:t=fill,drawbox=x=0:y=ih-140:w=iw:h=140:color=black:t=fill"
        vf_filters.append(letterbox_cmd)
        logger.info("Applied 2.39:1 Anamorphic Cinema Letterbox (140px top/bottom).")

    # 3. Subtitles (Clean Master default: only burned if burn_subtitles=True)
    if burn_subtitles and srt_file and srt_file.exists():
        srt_clean_path = srt_file.resolve().as_posix().replace(":", "\\:")
        # MarginV=30 centers text vertically inside the 140px bottom black bar for maximum theatrical readability
        subtitle_filter = (
            f"subtitles='{srt_clean_path}':"
            "force_style='FontName=Arial,FontSize=18,Bold=1,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=1,Outline=2,"
            "Shadow=1,Alignment=2,MarginV=30'"
        )
        vf_filters.append(subtitle_filter)
        logger.info(
            "Burning subtitles inside lower cinema letterbox matte (burn_subtitles=True)."
        )
    else:
        logger.info(
            "🎬 Clean Master mode: Speech subtitles excluded from video pixels; delivering external .SRT for native YouTube player CC."
        )

    vf_filters.append("format=yuv420p")
    vf_chain = ",".join(vf_filters)

    cmd_final = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(temp_stitched),
        "-i",
        str(audio_file),
        "-vf",
        vf_chain,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_video),
    ]

    res = subprocess.run(  # noqa: PLW1510
        cmd_final,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        logger.error(f"Final assembly failed: {res.stderr}")
        return False

    if temp_stitched.exists():
        temp_stitched.unlink()

    logger.info(f"✅ Final video master rendered: {output_video.name}")
    return True


def resolve_script_path(scripts_dir: Path | None = None, script_path: str | Path | None = None) -> Path:
    """Find the best screenplay manifest, preferring explicit path then Nolan canonical one."""
    base = scripts_dir or SCRIPTS_DIR
    if script_path:
        candidate = Path(script_path)
        if not candidate.is_absolute():
            candidate = PROJECT_ROOT / candidate
        return candidate
    script_path_resolved = base / "nolan_soviet_glitch.json"
    if not script_path_resolved.exists():
        script_path_resolved = base / "pilot_soviet_glitch.json"
    if not script_path_resolved.exists():
        candidates = list(base.glob("*soviet_glitch.json"))
        if candidates:
            script_path_resolved = candidates[0]
    return script_path_resolved


def _normalize_render_scene(scene: dict[str, Any], index: int) -> dict[str, Any]:
    s = dict(scene)
    if not s.get("scene_id"):
        scene_num = s.get("scene", index)
        s["scene_id"] = f"scene_{int(scene_num):02d}" if isinstance(scene_num, (int, float)) or str(scene_num).isdigit() else str(scene_num)
    if "estimated_duration_sec" not in s and s.get("duracao_sec"):
        s["estimated_duration_sec"] = float(s["duracao_sec"])
    return s


def _pick_first_existing(*paths: Path) -> Path:
    for p in paths:
        if p.exists():
            return p
    return paths[-1]


def resolve_allow_procedural_fallback(
    *,
    explicit: bool,
    dry_run: bool,
    production_mix: str | None,
) -> bool:
    """Resolve whether local procedural plates are allowed.

    ADR-027 zero-quota mode is intentionally offline-first: when no premium
    footage exists, the renderer may assemble local/procedural/Ken Burns plates
    without an extra test-only flag. Hybrid profiles keep the historical
    fail-closed production behavior unless explicitly overridden or dry-run.
    """
    if explicit or dry_run:
        return True
    return production_mix == "zero_quota"


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="DarkFactory Cinematic Video Renderer")
    parser.add_argument(
        "--limit-scenes",
        type=int,
        default=0,
        help="Limit number of scenes to render (0 for all)",
    )
    parser.add_argument(
        "--teaser", action="store_true", help="Render only the 3-scene teaser"
    )
    parser.add_argument(
        "--burn-subtitles",
        action="store_true",
        help="Burn speech subtitles directly into lower matte (default is Clean Master with external .SRT)",
    )
    parser.add_argument(
        "--allow-procedural-fallback",
        action="store_true",
        help="Force synthetic procedural plates when video files are missing (testing/emergency override)",
    )
    parser.add_argument(
        "--production-mix",
        choices=list_production_mix_profiles(),
        default=DEFAULT_PRODUCTION_MIX,
        help="Production mix profile; zero_quota enables local offline-first fallback",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate video generation / allow test fallback",
    )
    parser.add_argument(
        "--script",
        type=str,
        default="",
        help="Path to script/shotlist JSON (defaults to nolan/pilot soviet glitch)",
    )
    args, _ = parser.parse_known_args()
    allow_procedural = resolve_allow_procedural_fallback(
        explicit=args.allow_procedural_fallback,
        dry_run=args.dry_run,
        production_mix=args.production_mix,
    )

    BROLL_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LUTS_DIR.mkdir(parents=True, exist_ok=True)

    ffmpeg_bin = get_ffmpeg_binary()
    logger.info(f"Using FFmpeg: {ffmpeg_bin}")

    # Ensure LUT is ready
    ensure_cinematic_lut()

    script_path = resolve_script_path(script_path=args.script or None)
    with open(script_path, "r", encoding="utf-8") as f:
        script_data = json.load(f)

    scenes = [_normalize_render_scene(s, i) for i, s in enumerate(script_data.get("scenes", []), start=1) if isinstance(s, dict)]
    if args.teaser:
        scenes = scenes[:3]
    elif args.limit_scenes > 0:
        scenes = scenes[: args.limit_scenes]

    logger.info(
        f"Rendering pilot documentary: {script_data.get('title')} ({len(scenes)} scenes)"
    )

    # Discover durations from mastered audio files
    durations = []
    for s in scenes:
        s_id = s["scene_id"]
        mastered_audio = MASTERED_DIR / f"scene_{s_id}_mastered.mp3"
        if not mastered_audio.exists():
            mastered_audio = AUDIO_DIR / f"scene_{s_id}.mp3"

        if mastered_audio.exists():
            d = get_audio_duration(ffmpeg_bin, mastered_audio)
            durations.append(d)
        else:
            durations.append(s.get("estimated_duration_sec", 12.0))

    rendered_scenes = []
    num_scenes = len(scenes)
    for idx, (s, dur) in enumerate(zip(scenes, durations)):
        s_id = s["scene_id"]
        scene_mp4 = OUTPUT_DIR / f"temp_scene_{s_id}.mp4"
        is_first = idx == 0
        is_last = idx == num_scenes - 1
        logger.info(
            f"Rendering Scene {s_id} video track ({dur:.2f}s) [first={is_first}, last={is_last}]..."
        )
        code_video_clip = None
        try:
            from src.video.code_video_generator import find_code_video_clip

            code_video_clip = find_code_video_clip(script_path, s_id)
        except Exception as exc:  # noqa: BLE001 - integração aditiva, nunca bloqueia render
            logger.debug("Code-video clip lookup skipped for %s: %s", s_id, exc)

        success = render_scene_video(
            ffmpeg_bin=ffmpeg_bin,
            scene_id=s_id,
            duration=dur,
            output_mp4=scene_mp4,
            is_first=is_first,
            is_last=is_last,
            transition_sec=0.15,
            scene_info=s,
            allow_procedural_fallback=allow_procedural,
            code_video_clip=code_video_clip,
        )
        if success:
            rendered_scenes.append(scene_mp4)

    # Select final audio mix (with sound design & opening braam)
    mastered_candidates = sorted(MASTERED_DIR.glob("*_mastered.mp3")) if MASTERED_DIR.exists() else []
    full_mastered = mastered_candidates[-1] if mastered_candidates else MASTERED_DIR / "pilot_intro_full_mastered.mp3"
    final_audio = AUDIO_DIR / "pilot_final_audio_mix.mp3"
    if not final_audio.exists():
        final_audio = full_mastered
    if not final_audio.exists():
        final_audio = _pick_first_existing(
            AUDIO_DIR / "pilot_intro_full.mp3",
            AUDIO_DIR / "pilot_bm_george_mastered.mp3",
        )

    # Select subtitles
    srt_candidates = sorted(SUBS_DIR.glob("*_full.srt")) if SUBS_DIR.exists() else []
    preferred_srt = srt_candidates[-1] if srt_candidates else SUBS_DIR / "pilot_intro_full.srt"
    subtitles_file = _pick_first_existing(
        SUBS_DIR / "pilot_intro_mastered.srt",
        preferred_srt,
        SUBS_DIR / "pilot_intro_full.srt",
    )

    project_slug = (script_data.get("episode_id") or script_data.get("project_id") or "episode").lower().replace(" ", "_")
    final_output = OUTPUT_DIR / f"{project_slug}_final_1080p.mp4"

    dominant_look = (
        scenes[0].get("color_palette_archetype", "kodak_2383")
        if scenes
        else "kodak_2383"
    )

    logger.info(
        f"Assembling final video with Color Grade ({dominant_look}), Cinema Letterbox, Audio & Subtitles..."
    )
    success = assemble_final_video(
        ffmpeg_bin=ffmpeg_bin,
        scene_videos=rendered_scenes,
        audio_file=final_audio,
        srt_file=subtitles_file,
        output_video=final_output,
        apply_lut=True,
        apply_letterbox=True,
        color_profile=dominant_look,
        burn_subtitles=args.burn_subtitles,
    )

    # Deliver standalone .SRT adjacent to master video for YouTube CC player
    if subtitles_file and subtitles_file.exists():
        srt_master_dest = OUTPUT_DIR / "the_1983_soviet_glitch_final_1080p.srt"
        try:
            shutil.copy2(subtitles_file, srt_master_dest)
            logger.info(
                f"📄 Clean Master SRT subtitle exported to: {srt_master_dest.name}"
            )
        except Exception as ex:  # noqa: BLE001
            logger.warning(f"Could not copy master .srt: {ex}")

    # Universal OpenTimelineIO (.otio) Multi-Track Export
    try:
        from src.video.otio_exporter import (
            TimelineClipRef,
            TimelineMarker,
            UniversalTimelineExporter,
        )

        timeline_exporter = UniversalTimelineExporter(fps=30)
        v1_clips = []
        cur_offset = 0.0
        for s, dur in zip(scenes, durations):
            s_id = s.get("scene_id", 1)
            clip_path = BROLL_DIR / f"scene_{s_id}.mp4"
            if not clip_path.exists():
                clip_path = BROLL_DIR / f"scene_{s_id}.jpg"
            v1_clips.append(
                TimelineClipRef(
                    name=f"SCENE_{s_id}_{s.get('visual_style_type', 'HERO_SHOT')}",
                    media_path=str(clip_path.resolve()),
                    duration_sec=dur,
                    start_offset_sec=cur_offset,
                    track_type="Video",
                    track_index=1,
                )
            )
            cur_offset += dur

        a1_clips = [
            TimelineClipRef(
                name="A1_Master_Voice_Narration",
                media_path=str(final_audio.resolve()),
                duration_sec=cur_offset,
                start_offset_sec=0.0,
                track_type="Audio",
                track_index=1,
            )
        ]

        a2_clips = []
        ost_file = AUDIO_DIR / "pilot_ost_shepard_tone.mp3"
        if ost_file.exists():
            a2_clips.append(
                TimelineClipRef(
                    name="A2_Zimmer_Soundtrack",
                    media_path=str(ost_file.resolve()),
                    duration_sec=cur_offset,
                    start_offset_sec=0.0,
                    track_type="Audio",
                    track_index=2,
                )
            )

        v2_clips = []
        for s, dur in zip(scenes, durations):
            s_id = s.get("scene_id", 1)
            ol_path = (
                DATA_DIR / "final" / "motion_overlays" / f"overlay_scene_{s_id}.png"
            )
            if ol_path.exists():
                v2_clips.append(
                    TimelineClipRef(
                        name=f"V2_OVERLAY_{s_id}",
                        media_path=str(ol_path.resolve()),
                        duration_sec=min(dur, 6.0),
                        start_offset_sec=0.0,
                        track_type="Video",
                        track_index=2,
                    )
                )

        markers = [
            TimelineMarker(
                name=f"SCENE_{s.get('scene_id', i + 1)}",
                timecode_sec=sum(durations[:i]),
                color="RED",
                comment=s.get("timestamp_marker", f"Act {s.get('act_number', 1)}"),
            )
            for i, s in enumerate(scenes)
        ]

        timelines_dir = OUTPUT_DIR / "timelines"
        timelines_dir.mkdir(parents=True, exist_ok=True)
        otio_path = timelines_dir / "the_1983_soviet_glitch_timeline.otio"
        timeline_exporter.export_to_file(
            output_path=otio_path,
            timeline_name=f"{script_data.get('title', 'DarkFactory Pilot')} — Master Timeline",
            video_clips=v1_clips,
            audio_narration_clips=a1_clips,
            audio_music_clips=a2_clips,
            markers=markers,
            overlay_clips=v2_clips,
        )
        logger.info(
            f"🎬 Exported Master Multi-Track Timeline (.otio) to: {otio_path.name}"
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Could not export .otio timeline: {exc}")

    if success:
        # Clean up temporary scene mp4s and concat list
        for r in rendered_scenes:
            if r.exists():
                r.unlink()
        concat_list = OUTPUT_DIR / "video_concat_list.txt"
        if concat_list.exists():
            concat_list.unlink()

        size_mb = final_output.stat().st_size / (1024 * 1024)
        print("\n=======================================================")
        print("🎉 PILOT MASTER VIDEO COMPLETE!")
        print(f"   Output File: {final_output}")
        print(f"   Size: {size_mb:.2f} MB")
        print("   Resolution: 1920x1080 (2.39:1 Anamorphic Scope Letterbox)")
        print("   Color Grade: Cold War Kodak 2383 Bleach-Bypass 3D LUT")
        print("   Transitions: Micro Dip-to-Black (0.15s) Between Scenes")
        print("   Sound Design: Procedural Sub-Bass Braam Impact + Heartbeat + Sirens")
        if args.burn_subtitles:
            print("   Master Type: Burned-in Broadcast Typography")
        else:
            print(
                "   Master Type: Clean Master 1080p (Native YouTube .SRT Subtitles via Player CC)"
            )
            print(
                f"   Caption File: {OUTPUT_DIR / 'the_1983_soviet_glitch_final_1080p.srt'}"
            )
        print("=======================================================\n")
    else:
        logger.error(
            f"❌ Final video assembly failed! Output file {final_output} was not created."
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
