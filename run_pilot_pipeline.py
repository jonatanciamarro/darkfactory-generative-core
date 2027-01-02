#!/usr/bin/env python3
"""DarkFactory Pilot Production Orchestrator.

One-click command center to produce the pilot documentary:
  - Step 0: Pre-Flight Auth & Session Gate (Google Flow & RunningHub session verification)
  - Step 1: Direct (Nolan Dark History Director Screenplay Synthesis)
  - Step 2: Research Engine (Wikipedia Ground-Truth Extraction)
  - Step 3: Google Flow Stealth Bot & Real AI Video Generation (Veo 3.1 & Omni Flash + MiniMax H3 fallback)
  - Step 4: TTS / Audio Ingestion (CosyVoice 3 Instruct 2, Kokoro-82M, or Edge-TTS)
  - Step 5: Broadcast Studio Mastering & SRT Synchronization
  - Step 6: 4-Stem Master Audio Mixer & Dynamic Sidechain Ducking
  - Step 7: Video B-Roll Rendering & Final 1080p Master Assembly
  - Step 8: Shorts Generator (YouTube Shorts 9:16 cuts)
  - Step 9: YouTube Compliance QC
  - Step 10: YouTube Algorithm Booster
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from src.pipeline_checkpoints import PipelineCheckpointStore
from src.production_mix import (
    DEFAULT_PRODUCTION_MIX,
    get_production_mix,
    list_production_mix_profiles,
)

# Force UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
CHECKPOINT_PATH = PROJECT_ROOT / "data" / "pipeline_state" / "checkpoints.json"


def _resolve_python_executable(project_root: Path) -> str:
    """Resolve the project virtualenv interpreter across platforms, else the current one."""
    candidates = (
        project_root / ".venv" / "Scripts" / "python.exe",
        project_root / ".venv" / "bin" / "python",
        project_root / "venv" / "Scripts" / "python.exe",
        project_root / "venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return sys.executable


# Auto-resolve virtual environment Python if available (Windows, Linux or macOS)
PYTHON_EXE = _resolve_python_executable(PROJECT_ROOT)

DRY_RUN_SUPPORTED = {
    "auth_gate.py",
    "google_flow_bot.py",
    "generate_code_videos.py",
    "generate_motion_assets.py",
    "generate_pilot_audio.py",
    "render_pilot_video.py",
    "youtube_publisher.py",
}


def run_script(
    script_name: str, dry_run: bool = False, extra_args: list | None = None
) -> bool:
    target = SRC_DIR / script_name
    print("\n=======================================================")
    print(f"🎬 EXECUTING: {script_name}")
    print("=======================================================")
    cmd = [PYTHON_EXE, "-u", str(target)]
    if dry_run and script_name in DRY_RUN_SUPPORTED:
        cmd.append("--dry-run")
    if extra_args:
        cmd.extend(extra_args)
    res = subprocess.run(cmd)  # noqa: PLW1510
    return res.returncode == 0


def clean_pipeline_cache(max_age_days: int = 7) -> None:
    """Purges quarantine directories older than max_age_days and cleans browser cache."""
    import shutil
    import time

    quarantine_dir = PROJECT_ROOT / "data" / "quarantine"
    now = time.time()
    cutoff = now - (max_age_days * 86400)
    purged_count = 0

    if quarantine_dir.exists():
        for item in quarantine_dir.iterdir():
            try:
                mtime = item.stat().st_mtime
                if mtime < cutoff:
                    if item.is_dir():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        item.unlink(missing_ok=True)
                    purged_count += 1
            except Exception as e:  # noqa: BLE001
                print(f"Warning purging {item.name}: {e}")
    print(
        f"🧹 Cleaned {purged_count} expired quarantine items (> {max_age_days} days old)."
    )

    # Clean chrome_session Cache directories
    chrome_sessions = PROJECT_ROOT / "chrome_session"
    cache_cleaned = 0
    if chrome_sessions.exists():
        for cache_path in chrome_sessions.glob("**/Cache*"):
            try:
                if cache_path.is_dir():
                    shutil.rmtree(cache_path, ignore_errors=True)
                    cache_cleaned += 1
            except Exception:  # noqa: BLE001, S110
                pass
    print(f"🧹 Cleaned {cache_cleaned} browser cache directories.")


FLOW_STEP = "google_flow_bot.py"
AUTH_GATE_STEP = "auth_gate.py"
PREMIUM_QUOTA_STEPS = {FLOW_STEP, AUTH_GATE_STEP}


def apply_production_mix_flags(
    steps: list[str], *, no_ai_shots: bool = False, profile: str | None = None
) -> list[str]:
    """Apply production mix flags to a planned step list.

    --no-ai-shots removes the Flow/AI generation step so the episode can be
    assembled from motion + broll/archive + narration (skeleton-first fallback).
    Zero-quota profile also blocks premium auth/generation steps to avoid
    accidental quota consumption.
    """
    planned = list(steps)
    effective_no_ai_shots = no_ai_shots
    if profile == "zero_quota":
        effective_no_ai_shots = True
        planned = [step for step in planned if step not in PREMIUM_QUOTA_STEPS]
        return planned
    if effective_no_ai_shots:
        planned = [step for step in planned if step != FLOW_STEP]
    return planned


def apply_profile_step_args(
    step: str,
    extra_args: list[str],
    *,
    profile: str | None,
    allow_procedural_fallback: bool = False,
) -> list[str]:
    """Apply production-profile arguments supported by each child script.

    Only flags that exist in the target script's CLI are added. In particular,
    ``generate_motion_assets.py`` owns render-profile flags and must not receive
    orchestrator-only flags such as ``--no-ai-shots``.
    """
    args = list(extra_args)
    effective_profile = profile or DEFAULT_PRODUCTION_MIX

    if step == "render_pilot_video.py" and "--production-mix" not in args:
        args.extend(["--production-mix", effective_profile])

    if (
        allow_procedural_fallback
        and step in ("google_flow_bot.py", "render_pilot_video.py")
        and "--allow-procedural-fallback" not in args
    ):
        args.append("--allow-procedural-fallback")

    return args


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DarkFactory Pilot Production Orchestrator"
    )
    parser.add_argument(
        "--step",
        choices=[
            "auth",
            "direct",
            "research",
            "flow",
            "tts",
            "tts-local",
            "master",
            "sound",
            "motion",
            "code-video",
            "video",
            "editorial-qa",
            "shorts",
            "qc",
            "boost",
            "publish",
            "all",
            "all-local",
        ],
        default=None,
        help="Step to execute",
    )
    parser.add_argument(
        "--phase",
        choices=[
            "auth",
            "research",
            "script",
            "visual",
            "audio",
            "video",
            "render",
            "assembly",
            "all",
        ],
        default=None,
        help="Cinematic phase to execute (alias mapping to pipeline steps)",
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Historical topic or declassified incident title for generation",
    )
    parser.add_argument(
        "--teaser",
        action="store_true",
        help="Execute teaser slice (Scenes 1 to 3) with Google Flow + Overlays + Master",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in dry-run mode for API / browser services",
    )
    parser.add_argument(
        "--allow-procedural-fallback",
        action="store_true",
        help="Allow procedural cinematic plates when generative API is unavailable",
    )
    parser.add_argument(
        "--clean-cache",
        action="store_true",
        help="Purge quarantine artifacts older than 7 days and clear browser cache",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip steps already completed with the same inputs (IMP-0015 checkpoints)",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Clear pipeline checkpoints before running",
    )
    parser.add_argument(
        "--no-ai-shots",
        action="store_true",
        help="Skeleton-first fallback: skip Google Flow AI shot generation (use motion+broll+archive only)",
    )
    parser.add_argument(
        "--production-mix",
        choices=list_production_mix_profiles(),
        default=DEFAULT_PRODUCTION_MIX,
        help="Production mix profile (AI/motion/broll-archive budget contract)",
    )
    parser.add_argument(
        "--render-profile",
        choices=["draft", "master", "1920x1080@30fps", "1920x1080@30", "1080p", "720p"],
        default="draft",
        help="Motion render profile for episodes (default: draft=1280x720@24fps; use master/1920x1080@30fps for final render)",
    )
    parser.add_argument(
        "--shotlist",
        default="",
        help="Path to episode shotlist JSON (used by fact-check gate and production planning)",
    )
    args = parser.parse_args()

    if args.clean_cache:
        clean_pipeline_cache()
        if not args.step and not args.phase:
            sys.exit(0)

    checkpoint_store = PipelineCheckpointStore(CHECKPOINT_PATH)
    if args.fresh:
        checkpoint_store.reset()
        print(f"[CHECKPOINTS] Cleared: {CHECKPOINT_PATH}")

    print("\n" + "=" * 65)
    mix = get_production_mix(args.production_mix)
    print(
        f"[PRODUCTION MIX] {mix['profile']}: AI {mix['ai_video_pct']}% / Motion {mix['motion_pct']}% / Broll+Archive {mix['broll_archive_pct']}%"
    )
    effective_no_ai_shots = (
        args.no_ai_shots
        or mix.get("fallback_mode") == "no_ai_shots"
        and mix.get("ai_video_pct", 1) == 0
    )
    if effective_no_ai_shots:
        reason = (
            "profile zero-quota"
            if args.production_mix == "zero_quota"
            else "--no-ai-shots"
        )
        print(
            f"[PRODUCTION MIX] {reason} enabled: skipping premium Flow/auth quota steps (skeleton-first fallback)"
        )
    print("🏛️ DARKFACTORY CANONICAL PRODUCTION STANDARDS (v2.0)")
    print("=" * 65)
    print(
        "  [1] Auth Gate: Google Flow + RunningHub + Flow Music (Sessões Obrigatórias)"
    )
    print(
        "  [2] Video Dual-Shot: Google Flow Veo 3.1 & Omni Flash (Fallback: MiniMax H3)"
    )
    print(
        "  [3] Narração Estelar: CosyVoice 3 (Fallback: Kokoro-82M com Narrator Lock)"
    )
    print(
        "  [4] Trilha Sonora: Flow Music Hans Zimmer/Lyria (Fallback: MiniMax Music 3)"
    )
    print(
        "  [5] Sound Design: Biblioteca Curada CC0 Gratuita (Whooshes, Selos, Teletipos)"
    )
    print("  [6] GPU Economy: Cancelamento Instantâneo RunningHub Pós-Download")
    print("=" * 65)
    if args.topic:
        print(f"🎯 EPISODE TOPIC: {args.topic}")
    print("=" * 65 + "\n")

    steps = []
    # If phase is specified, map to corresponding steps
    if args.phase:
        if args.phase == "auth":
            steps = ["auth_gate.py"]
        elif args.phase == "research":
            steps = ["auth_gate.py", "research_engine.py"]
        elif args.phase == "script":
            steps = ["auth_gate.py", "research_engine.py", "nolan_director.py"]
        elif args.phase == "visual":
            steps = [
                "auth_gate.py",
                "google_flow_bot.py",
                "generate_code_videos.py",
                "generate_motion_assets.py",
            ]
        elif args.phase == "audio":
            steps = [
                "auth_gate.py",
                "generate_pilot_audio.py",
                "cosyvoice_master.py",
                "audio_mixer_master.py",
            ]
        elif args.phase == "video":
            steps = [
                "auth_gate.py",
                "google_flow_bot.py",
                "generate_code_videos.py",
                "generate_motion_assets.py",
                "render_pilot_video.py",
            ]
        elif args.phase in ("render", "assembly"):
            steps = [
                "render_pilot_video.py",
                "shorts_generator.py",
                "youtube_compliance_qc.py",
                "youtube_algorithm_booster.py",
            ]
        elif args.phase in ("boost", "seo"):
            steps = ["youtube_algorithm_booster.py"]
        elif args.phase == "all":
            steps = [
                "auth_gate.py",
                "research_engine.py",
                "nolan_director.py",
                "google_flow_bot.py",
                "generate_code_videos.py",
                "generate_motion_assets.py",
                "generate_pilot_audio.py",
                "cosyvoice_master.py",
                "audio_mixer_master.py",
                "render_pilot_video.py",
                "shorts_generator.py",
                "youtube_compliance_qc.py",
                "youtube_algorithm_booster.py",
            ]
    else:
        # Default step is "all" if neither step nor phase provided
        step_val = args.step or "all"
        if step_val == "auth":
            steps = ["auth_gate.py"]
        elif step_val == "research":
            steps = ["research_engine.py"]
        elif step_val == "direct":
            steps = ["nolan_director.py"]
        elif step_val == "flow":
            steps = ["google_flow_bot.py"]
        elif step_val == "motion":
            steps = ["generate_motion_assets.py"]
        elif step_val in ("code-video", "code_video", "codevideo"):
            steps = ["generate_code_videos.py"]
        elif step_val == "tts" or step_val == "tts-local":
            steps = ["generate_pilot_audio.py"]
        elif step_val == "master":
            steps = ["cosyvoice_master.py"]
        elif step_val == "sound":
            steps = ["audio_mixer_master.py"]
        elif step_val == "video":
            steps = [
                "google_flow_bot.py",
                "generate_motion_assets.py",
                "editorial_qa_gate.py",
                "fact_check_gate.py",
                "render_pilot_video.py",
            ]
        elif step_val == "editorial-qa":
            steps = ["editorial_qa_gate.py"]
        elif step_val == "shorts":
            steps = ["shorts_generator.py"]
        elif step_val == "qc":
            steps = ["youtube_compliance_qc.py"]
        elif step_val == "boost":
            steps = ["youtube_algorithm_booster.py"]
        elif step_val == "publish":
            steps = ["youtube_publisher.py"]
        elif step_val in ("all", "all-local"):
            steps = [
                "auth_gate.py",
                "research_engine.py",
                "nolan_director.py",
                "google_flow_bot.py",
                "generate_code_videos.py",
                "generate_motion_assets.py",
                "generate_pilot_audio.py",
                "cosyvoice_master.py",
                "editorial_qa_gate.py",
                "fact_check_gate.py",
                "audio_mixer_master.py",
                "render_pilot_video.py",
                "shorts_generator.py",
                "youtube_compliance_qc.py",
                "youtube_algorithm_booster.py",
            ]

    steps = apply_production_mix_flags(
        steps, no_ai_shots=effective_no_ai_shots, profile=args.production_mix
    )

    for s in steps:
        extra = []
        if args.topic and s in (
            "nolan_director.py",
            "research_engine.py",
            "youtube_algorithm_booster.py",
        ):
            extra.extend(["--topic", args.topic])
        if args.shotlist and s == "fact_check_gate.py":
            extra.extend(["--path", args.shotlist])
        if args.shotlist and s == "editorial_qa_gate.py":
            extra.extend(["--shotlist", args.shotlist])
        if args.shotlist and s == "generate_pilot_audio.py":
            extra.extend(["--script", args.shotlist])
        if args.shotlist and s in (
            "render_pilot_video.py",
            "generate_motion_assets.py",
            "generate_code_videos.py",
        ):
            extra.extend(["--script", args.shotlist])
        if s == "generate_code_videos.py":
            extra.extend(["--profile", args.render_profile])
            if args.shotlist and not args.teaser:
                extra.append("--all")
        if s == "nolan_director.py":
            # Auto-wire pre-researched Step 1 dossier if present
            dossier_candidates = [
                PROJECT_ROOT / "data" / "scripts" / "research_soviet_glitch.json",
                PROJECT_ROOT
                / "data"
                / "processed"
                / "research_dossiers"
                / "stanislav_petrov.json",
            ]
            for dc in dossier_candidates:
                if dc.exists():
                    extra.extend(["--research-dossier", str(dc)])
                    break
        if s == "generate_pilot_audio.py" and (args.step in ("tts-local", "all-local")):
            extra.extend(["--engine", "kokoro"])
        if s == "youtube_publisher.py":
            video_file = (
                PROJECT_ROOT
                / "data"
                / "output"
                / "the_1983_soviet_glitch_final_1080p.mp4"
            )
            pub_title = args.topic or "The 1983 Glitch: 20 Minutes to Armageddon"
            extra.extend(
                [
                    "--video",
                    str(video_file),
                    "--title",
                    pub_title,
                ]
            )
        if s == "youtube_compliance_qc.py":
            video_file = (
                PROJECT_ROOT
                / "data"
                / "output"
                / "the_1983_soviet_glitch_final_1080p.mp4"
            )
            extra.extend(
                [
                    "--title",
                    "The 1983 Glitch: 20 Minutes to Armageddon",
                    "--video",
                    str(video_file),
                ]
            )
        if args.teaser:
            if s == "nolan_director.py":
                extra.extend(
                    [
                        "--mode",
                        "teaser",
                        "--output",
                        str(
                            PROJECT_ROOT
                            / "data"
                            / "scripts"
                            / "nolan_soviet_glitch_teaser.json"
                        ),
                    ]
                )
            elif s in (
                "google_flow_bot.py",
                "generate_code_videos.py",
                "generate_motion_assets.py",
                "generate_pilot_audio.py",
                "render_pilot_video.py",
            ):
                extra.append("--teaser")
        if s == "generate_motion_assets.py":
            extra.extend(["--profile", args.render_profile])
        if s == "audio_mixer_master.py":
            extra.extend(["--production-mix", args.production_mix])
        extra = apply_profile_step_args(
            s,
            extra,
            profile=args.production_mix,
            allow_procedural_fallback=args.allow_procedural_fallback,
        )
        signature = PipelineCheckpointStore.signature(s, extra, args.dry_run)
        if args.resume and checkpoint_store.is_completed(s, signature):
            print(f"[RESUME] Step already completed, skipping: {s}")
            continue

        step_started = time.perf_counter()
        success = run_script(s, dry_run=args.dry_run, extra_args=extra)
        step_duration = time.perf_counter() - step_started
        if success:
            checkpoint_store.mark_completed(s, signature, step_duration)
        else:
            checkpoint_store.mark_failed(s, signature, f"{s} exited non-zero")
        if not success:
            print(f"\n❌ Pipeline failed at step: {s}", file=sys.stderr)
            sys.exit(1)

        # ADR-HardGate: Verify 27-Book Story Audit score after nolan_director step
        if s == "nolan_director.py":
            manifest_file = (
                PROJECT_ROOT
                / "data"
                / "scripts"
                / (
                    "nolan_soviet_glitch_teaser.json"
                    if args.teaser
                    else "nolan_soviet_glitch.json"
                )
            )
            if manifest_file.exists():
                try:
                    with open(manifest_file, "r", encoding="utf-8") as mf:
                        m_data = json.load(mf)
                    audit = m_data.get("story_audit", {})
                    score = audit.get("overall_retention_score", 0)
                    is_ready = audit.get("is_production_ready", False)
                    print(
                        f"\n📖 [HARD GATE] Story Audit: Score={score}/100, Grade={audit.get('grade')}, Ready={is_ready}"
                    )
                    if score < 70:
                        print(
                            "❌ Pipeline aborted: Story retention score below 70 threshold.",
                            file=sys.stderr,
                        )
                        sys.exit(1)
                except Exception as ex:  # noqa: BLE001
                    print(f"⚠️ Warning reading story audit: {ex}")

    print("\n🎉 ALL STEPS COMPLETED SUCCESSFULLY!")
    print(
        f"Output video ready at: {PROJECT_ROOT / 'data' / 'output' / 'the_1983_soviet_glitch_final_1080p.mp4'}"
    )


if __name__ == "__main__":
    main()
