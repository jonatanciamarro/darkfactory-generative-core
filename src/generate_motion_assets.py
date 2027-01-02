#!/usr/bin/env python3
"""DarkFactory Motion Assets Pre-Synthesis Engine (Pipeline Step 3.5).

Pre-generates all vector motion graphics, tactical maps, CAD isometric blueprints,
4K archival upscaled stills, and tactical HUD overlays immediately after AI video takes:
1. Tactical Vector Maps: Offline GSAP/OpenCV map animations via MapAnimator.
2. CAD Isometric Blueprints & Dossiers: HyperFramesMotionEngine motion clips.
3. 4K Archival Photo Upscaling: SeedVR 2.5 4K enhancement via SeedVR25Upscaler.
4. Broadcast Tactical Graphics: High-DPI HUDs and classified stamps via TacticalGraphicsEngine.
5. Auto-populates data/final/motion_overlays/ and links to data/broll/ for instant video assembly.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import time
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

# Force UTF-8 encoding on Windows consoles (ADR-01)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001, S110
        pass

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("MotionAssetGenerator")

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Deferred until BASE_DIR is on sys.path: this file also runs as a script (Step 3.5).
from src.video.motion_brief_compiler import (
    compile_episode,
    episode_file_stem,
    write_plan_outputs,
)
from src.video.render_progress import (
    FrameProgressCallback,
    RenderJobSpec,
    RenderProgressTracker,
    RenderTimingHistory,
    estimate_render,
    format_estimate,
    make_render_job,
)

DATA_DIR = BASE_DIR / "data"
SCRIPTS_DIR = DATA_DIR / "scripts"
BROLL_DIR = DATA_DIR / "broll"
OUTPUT_DIR = DATA_DIR / "output"
MOTION_DIR = DATA_DIR / "final" / "motion_overlays"
MAPS_DIR = MOTION_DIR / "maps"
IMAGES_4K_DIR = DATA_DIR / "final" / "images_4k"


def resolve_script_path(specified_path: str | None = None) -> Path:
    """Find the best screenplay manifest to process."""
    if specified_path:
        p = Path(specified_path).resolve()
        if p.is_file():
            return p

    candidates = [
        SCRIPTS_DIR / "nolan_soviet_glitch.json",
        SCRIPTS_DIR / "nolan_soviet_glitch_teaser.json",
        SCRIPTS_DIR / "pilot_soviet_glitch.json",
    ]
    for c in candidates:
        if c.is_file():
            return c

    all_found = list(SCRIPTS_DIR.glob("*soviet_glitch*.json"))
    if all_found:
        return all_found[0]

    raise FileNotFoundError("No screenplay manifest found in data/scripts/")


@dataclass(frozen=True)
class _JobSpec:
    """Render-job fields shared by the plan append/cache helpers."""

    engine: str
    s_id: int
    duration: float
    fps: int
    width: int
    height: int


@dataclass
class _SceneWorkContext:
    """Per-scene working state threaded through the scene processing helpers."""

    s: dict[str, Any]
    s_id: Any
    style: str
    dur: float
    results: dict[str, Any]
    tracker: RenderProgressTracker | None
    jobs_by_scene: dict[int, dict[str, RenderJobSpec]]


# IMP-0033: render profiles for iteration speed (master preserves legacy defaults)
_RENDER_PROFILES: dict[str, dict[str, int]] = {
    "master": {"width": 1920, "height": 1080, "motion_fps": 30, "map_fps": 24},
    "draft": {"width": 1280, "height": 720, "motion_fps": 24, "map_fps": 24},
}
_RENDER_PROFILE_ALIASES: dict[str, str] = {
    "master": "master",
    "draft": "draft",
    "1920x1080@30fps": "master",
    "1920x1080@30": "master",
    "1080p": "master",
    "1080p30": "master",
    "1280x720@24fps": "draft",
    "1280x720@24": "draft",
    "720p": "draft",
    "720p24": "draft",
}


def _normalize_render_profile(value: str) -> str:
    key = str(value or "master").strip().lower()
    resolved = _RENDER_PROFILE_ALIASES.get(key)
    if resolved is None:
        raise ValueError(
            f"Unknown render profile: {value!r}. Expected one of {sorted(_RENDER_PROFILE_ALIASES)}"
        )
    return resolved


@dataclass(frozen=True)
class _MotionAssetOptions:
    """Settings bundle for MotionAssetPipeline (IMP-0025 slice 12)."""

    broll_dir: Path | str | None = None
    dry_run: bool = False
    force: bool = False
    enable_cinetic: bool = True
    enable_argon: bool = True
    enable_render_progress: bool = True
    profile: str = "master"
    use_motion_brief: bool = False
    motion_plan_dir: Path | str | None = None
    brief_profile: str = "zero_quota"

    @classmethod
    def from_legacy(cls, legacy: dict[str, Any]) -> _MotionAssetOptions:
        valid = {f.name for f in fields(cls)}
        unknown = sorted(set(legacy) - valid)
        if unknown:
            raise TypeError(
                f"MotionAssetPipeline got unexpected keyword argument(s): {', '.join(unknown)}"
            )
        return cls(**legacy)


class MotionAssetPipeline:
    """Orchestrates pre-synthesis of motion graphics and tactical visual assets."""

    def __init__(
        self,
        output_dir: Path | str | None = None,
        *,
        options: _MotionAssetOptions | None = None,
        **legacy_kwargs: Any,
    ) -> None:
        if options is not None and legacy_kwargs:
            raise TypeError(
                "MotionAssetPipeline: pass either options= or legacy keyword arguments, not both"
            )
        opts = (
            options
            if options is not None
            else _MotionAssetOptions.from_legacy(legacy_kwargs)
        )
        self.output_dir = (
            Path(output_dir).resolve() if output_dir else MOTION_DIR.resolve()
        )
        self.broll_dir = (
            Path(opts.broll_dir).resolve() if opts.broll_dir else BROLL_DIR.resolve()
        )
        self.dry_run = opts.dry_run
        self.force = opts.force
        self.enable_cinetic = opts.enable_cinetic
        self.enable_argon = opts.enable_argon
        self.enable_render_progress = opts.enable_render_progress
        self.profile = _normalize_render_profile(opts.profile)
        preset = _RENDER_PROFILES[self.profile]
        self.target_width = int(preset["width"])
        self.target_height = int(preset["height"])
        self.motion_fps = int(preset["motion_fps"])
        self.map_fps = int(preset["map_fps"])

        # Motion Brief Compiler (ADR-027 Fatia 1): quando ativo, os builders
        # de DTO (Netflix/Argon) passam a consumir o plano compilado do roteiro.
        self.use_motion_brief = opts.use_motion_brief
        self.brief_profile = opts.brief_profile
        self.motion_plan_dir = (
            Path(opts.motion_plan_dir).resolve()
            if opts.motion_plan_dir
            else (BASE_DIR / "data" / "processed" / "motion")
        )
        self._briefs_by_scene: dict[int, Any] = {}

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.broll_dir.mkdir(parents=True, exist_ok=True)
        MAPS_DIR.mkdir(parents=True, exist_ok=True)
        IMAGES_4K_DIR.mkdir(parents=True, exist_ok=True)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def generate_tactical_map_for_scene(
        self,
        scene: dict[str, Any],
        duration_sec: float = 4.5,
        on_frame: FrameProgressCallback | None = None,
    ) -> Path | None:
        """Renders an animated tactical vector map for a scene."""
        scene_id = scene.get("scene_id", 1)
        map_out = MAPS_DIR / f"tactical_map_scene_{scene_id}.mp4"

        if map_out.is_file() and not self.force:
            logger.info(
                f"Tactical map for Scene {scene_id} already exists: {map_out.name}"
            )
            return map_out

        try:
            from src.video.map_animator import MapAnimator, MapPin, MapRoute

            animator = MapAnimator(output_dir=MAPS_DIR)
            theater = "europe_cold_war"
            pins = [
                MapPin(
                    label="SERPUKHOV-15",
                    lat=54.91,
                    lon=37.41,
                    timestamp_sec=0.4,
                    color_hex="#EF4444",
                ),
                MapPin(
                    label="MOSCOW",
                    lat=55.75,
                    lon=37.61,
                    timestamp_sec=0.8,
                    color_hex="#38BDF8",
                ),
            ]
            routes = [
                MapRoute(
                    origin_lat=47.5,
                    origin_lon=-111.3,
                    dest_lat=54.91,
                    dest_lon=37.41,
                    label="MINUTEMAN-III TRAJECTORY",
                    color_hex="#F59E0B",
                )
            ]

            title = scene.get("timestamp_marker", "TACTICAL TELEMETRY")
            subtitle = scene.get("hook_category", "THEATER OF OPERATIONS")

            res = animator.render_map_animation(
                title=title[:40],
                subtitle=subtitle[:50],
                theater=theater,
                pins=pins,
                routes=routes,
                duration_sec=duration_sec,
                width=self.target_width,
                height=self.target_height,
                fps=self.map_fps,
                on_frame=on_frame,
            )

            if res.success and res.video_path and Path(res.video_path).is_file():
                # Copy or symlink to final map_out
                final_path = Path(res.video_path)
                logger.info(
                    f"Generated tactical map video for Scene {scene_id}: {final_path.name}"
                )
                return final_path
            else:
                logger.warning(
                    f"Map render returned unsuccessful for Scene {scene_id}: {res.error}"
                )
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Failed to generate tactical map for Scene {scene_id}: {exc}")

        return None

    def generate_hyperframes_clip_for_scene(
        self,
        scene: dict[str, Any],
        duration_sec: float = 5.0,
        on_frame: FrameProgressCallback | None = None,
    ) -> Path | None:
        """Renders an animated isometric CAD blueprint or declassified dossier."""
        scene_id = scene.get("scene_id", 1)
        style = scene.get("visual_style_type", "ANATOMY_ISOMETRIC")
        if style == "DECLASSIFIED_DOSSIER":
            template = "declassified_dossier"
        elif "blueprint" in style.lower():
            template = "blueprint_notebook"
        else:
            template = "anatomy_mechanical"

        clip_out = self.output_dir / f"hyperframes_scene_{scene_id}_{template}.mp4"
        if clip_out.is_file() and not self.force:
            logger.info(
                f"HyperFrames clip for Scene {scene_id} already exists: {clip_out.name}"
            )
            return clip_out

        try:
            from src.video.hyperframes_engine import HyperFramesMotionEngine

            engine = HyperFramesMotionEngine(output_dir=self.output_dir)
            title = scene.get("timestamp_marker", "CLASSIFIED DOSSIER")
            subtitle = scene.get("act_title", "TACTICAL BLUEPRINT")

            res = engine.render_motion_clip(
                template=template,
                title=title[:38],
                subtitle=subtitle[:45],
                output_path=clip_out,
                duration_sec=duration_sec,
                width=self.target_width,
                height=self.target_height,
                fps=self.motion_fps,
                force_procedural=True,  # Fast offline deterministic render
                muted=True,
                on_frame=on_frame,
            )

            if (
                res.success
                and res.output_video_path
                and Path(res.output_video_path).is_file()
            ):
                logger.info(
                    f"Generated HyperFrames clip for Scene {scene_id}: {res.output_video_path.name}"
                )
                return Path(res.output_video_path)
        except Exception as exc:  # noqa: BLE001
            logger.error(
                f"Failed to generate HyperFrames clip for Scene {scene_id}: {exc}"
            )

        return None

    def generate_4k_archival_photo_for_scene(
        self,
        scene: dict[str, Any],
    ) -> Path | None:
        """Produces a 4K UHD upscaled historical photograph for Ken Burns camera moves."""
        scene_id = scene.get("scene_id", 1)
        target_4k = IMAGES_4K_DIR / f"scene_{scene_id}_archival_4k.jpg"

        if target_4k.is_file() and not self.force:
            logger.info(
                f"4K Archival photo for Scene {scene_id} already exists: {target_4k.name}"
            )
            return target_4k

        # Locate base archival photo or create high-resolution source
        src_candidates = [
            self.broll_dir / f"scene_{scene_id}.jpg",
            self.broll_dir / f"scene_{scene_id}.png",
            self.broll_dir / f"cena_{scene_id}.jpg",
            DATA_DIR / "final" / f"scene_{scene_id}.jpg",
        ]
        base_src = next((p for p in src_candidates if p.is_file()), None)

        if not base_src:
            # Create a rich procedural historical plate as base
            base_src = self.broll_dir / f"scene_{scene_id}.jpg"
            try:
                from src.render_pilot_video import create_procedural_broll_image

                create_procedural_broll_image(
                    base_src,
                    scene_id=scene_id,
                    scene_title=scene.get(
                        "timestamp_marker", f"Historical Scene {scene_id}"
                    ),
                    scene_info=scene,
                )
            except Exception:  # noqa: BLE001
                import cv2
                import numpy as np

                dummy = np.full(
                    (self.target_height, self.target_width, 3), 30, dtype=np.uint8
                )
                cv2.putText(
                    dummy,
                    f"ARCHIVAL PLATE {scene_id}",
                    (100, 200),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    2.0,
                    (200, 200, 200),
                    3,
                )
                cv2.imwrite(str(base_src), dummy)

        try:
            from src.factory.seedvr_upscaler import SeedVR25Upscaler

            upscaler = SeedVR25Upscaler(output_dir=IMAGES_4K_DIR)
            res = upscaler.upscale_image(
                input_image_path=base_src,
                output_image_path=target_4k,
                target_width=(3840 if self.profile == "master" else self.target_width),
                target_height=(
                    2160 if self.profile == "master" else self.target_height
                ),
                dry_run=self.dry_run,
                denoise=True,
                grain_strength=0.10,
            )

            if res.success and target_4k.is_file():
                logger.info(
                    f"Generated 4K archival photo for Scene {scene_id}: {target_4k.name}"
                )
                return target_4k
        except Exception as exc:  # noqa: BLE001
            logger.error(
                f"Failed to upscale archival photo for Scene {scene_id}: {exc}"
            )

        return None

    def generate_tactical_overlay_stamp_for_scene(
        self,
        scene: dict[str, Any],
    ) -> Path | None:
        """Pre-renders PNG transparent tactical graphic overlay for a scene."""
        scene_id = scene.get("scene_id", 1)
        recipe = scene.get("overlay_recipe")
        if not recipe:
            return None

        out_png = self.output_dir / f"overlay_scene_{scene_id}.png"
        temp_out = OUTPUT_DIR / f"temp_overlay_{scene_id}.png"

        if out_png.is_file() and not self.force:
            return out_png

        try:
            from src.video.tactical_graphics import (
                LowerThirdData,
                TacticalGraphicsEngine,
            )

            tg = TacticalGraphicsEngine(
                default_width=self.target_width, default_height=self.target_height
            )
            template = recipe.get("template", "tactical_hud")
            stamp_text = recipe.get("stamp_text", "TOP SECRET // DECLASSIFIED")

            if template == "declassified_dossier":
                tg.create_declassified_stamp_overlay(
                    output_png_path=out_png,
                    stamp_text=stamp_text,
                    sub_text=scene.get(
                        "timestamp_marker", "ARCHIVE ORDER NO. 49-B // EYES ONLY"
                    ),
                )
            elif template == "lower_third":
                ltd = recipe.get("lower_third_data", {})
                data = LowerThirdData(
                    title=ltd.get("title", f"SCENE {scene_id}"),
                    subtitle=ltd.get("subtitle", "HISTORICAL LOG"),
                    coordinates=ltd.get("coordinates", "55°45'06\"N 37°37'04\"E"),
                    date_timestamp=ltd.get("date_timestamp", "26 SEP 1983"),
                    classification=stamp_text,
                )
                tg.create_cinematic_lower_third(output_png_path=out_png, data=data)
            else:
                tg.create_tactical_hud_overlay(
                    output_png_path=out_png,
                    coordinates=recipe.get("coordinates", "54°54'57\"N 37°24'42\"E"),
                    target_name=scene.get(
                        "timestamp_marker", f"TARGET SCENE {scene_id}"
                    ),
                    warning_status=stamp_text,
                )

            if out_png.is_file():
                # Also keep temp_overlay in data/output/ for direct renderer compatibility
                shutil.copy2(out_png, temp_out)
                logger.info(
                    f"Generated tactical overlay PNG for Scene {scene_id}: {out_png.name}"
                )
                return out_png
        except Exception as exc:  # noqa: BLE001
            logger.error(
                f"Failed to generate tactical overlay for Scene {scene_id}: {exc}"
            )

        return None

    @staticmethod
    def _append_render_job(jobs: list[RenderJobSpec], spec: _JobSpec) -> None:
        jobs.append(
            make_render_job(
                job_id=f"scene{spec.s_id}:{spec.engine}",
                engine=spec.engine,
                scene_id=spec.s_id,
                duration_sec=spec.duration,
                fps=spec.fps,
                width=spec.width,
                height=spec.height,
            )
        )

    def _add_job_unless_cached(
        self, jobs: list[RenderJobSpec], target: Path, spec: _JobSpec
    ) -> int:
        """Appends the job unless its artifact is already cached.

        Returns 1 when the job was skipped as cached, 0 when it was planned.
        """
        if self.force or self.dry_run or not target.is_file():
            self._append_render_job(jobs, spec)
            return 0
        return 1

    @staticmethod
    def _hyperframes_template(style: str) -> str:
        if style == "DECLASSIFIED_DOSSIER":
            return "declassified_dossier"
        if "blueprint" in style.lower():
            return "blueprint_notebook"
        return "anatomy_mechanical"

    def _plan_primary_jobs(
        self, s_id: int, style: str, dur: float, jobs: list[RenderJobSpec]
    ) -> tuple[bool, int]:
        """Plans the style-dispatched job; returns (creates_broll_mp4, skipped_delta)."""
        if style == "TACTICAL_MAP_MOTION":
            target = MAPS_DIR / f"tactical_map_scene_{s_id}.mp4"
            delta = self._add_job_unless_cached(
                jobs,
                target,
                _JobSpec(
                    "tactical_map",
                    s_id,
                    min(dur, 8.0),
                    self.map_fps,
                    self.target_width,
                    self.target_height,
                ),
            )
            return True, delta
        if (
            style in ("ANATOMY_ISOMETRIC", "DECLASSIFIED_DOSSIER")
            or "blueprint" in style.lower()
        ):
            template = self._hyperframes_template(style)
            clip_out = self.output_dir / f"hyperframes_scene_{s_id}_{template}.mp4"
            delta = self._add_job_unless_cached(
                jobs,
                clip_out,
                _JobSpec(
                    "hyperframes",
                    s_id,
                    min(dur, 8.0),
                    self.motion_fps,
                    self.target_width,
                    self.target_height,
                ),
            )
            return True, delta
        if style == "ARCHIVAL_KEN_BURNS" or "archival" in style.lower():
            target_4k = IMAGES_4K_DIR / f"scene_{s_id}_archival_4k.jpg"
            upscale_w, upscale_h = (
                (3840, 2160)
                if self.profile == "master"
                else (self.target_width, self.target_height)
            )
            delta = self._add_job_unless_cached(
                jobs,
                target_4k,
                _JobSpec("seedvr_4k_still", s_id, 1.0, 1, upscale_w, upscale_h),
            )
            return False, delta
        return False, 0

    def _plan_overlay_job(
        self, s: dict[str, Any], s_id: int, jobs: list[RenderJobSpec]
    ) -> int:
        if not s.get("overlay_recipe"):
            return 0
        target = self.output_dir / f"overlay_scene_{s_id}.png"
        return self._add_job_unless_cached(
            jobs,
            target,
            _JobSpec(
                "tactical_overlay", s_id, 1.0, 1, self.target_width, self.target_height
            ),
        )

    def _plan_cinetic_job(
        self, s_id: int, dur: float, creates_broll_mp4: bool, jobs: list[RenderJobSpec]
    ) -> int:
        if not self.enable_cinetic:
            return 0
        target_broll = self.broll_dir / f"scene_{s_id}.mp4"
        will_render = (
            self.force
            or self.dry_run
            or (not target_broll.is_file() and not creates_broll_mp4)
        )
        if will_render:
            self._append_render_job(
                jobs,
                _JobSpec(
                    "netflix_investigative",
                    s_id,
                    dur,
                    self.motion_fps,
                    self.target_width,
                    self.target_height,
                ),
            )
            return 0
        return 1

    def _plan_argon_job(self, s_id: int, dur: float, jobs: list[RenderJobSpec]) -> int:
        if not self.enable_argon:
            return 0
        target = self.output_dir / f"argon_scene_{s_id}.mp4"
        return self._add_job_unless_cached(
            jobs,
            target,
            _JobSpec(
                "argon_documentary",
                s_id,
                dur,
                self.motion_fps,
                self.target_width,
                self.target_height,
            ),
        )

    def build_render_plan(
        self, scenes: list[dict[str, Any]]
    ) -> tuple[list[RenderJobSpec], int]:
        """Plano pré-loop espelhando o dispatch de ``process_all_scenes``.

        Retorna ``(jobs, skipped_cached)``: jobs já em cache (pulados em runtime)
        não entram no plano nem na estimativa. Como o dispatch copia o clipe da
        engine de estilo para ``broll/scene_<id>.mp4`` antes do bloco Cinetic,
        esse arquivo é tratado como virtualmente existente — sem isso a
        estimativa contaria trabalho que o runtime nem executa.
        """
        jobs: list[RenderJobSpec] = []
        skipped = 0

        for s in scenes:
            s_id = int(s.get("scene_id", 0))
            style = s.get("visual_style_type", "HERO_AI_DUAL_SHOT")
            dur = float(s.get("estimated_duration_sec", 6.0))
            creates_broll_mp4, delta = self._plan_primary_jobs(s_id, style, dur, jobs)
            skipped += delta
            skipped += self._plan_overlay_job(s, s_id, jobs)
            skipped += self._plan_cinetic_job(s_id, dur, creates_broll_mp4, jobs)
            skipped += self._plan_argon_job(s_id, dur, jobs)

        return jobs, skipped

    @staticmethod
    def _job_for(
        jobs_by_scene: dict[int, dict[str, RenderJobSpec]], scene_id: Any, engine: str
    ) -> RenderJobSpec | None:
        return jobs_by_scene.get(int(scene_id), {}).get(engine)

    @staticmethod
    def _frame_callback(
        tracker: RenderProgressTracker | None, job: RenderJobSpec | None
    ) -> FrameProgressCallback | None:
        if tracker is not None and job is not None:
            return tracker.frame_callback(job.job_id)
        return None

    @staticmethod
    def _start_job(
        tracker: RenderProgressTracker | None, job: RenderJobSpec | None
    ) -> None:
        if tracker is not None and job is not None:
            tracker.start_job(job.job_id)

    @staticmethod
    def _complete_job(
        tracker: RenderProgressTracker | None,
        job: RenderJobSpec | None,
        ok: bool,
        error: str = "",
    ) -> None:
        if tracker is None or job is None:
            return
        if ok:
            tracker.complete_job(job.job_id)
        else:
            tracker.fail_job(job.job_id, error=error or "render retornou sem arquivo")

    def _copy_to_broll(self, source: Path, target: Path) -> None:
        if not target.exists() or self.force:
            shutil.copy2(source, target)

    def _setup_render_tracking(
        self, scenes: list[dict[str, Any]], results: dict[str, Any]
    ) -> tuple[RenderProgressTracker | None, dict[int, dict[str, RenderJobSpec]]]:
        # Estimativa pré-render + barra honesta (IMP-0021): plano antes do loop,
        # jobs em cache fora da conta, ETA recalibrado pelo tempo real.
        planned_jobs, skipped_cached = self.build_render_plan(scenes)
        history = RenderTimingHistory(self.output_dir / "render_timing_history.json")
        estimate = estimate_render(
            planned_jobs, history=history, skipped_cached_jobs=skipped_cached
        )
        results["render_jobs_planned"] = len(planned_jobs)
        results["render_skipped_cached"] = skipped_cached
        results["render_estimate_expected_sec"] = round(estimate.expected_sec, 2)
        results["render_estimate_low_sec"] = round(estimate.low_sec, 2)
        results["render_estimate_high_sec"] = round(estimate.high_sec, 2)
        results["render_calibrated"] = estimate.calibrated

        tracker: RenderProgressTracker | None = None
        jobs_by_scene: dict[int, dict[str, RenderJobSpec]] = {}
        if self.enable_render_progress:
            logger.info("\n%s", format_estimate(estimate))
            tracker = RenderProgressTracker(
                planned_jobs,
                estimate=estimate,
                history=history,
                snapshot_path=self.output_dir / "render_progress.json",
                record_history=not self.dry_run,
            )
            for planned in planned_jobs:
                jobs_by_scene.setdefault(planned.scene_id, {})[planned.engine] = planned
            tracker.emit(force=True)
        return tracker, jobs_by_scene

    @staticmethod
    def _count_dry_run_primary(style: str, results: dict[str, Any]) -> None:
        if style == "TACTICAL_MAP_MOTION":
            results["maps_rendered"] += 1
        elif (
            style in ("ANATOMY_ISOMETRIC", "DECLASSIFIED_DOSSIER")
            or "blueprint" in style.lower()
        ):
            results["hyperframes_rendered"] += 1
        elif style == "ARCHIVAL_KEN_BURNS" or "archival" in style.lower():
            results["photos_4k_upscaled"] += 1

    def _simulate_dry_run_scene(self, ctx: _SceneWorkContext) -> None:
        logger.info(
            f"[DRY-RUN] Simulating motion assets for Scene {ctx.s_id} ({ctx.style})"
        )
        self._count_dry_run_primary(ctx.style, ctx.results)
        if ctx.s.get("overlay_recipe"):
            ctx.results["overlays_rendered"] += 1
        if self.enable_cinetic:
            ctx.results["cinetic_rendered"] += 1
        if self.enable_argon:
            ctx.results["argon_rendered"] += 1
        if ctx.tracker is not None:
            for planned in ctx.jobs_by_scene.get(int(ctx.s_id), {}).values():
                ctx.tracker.start_job(planned.job_id)
                ctx.tracker.complete_job(planned.job_id, elapsed_sec=0.0)

    def _render_map_asset(self, ctx: _SceneWorkContext) -> None:
        map_job = self._job_for(ctx.jobs_by_scene, ctx.s_id, "tactical_map")
        self._start_job(ctx.tracker, map_job)
        map_path = self.generate_tactical_map_for_scene(
            ctx.s,
            duration_sec=min(ctx.dur, 8.0),
            on_frame=self._frame_callback(ctx.tracker, map_job),
        )
        self._complete_job(ctx.tracker, map_job, bool(map_path and map_path.is_file()))
        if map_path and map_path.is_file():
            ctx.results["maps_rendered"] += 1
            # Ensure renderer finds it in broll
            self._copy_to_broll(map_path, self.broll_dir / f"scene_{ctx.s_id}.mp4")

    def _render_hyperframes_asset(self, ctx: _SceneWorkContext) -> None:
        hf_job = self._job_for(ctx.jobs_by_scene, ctx.s_id, "hyperframes")
        self._start_job(ctx.tracker, hf_job)
        hf_path = self.generate_hyperframes_clip_for_scene(
            ctx.s,
            duration_sec=min(ctx.dur, 8.0),
            on_frame=self._frame_callback(ctx.tracker, hf_job),
        )
        self._complete_job(ctx.tracker, hf_job, bool(hf_path and hf_path.is_file()))
        if hf_path and hf_path.is_file():
            ctx.results["hyperframes_rendered"] += 1
            self._copy_to_broll(hf_path, self.broll_dir / f"scene_{ctx.s_id}.mp4")

    def _render_archival_asset(self, ctx: _SceneWorkContext) -> None:
        seedvr_job = self._job_for(ctx.jobs_by_scene, ctx.s_id, "seedvr_4k_still")
        self._start_job(ctx.tracker, seedvr_job)
        img_path = self.generate_4k_archival_photo_for_scene(ctx.s)
        self._complete_job(
            ctx.tracker, seedvr_job, bool(img_path and img_path.is_file())
        )
        if img_path and img_path.is_file():
            ctx.results["photos_4k_upscaled"] += 1
            self._copy_to_broll(img_path, self.broll_dir / f"scene_{ctx.s_id}.jpg")

    def _process_primary_asset(self, ctx: _SceneWorkContext) -> None:
        # 1. Maps
        if ctx.style == "TACTICAL_MAP_MOTION":
            self._render_map_asset(ctx)
        # 2. Isometric blueprints & declassified dossiers
        elif (
            ctx.style in ("ANATOMY_ISOMETRIC", "DECLASSIFIED_DOSSIER")
            or "blueprint" in ctx.style.lower()
        ):
            self._render_hyperframes_asset(ctx)
        # 3. Archival Stills 4K Upscale
        elif ctx.style == "ARCHIVAL_KEN_BURNS" or "archival" in ctx.style.lower():
            self._render_archival_asset(ctx)

    def _process_overlay(self, ctx: _SceneWorkContext) -> None:
        # 4. Overlays (stamps, HUDs, lower-thirds)
        if not ctx.s.get("overlay_recipe"):
            return
        overlay_job = self._job_for(ctx.jobs_by_scene, ctx.s_id, "tactical_overlay")
        self._start_job(ctx.tracker, overlay_job)
        ol_path = self.generate_tactical_overlay_stamp_for_scene(ctx.s)
        self._complete_job(
            ctx.tracker, overlay_job, bool(ol_path and ol_path.is_file())
        )
        if ol_path and ol_path.is_file():
            ctx.results["overlays_rendered"] += 1

    @staticmethod
    def _netflix_archetype(scene_id: Any) -> Any:
        from src.video.netflix_investigative_motion import MotionArchetype

        arch_idx = scene_id % 3
        if arch_idx == 1:
            return MotionArchetype.TACTILE_CLASSIFIED_DOSSIER
        if arch_idx == 2:
            return MotionArchetype.CORKBOARD_CONSPIRACY
        return MotionArchetype.NETFLIX_OSINT_DESKTOP

    def _build_netflix_scene_dto(self, s: dict[str, Any], s_id: Any, dur: float) -> Any:
        brief = self._briefs_by_scene.get(int(s_id))
        if brief is not None:
            from src.video.motion_adapters import brief_to_netflix_dto

            return brief_to_netflix_dto(
                brief,
                broll_dir=self.broll_dir,
                duration_sec=dur,
                fps=self.motion_fps,
                width=self.target_width,
                height=self.target_height,
            )

        from src.video.netflix_investigative_motion import (
            DossierConfig,
            NetflixInvestigativeSceneDTO,
            PinnedEvidenceItem,
            RedStringConnection,
        )

        return NetflixInvestigativeSceneDTO(
            scene_id=s_id,
            archetype=self._netflix_archetype(s_id),
            duration_sec=dur,
            dossier_config=DossierConfig(
                case_number=f"CASE FILE NO. 1983-SOVIET // SCENE {s_id}",
                subject_title=s.get("timestamp_marker", "SERPUKHOV-15 COMMAND"),
                stamp_headline="INCIDENTE 1983-B",
                stamp_subtitle="ARQUIVO DESCLASSIFICADO // CONFIDENCIAL",
                pinned_photo_path=str(self.broll_dir / f"scene_{s_id}.jpg"),
            ),
            corkboard_items=[
                PinnedEvidenceItem(
                    item_id=f"photo_{s_id}",
                    title=s.get("timestamp_marker", f"SCENE {s_id}"),
                    item_type="photo",
                    image_path=str(self.broll_dir / f"scene_{s_id}.jpg"),
                    position_xy=(550, 480),
                ),
                PinnedEvidenceItem(
                    item_id=f"map_{s_id}",
                    title="TACTICAL RADAR",
                    item_type="map",
                    position_xy=(1050, 420),
                ),
                PinnedEvidenceItem(
                    item_id=f"note_{s_id}",
                    title="EVIDENCE NOTE",
                    item_type="note",
                    note_text="5 MISSILES IN FLIGHT // RETALIATION DELAY",
                    position_xy=(1450, 520),
                ),
            ],
            red_strings=[
                RedStringConnection(
                    from_item_id=f"photo_{s_id}", to_item_id=f"map_{s_id}"
                ),
                RedStringConnection(
                    from_item_id=f"map_{s_id}", to_item_id=f"note_{s_id}"
                ),
            ],
            mirror_to_broll=True,
        )

    def _process_netflix_scene(self, ctx: _SceneWorkContext) -> None:
        # 5. Netflix Investigative Documentary Motion Engine (3 Canonic Archetypes) - ALWAYS ON
        if not self.enable_cinetic:
            return
        target_broll = self.broll_dir / f"scene_{ctx.s_id}.mp4"
        if target_broll.exists() and not self.force:
            return
        netflix_job = self._job_for(
            ctx.jobs_by_scene, ctx.s_id, "netflix_investigative"
        )
        self._start_job(ctx.tracker, netflix_job)
        try:
            from src.video.netflix_investigative_motion import (
                NetflixInvestigativeMotionEngine,
            )

            inv_engine = NetflixInvestigativeMotionEngine(
                broll_dir=self.broll_dir,
                output_dir=self.output_dir,
                sfx_dir=DATA_DIR / "sfx",
            )
            dto = self._build_netflix_scene_dto(ctx.s, ctx.s_id, ctx.dur)
            c_path = inv_engine.render_scene_clip(
                dto,
                on_frame=self._frame_callback(ctx.tracker, netflix_job),
            )
            self._complete_job(
                ctx.tracker, netflix_job, bool(c_path and c_path.is_file())
            )
            if c_path and c_path.is_file():
                ctx.results["cinetic_rendered"] += 1
        except Exception as exc:  # noqa: BLE001
            self._complete_job(ctx.tracker, netflix_job, False, str(exc))
            logger.warning(
                f"Netflix investigative motion skipped for scene {ctx.s_id}: {exc}"
            )

    def _build_argon_config(self, s: dict[str, Any], s_id: Any, dur: float) -> Any:
        brief = self._briefs_by_scene.get(int(s_id))
        if brief is not None:
            from src.video.motion_adapters import brief_to_argon_config

            return brief_to_argon_config(
                brief,
                broll_dir=self.broll_dir,
                duration_sec=dur,
                fps=self.motion_fps,
                width=self.target_width,
                height=self.target_height,
            )

        from src.video.argon_documentary_motion import (
            ArgonDocumentaryConfig,
            ArgonMotionArchetype,
        )

        arch_map = [
            ArgonMotionArchetype.RADAR_TELEMETRY,
            ArgonMotionArchetype.ZSPACE_BUNKER_PARALLAX,
            ArgonMotionArchetype.CLASSIFIED_DOSSIER_INVERSION,
            ArgonMotionArchetype.NETFLIX_OSINT_STAGE,
        ]
        return ArgonDocumentaryConfig(
            scene_id=s_id,
            archetype=arch_map[s_id % 4],
            title=s.get("title") or s.get("timestamp_marker") or f"SCENE {s_id}",
            subtitle=s.get("subtitle") or "SERPUKHOV-15 INCIDENT 1983",
            narrative_thesis=s.get("narration_pt", "")[:120]
            if s.get("narration_pt")
            else "Cold War Early Warning Incident.",
            telemetry_code=f"SERPUKHOV-15 // ACT {((s_id - 1) // 8) + 1}",
            metrics={"DEFCON": "1", "CONFIDENCE": "99.8%", "RADAR": "+4.82σ"},
            archival_image_path=str(self.broll_dir / f"scene_{s_id}.jpg"),
            duration_sec=dur,
            fps=self.motion_fps,
        )

    def _process_argon_scene(self, ctx: _SceneWorkContext) -> None:
        # 6. Gemini 4 Argon Swiss-Telemetry Motion Engine - ALWAYS ON
        if not self.enable_argon:
            return
        target_argon = self.output_dir / f"argon_scene_{ctx.s_id}.mp4"
        if target_argon.exists() and not self.force:
            return
        argon_job = self._job_for(ctx.jobs_by_scene, ctx.s_id, "argon_documentary")
        self._start_job(ctx.tracker, argon_job)
        try:
            from src.video.argon_documentary_motion import ArgonMotionEngine

            argon_engine = ArgonMotionEngine(
                output_dir=self.output_dir,
                broll_dir=self.broll_dir,
            )
            argon_cfg = self._build_argon_config(ctx.s, ctx.s_id, ctx.dur)
            a_res = argon_engine.render_scene_video(
                argon_cfg,
                output_path=target_argon,
                preview_only=self.dry_run,
                on_frame=self._frame_callback(ctx.tracker, argon_job),
            )
            self._complete_job(ctx.tracker, argon_job, bool(a_res.video_path.is_file()))
            if a_res.video_path.is_file():
                ctx.results["argon_rendered"] += 1
                # Mirror to broll for video assembler
                self._copy_to_broll(
                    a_res.video_path, self.broll_dir / f"scene_{ctx.s_id}.mp4"
                )
        except Exception as exc:  # noqa: BLE001
            self._complete_job(ctx.tracker, argon_job, False, str(exc))
            logger.warning(f"Argon motion skipped for scene {ctx.s_id}: {exc}")

    @staticmethod
    def _normalize_scene_fields(
        s: dict[str, Any], index: int
    ) -> tuple[int, float, str]:
        raw_id = s.get("scene_id", s.get("scene", index))
        try:
            s_id = int(raw_id)
        except Exception:
            digits = "".join(ch for ch in str(raw_id) if ch.isdigit())
            s_id = int(digits) if digits else index
        if s_id <= 0:
            s_id = index
        dur_raw = s.get("estimated_duration_sec", s.get("duracao_sec", 6.0))
        try:
            dur = float(dur_raw)
        except Exception:
            dur = 6.0
        style = s.get("visual_style_type", "HERO_AI_DUAL_SHOT")
        return s_id, dur, style

    def _process_scene(
        self,
        s: dict[str, Any],
        results: dict[str, Any],
        tracker: RenderProgressTracker | None,
        jobs_by_scene: dict[int, dict[str, RenderJobSpec]],
    ) -> None:
        s_id, dur, style = self._normalize_scene_fields(
            s, int(results.get("scenes_processed", 0)) + 1
        )
        ctx = _SceneWorkContext(
            s=s,
            s_id=s_id,
            style=style,
            dur=dur,
            results=results,
            tracker=tracker,
            jobs_by_scene=jobs_by_scene,
        )

        if self.dry_run:
            self._simulate_dry_run_scene(ctx)
            return

        self._process_primary_asset(ctx)
        self._process_overlay(ctx)
        self._process_netflix_scene(ctx)
        self._process_argon_scene(ctx)

    def process_all_scenes(self, script_path: Path, limit: int = 0) -> dict[str, Any]:
        """Iterates through all scenes in screenplay manifest and synthesizes required assets."""
        with open(script_path, "r", encoding="utf-8") as f:
            script_data = json.load(f)

        raw_scenes: list[dict[str, Any]] = script_data.get("scenes", [])
        if limit > 0:
            raw_scenes = raw_scenes[:limit]

        if self.use_motion_brief:
            # Compila o plano a partir do mesmo recorte de cenas que será processado.
            brief_source = dict(script_data)
            brief_source["scenes"] = raw_scenes
            plan = compile_episode(
                brief_source,
                profile=self.brief_profile,
                source_name=script_path.name,
            )
            try:
                from src.video.motion_headline_enrichment import (
                    enrich_plan_with_opencode,
                )

                enriched = enrich_plan_with_opencode(plan)
                if enriched:
                    logger.info(
                        "Headlines fracas enriquecidas via OpenCode LLM: %s", enriched
                    )
            except Exception as exc:  # noqa: BLE001 - enrichment is optional best-effort
                logger.debug("Enriquecimento LLM de headlines ignorado: %s", exc)
            stem = episode_file_stem(script_path, plan)
            plan_json, plan_md = write_plan_outputs(
                plan, self.motion_plan_dir, stem=stem
            )
            self._briefs_by_scene = {brief.scene_id: brief for brief in plan.briefs}
            logger.info(
                "Motion Brief compilado: %s (%d cenas) + %s",
                plan_json.name,
                plan.scene_count,
                plan_md.name,
            )
        else:
            self._briefs_by_scene = {}

        scenes = []
        for idx, s in enumerate(raw_scenes, start=1):
            if not isinstance(s, dict):
                continue
            s_id, dur, style = self._normalize_scene_fields(s, idx)
            normalized = dict(s)
            normalized["scene_id"] = s_id
            normalized["estimated_duration_sec"] = dur
            normalized.setdefault("visual_style_type", style)
            scenes.append(normalized)

        logger.info(
            f"🎬 Motion Asset Synthesis initiated for {len(scenes)} scenes "
            f"(script='{script_path.name}', dry_run={self.dry_run})"
        )

        results: dict[str, Any] = {
            "maps_rendered": 0,
            "hyperframes_rendered": 0,
            "photos_4k_upscaled": 0,
            "overlays_rendered": 0,
            "cinetic_rendered": 0,
            "argon_rendered": 0,
            "scenes_processed": len(scenes),
        }

        tracker, jobs_by_scene = self._setup_render_tracking(scenes, results)

        for s in scenes:
            self._process_scene(s, results, tracker, jobs_by_scene)

        if tracker is not None:
            tracker.finish()

        logger.info(
            f"✅ Motion Asset Synthesis complete: "
            f"{results['maps_rendered']} maps, "
            f"{results['hyperframes_rendered']} blueprints, "
            f"{results['photos_4k_upscaled']} 4K stills, "
            f"{results['overlays_rendered']} overlays, "
            f"{results['cinetic_rendered']} cinetic motion clips, "
            f"{results['argon_rendered']} argon Swiss-telemetry clips."
        )
        return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DarkFactory Motion Asset Generator (Step 6.5)"
    )
    parser.add_argument(
        "--script", type=str, default="", help="Path to screenplay JSON manifest"
    )
    parser.add_argument(
        "--output-dir", type=str, default="", help="Directory for motion overlays"
    )
    parser.add_argument(
        "--broll-dir", type=str, default="", help="Directory for B-roll clips"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Simulate fast generation for testing"
    )
    parser.add_argument(
        "--force", action="store_true", help="Overwrite existing pre-rendered assets"
    )
    parser.add_argument(
        "--teaser", action="store_true", help="Only process the 3-scene teaser"
    )
    parser.add_argument(
        "--limit-scenes", type=int, default=0, help="Limit number of scenes (0 for all)"
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable render estimate, progress bar and snapshot JSON",
    )
    parser.add_argument(
        "--profile",
        choices=sorted(_RENDER_PROFILE_ALIASES.keys()),
        default="master",
        help=(
            "Render profile: draft/720p=1280x720@24fps (fast iteration), "
            "master/1920x1080@30fps=1920x1080@30fps (final). Default: master."
        ),
    )
    parser.add_argument(
        "--use-motion-brief",
        dest="use_motion_brief",
        action="store_true",
        default=True,
        help=(
            "Compila o shotlist com o Motion Brief Compiler (ADR-027) e alimenta "
            "Netflix/Argon a partir do plano derivado da narracao (default: ligado)."
        ),
    )
    parser.add_argument(
        "--no-motion-brief",
        dest="use_motion_brief",
        action="store_false",
        help="Desativa o Motion Brief Compiler e usa os builders legados.",
    )
    parser.add_argument(
        "--brief-profile",
        default="zero_quota",
        choices=["zero_quota", "hybrid_premium"],
        help="Perfil de producao usado pelo compiler (default: zero_quota).",
    )
    parser.add_argument(
        "--motion-plan-dir",
        type=str,
        default="",
        help="Diretorio do plano JSON + prompt sheet (default: data/processed/motion).",
    )
    args = parser.parse_args()

    script_path = resolve_script_path(args.script)
    limit = 3 if args.teaser else args.limit_scenes

    pipeline = MotionAssetPipeline(
        output_dir=args.output_dir or MOTION_DIR,
        broll_dir=args.broll_dir or BROLL_DIR,
        dry_run=args.dry_run,
        force=args.force,
        enable_render_progress=not args.no_progress,
        profile=args.profile,
        use_motion_brief=args.use_motion_brief,
        brief_profile=args.brief_profile,
        motion_plan_dir=args.motion_plan_dir or None,
    )

    t0 = time.time()
    results = pipeline.process_all_scenes(script_path=script_path, limit=limit)
    elapsed = time.time() - t0

    print("\n" + "=" * 60)
    print("🎬 DARKFACTORY STEP 3.5: MOTION ASSETS & KINETIC VISUALS READY")
    print(f"   Screenplay: {script_path.name}")
    print(f"   Scenes Processed: {results['scenes_processed']}")
    print(f"   Tactical Maps: {results['maps_rendered']}")
    print(f"   HyperFrames Blueprints: {results['hyperframes_rendered']}")
    print(f"   4K Archival Photos: {results['photos_4k_upscaled']}")
    print(f"   Tactical Overlays: {results['overlays_rendered']}")
    print(
        f"   Render Estimate: {results.get('render_jobs_planned', 0)} jobs, "
        f"{results.get('render_estimate_expected_sec', 0.0):.1f}s expected "
        f"({results.get('render_estimate_low_sec', 0.0):.1f}s-{results.get('render_estimate_high_sec', 0.0):.1f}s) "
        f"[{results.get('render_skipped_cached', 0)} cached skipped]"
    )
    print(f"   Elapsed Time: {elapsed:.2f}s")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
