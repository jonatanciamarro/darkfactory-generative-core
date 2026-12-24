"""BBC/Netflix-style 20s motion test scene (IMP-0021 test harness).

Builds a 21s, 1080p24 scene from three edited shots using the Argon
Swiss-Telemetry engine (CSS 3D camera/parallax), a real archival portrait,
Kodak 2383 grading with film grain, synchronized Foley stems and the locally
synthesized Kokoro narration (data/output/motion_test_20s/narration_kokoro.wav).

Shot plan (narration offsets in parentheses):
  1. 0-7s   NETFLIX_OSINT_STAGE          - forensic workspace + orbital track
             (CLASSIFIED_DOSSIER_INVERSION was tested and rejected: its GSAP
             timeline stays on the polarity-title phase beyond a 7s shot.)
  2. 7-14s  ZSPACE_BUNKER_PARALLAX       - 3D parallax push toward the photo
  3. 14-21s RADAR_TELEMETRY              - anomaly splines / radar story beat
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageEnhance, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.video.argon_documentary_motion import (
    ArgonDocumentaryConfig,
    ArgonMotionArchetype,
    ArgonMotionEngine,
)
from src.video.cinematic_color import CinematicColorGrader
from src.video.ffmpeg_processor import (
    get_ffmpeg_binary,
    probe_duration_with_ffmpeg,
    probe_video,
)
from src.video.foley_library import FoleyLibrary

WORK_DIR = PROJECT_ROOT / "data" / "output" / "motion_test_bbc"
SOURCE_PHOTO = PROJECT_ROOT / "data" / "broll" / "stanislav_petrov_2016.jpg"
ENHANCED_PHOTO = PROJECT_ROOT / "data" / "broll" / "stanislav_petrov_2016_enhanced.jpg"
NARRATION = (
    PROJECT_ROOT / "data" / "output" / "motion_test_20s" / "narration_kokoro.wav"
)
FINAL_MP4 = WORK_DIR / "bbc_motion_test_20s_final.mp4"
FPS = 24
SHOT_SEC = 7.0


def enhance_photo() -> Path:
    """Upscale + archival treatment for the pinned portrait (2x Lanczos/grain)."""
    img = Image.open(SOURCE_PHOTO).convert("RGB")
    img = img.resize((img.width * 2, img.height * 2), Image.Resampling.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(1.06)
    img = ImageEnhance.Sharpness(img).enhance(1.35)
    arr = np.asarray(img).astype(np.float32)
    noise = np.random.default_rng(17).normal(0, 5.0, arr.shape[:2])[..., None]
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    out = Image.fromarray(arr).filter(ImageFilter.UnsharpMask(radius=2, percent=60))
    out.save(ENHANCED_PHOTO, quality=92)
    return ENHANCED_PHOTO


def render_shots(photo: Path) -> list[Path]:
    engine = ArgonMotionEngine(output_dir=WORK_DIR)
    shots = [
        ArgonDocumentaryConfig(
            scene_id=11,
            archetype=ArgonMotionArchetype.NETFLIX_OSINT_STAGE,
            title="SEPTEMBER 26, 1983",
            subtitle="THE NIGHT THE MACHINES CRIED WAR",
            narrative_thesis="Five signals. Twenty minutes. One duty officer.",
            telemetry_code="SERPUKHOV-15 // OKO-4",
            metrics={
                "INCOMING": "5 × ICBM",
                "WINDOW": "≈20 MIN",
                "DUTY OFFICER": "PETROV",
            },
            archival_image_path=str(photo),
            duration_sec=SHOT_SEC,
            fps=FPS,
        ),
        ArgonDocumentaryConfig(
            scene_id=12,
            archetype=ArgonMotionArchetype.ZSPACE_BUNKER_PARALLAX,
            title="TRUST THE MACHINES?",
            subtitle="THE BUNKER AT SERPUKHOV-15",
            narrative_thesis="The screens said war. The man hesitated.",
            telemetry_code="SERPUKHOV-15 // COMMAND BUNKER",
            metrics={
                "ALARM": "LAUNCH DETECTED",
                "PROTOCOL": "REPORT UP",
                "PETROV": "DOUBTS",
            },
            archival_image_path=str(photo),
            duration_sec=SHOT_SEC,
            fps=FPS,
        ),
        ArgonDocumentaryConfig(
            scene_id=13,
            archetype=ArgonMotionArchetype.RADAR_TELEMETRY,
            title="FIVE SIGNALS. ONE DOUBT.",
            subtitle="HE CHOSE DOUBT",
            narrative_thesis="And the world never knew how close it came.",
            telemetry_code="OKO-4 // ANOMALY LOCK",
            metrics={"ANOMALY": "+4.82σ", "CONFIDENCE": "FALLING", "DECISION": "HOLD"},
            archival_image_path=str(photo),
            duration_sec=SHOT_SEC,
            fps=FPS,
        ),
    ]
    paths: list[Path] = []
    for cfg in shots:
        out = WORK_DIR / f"shot_{cfg.scene_id}_{cfg.archetype.value}.mp4"
        engine.render_scene_clip(cfg, output_path=out)
        paths.append(out)
    return paths


def concat_shots(ffmpeg: str, shots: list[Path]) -> Path:
    out = WORK_DIR / "concat_silent.mp4"
    inputs: list[str] = []
    for shot in shots:
        inputs += ["-i", str(shot)]
    filter_graph = f"[0:v][1:v][2:v]concat=n=3:v=1:a=0,fps={FPS},format=yuv420p[v]"
    cmd = [
        ffmpeg,
        "-y",
        *inputs,
        "-filter_complex",
        filter_graph,
        "-map",
        "[v]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "17",
        str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=600)
    return out


def make_foley_stems() -> dict[str, Path]:
    library = FoleyLibrary()
    stems: dict[str, Path] = {}
    for name in ("stamp_slam", "radar_ping", "whoosh_subtle", "paper_rustle"):
        pcm = library.synthesize_sfx(name)
        if len(pcm) == 0:
            continue
        path = WORK_DIR / f"foley_{name}.wav"
        sf.write(str(path), pcm, 44100)
        stems[name] = path
    return stems


def final_mix(ffmpeg: str, graded_video: Path, stems: dict[str, Path]) -> Path:
    # Narration starts at 0.3s; foley hits land on edit beats (cuts at 7s/14s,
    # stamp slam when the dossier thesis lands, radar ping on anomaly lock).
    events: list[tuple[str, float, float]] = []  # (stem, delay_s, gain)
    if "stamp_slam" in stems:
        events.append(("stamp_slam", 7.0, 0.9))
    if "whoosh_subtle" in stems:
        events.append(("whoosh_subtle", 6.85, 0.35))
        events.append(("whoosh_subtle", 13.85, 0.35))
    if "radar_ping" in stems:
        events.append(("radar_ping", 14.3, 0.55))
    if "paper_rustle" in stems:
        events.append(("paper_rustle", 1.2, 0.30))

    used: list[tuple[str, float, float]] = []
    for name, delay, gain in events:
        if name in stems:
            used.append((name, delay, gain))

    cmd = [ffmpeg, "-y", "-i", str(graded_video), "-i", str(NARRATION)]
    for name, _delay, _gain in used:
        cmd += ["-i", str(stems[name])]
    delays = "".join(
        f"[{i + 2}:a]adelay={int(d * 1000)}|{int(d * 1000)},volume={g}[s{i}];"
        for i, (_n, d, g) in enumerate(used)
    )
    # Narration as reference track (delayed, padded); foley mixed under it.
    graph = (
        "[1:a]adelay=300|300[narr];"
        + delays
        + f"[narr]{''.join(f'[s{i}]' for i in range(len(used)))}"
        + f"amix=inputs={1 + len(used)}:normalize=0:dropout_transition=0,"
        "loudnorm=I=-14:TP=-1.0:LRA=11,alimiter=limit=0.89,apad[a]"
    )
    cmd += [
        "-filter_complex",
        graph,
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-t",
        "21",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(FINAL_MP4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"final mix failed:\n{proc.stderr[-2000:]}")
    return FINAL_MP4


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg_binary()
    photo = enhance_photo()
    print(f"[1/5] archival photo enhanced: {photo}")
    shots = render_shots(photo)
    print(f"[2/5] shots rendered: {[str(s) for s in shots]}")
    concat = concat_shots(ffmpeg, shots)
    print(f"[3/5] concatenated: {concat}")
    grader = CinematicColorGrader(ffmpeg)
    graded = WORK_DIR / "graded_silent.mp4"
    ok = grader.apply_grade(concat, graded)
    print(f"[3/5] kodak2383 grade+grain ok={ok}: {graded}")
    stems = make_foley_stems()
    print(f"[4/5] foley stems: {sorted(stems)}")
    final = final_mix(ffmpeg, graded, stems)
    props = probe_video(final)
    print(f"[5/5] FINAL {final}")
    print(
        f"SPECS {props.width}x{props.height} @{props.fps}fps "
        f"{props.duration_seconds}s {props.video_codec}+{props.audio_codec} "
        f"{props.filesize_bytes / 1048576:.2f}MB narr={probe_duration_with_ffmpeg(NARRATION):.2f}s"
    )
    for t in (3, 10, 17):
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-v",
                "error",
                "-ss",
                str(t),
                "-i",
                str(final),
                "-frames:v",
                "1",
                str(WORK_DIR / f"frame_{t}s.jpg"),
            ],
            timeout=120,
            check=False,
        )


if __name__ == "__main__":
    main()
