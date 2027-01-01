"""DarkFactory — Motion Prompt Views (ADR-027, split IMP-0025).

Vistas de saída do plano de motion: prompt sheet humano em Markdown e
variante T2V em 5 camadas por cena. Extraído verbatim de
``motion_brief_compiler.py``; o compiler permanece como fachada pública.
"""

from __future__ import annotations

from src.video.motion_contracts import (
    BriefArchetype,
    EpisodeMotionPlan,
    SceneMotionBrief,
)
from src.video.motion_extraction import _clip

_ARCHETYPE_DIRECTION_EN: dict[BriefArchetype, str] = {
    BriefArchetype.EVIDENCE_BOARD: (
        "continuous 3D cork evidence board with pinned photographs, note cards, "
        "teletype documents, red yarn connections and a slow cinematic camera"
    ),
    BriefArchetype.CLASSIFIED_DOSSIER: (
        "tactile classified manila dossier with stamped headline, brass paperclip, "
        "archival photo and typewritten document lines"
    ),
    BriefArchetype.OSINT_DESKTOP: (
        "multi-window OSINT investigation desktop with vector map route, radar "
        "panel, telemetry readouts and CRT scanlines"
    ),
    BriefArchetype.RADAR_TELEMETRY: (
        "radar telemetry stage with sweeping scope, tabular KPI readouts, "
        "monospace timecode and anomaly lock markers"
    ),
    BriefArchetype.ZSPACE_PARALLAX: (
        "2.5D z-space parallax stage with layered archival planes, perspective "
        "camera rig and depth-of-field separation"
    ),
    BriefArchetype.TACTICAL_MAP: (
        "animated tactical vector map with geographically placed pins and a "
        "route that draws on continuously"
    ),
    BriefArchetype.ISOMETRIC_BLUEPRINT: (
        "isometric CAD blueprint / mechanical diagram with precise line-work "
        "draw-on, callout labels and grid background"
    ),
    BriefArchetype.KEN_BURNS_ARCHIVE: (
        "Ken Burns move across a grain-preserved archival photograph with a "
        "restrained lower-third and film grain"
    ),
    BriefArchetype.KINETIC_TYPE: (
        "kinetic typography sequence with one operative word highlighted in "
        "signal red and staggered word reveals"
    ),
}


# ---------------------------------------------------------------------------
# Vistas de prompt (humano / T2V)
# ---------------------------------------------------------------------------


def _evidence_lines(brief: SceneMotionBrief) -> list[str]:
    lines: list[str] = []
    for item in brief.evidence:
        detail = item.note_text or item.title
        lines.append(f"  - [{item.item_type}] {item.title}: {_clip(detail, 120)}")
    for metric in brief.metrics:
        lines.append(
            f"  - [metric] {metric.label}: {metric.value} {metric.unit} "
            f"(source: {metric.source_span})"
        )
    return lines or ["  - (nenhum item extraído)"]


def render_motion_prompt(
    brief: SceneMotionBrief,
    *,
    target: str = "motion_direction",
) -> str:
    """Renderiza o prompt textual de um brief para um target específico."""
    target_key = (target or "motion_direction").strip().lower()
    allowed = {"motion_direction", "code", "cinetic", "netflix", "argon", "t2v"}
    if target_key not in allowed:
        raise ValueError(
            f"target de prompt desconhecido: {target!r}. Use {sorted(allowed)}."
        )

    if target_key == "t2v":
        return _render_t2v_prompt(brief)

    concept = _ARCHETYPE_DIRECTION_EN[brief.archetype]
    lines = [
        f"MOTION DIRECTION — Scene {brief.scene_id} [{brief.archetype.value}]",
        f"VISUAL CONCEPT: {concept}.",
        "ON-SCREEN TEXT (pt-BR — render verbatim, nao traduzir):",
        f"  Kicker: {brief.on_screen.kicker}",
        f"  Headline: {brief.on_screen.headline}",
        f"  Accent word: {brief.on_screen.accent}",
        f"  Telemetry: {brief.on_screen.telemetry_code}",
        f"  Stamp: {brief.on_screen.stamp}",
        f"  Source: {brief.on_screen.source_line or '(ver fonte do episodio)'}",
        (
            f"CAMERA: {brief.camera.rig.value} — {brief.camera.movement} "
            f"| easing {brief.camera.easing} | intensity {brief.camera.intensity:.2f}"
        ),
        "EVIDENCE & PROPS:",
        *_evidence_lines(brief),
        (
            "PALETTE: inkStage #0D0B0A / signal red #DC2626 / archival paper #F2EFEF "
            "(ADR-027 investigativo)."
        ),
        (
            f"TIMING: {brief.duration_sec:.1f}s — uma unica ideia visual, reveals "
            "sincronizados a narracao, timeline deterministica."
        ),
        f"ENGINE TARGET: {target_key}",
    ]
    if brief.warnings:
        lines.append(f"WARNINGS: {'; '.join(brief.warnings)}")
    return "\n".join(lines)


def _render_t2v_prompt(brief: SceneMotionBrief) -> str:
    concept = _ARCHETYPE_DIRECTION_EN[brief.archetype]
    return "\n".join(
        [
            f"T2V MOTION-GRAPHICS PROMPT — Scene {brief.scene_id}",
            (
                f"[Subject + single action] {brief.on_screen.headline}. "
                f"One clear graphic action: {concept}."
            ),
            (
                "[Physics & Secondary Motion] subtle secondary motion only: paper "
                "and card settle, dust motes drift in volumetric light, red string "
                "sags with gravity, gentle camera inertia; no floating objects."
            ),
            (
                f"[Camera Movement] {brief.camera.movement}; smooth continuous "
                "motion, natural motion blur, no chaotic multi-action."
            ),
            (
                "[Lens & Optics] clean 35mm-equivalent graphic framing, deep "
                "focus for readable typography, mild perspective (1250px stage "
                "equivalent); avoid shallow bokeh over on-screen text."
            ),
            (
                "[Lighting & Atmosphere] investigative inkStage palette: deep "
                "obsidian #0D0B0A, signal red #DC2626 accents, archival paper "
                "#F2EFEF, soft volumetric light and restrained film grain."
            ),
            (
                f"[Temporal Consistency] one idea over {brief.duration_sec:.0f}s, "
                "stable typography and layout, consistent cards and pins, fluid "
                "transition, no morphing text or extra actions."
            ),
            (
                "[On-screen text] do NOT ask the video model to spell words; "
                "composite text in post. Required PT-BR copy: "
                f'"{brief.on_screen.headline}" with accent "{brief.on_screen.accent}".'
            ),
            (
                "[Formula] Subject+single action + secondary physics + camera/lens "
                "+ lighting/atmosphere + temporal consistency."
            ),
        ]
    )


def render_plan_markdown(plan: EpisodeMotionPlan) -> str:
    """Renderiza o prompt sheet completo do episódio em Markdown."""
    lines = [
        f"# Motion Prompt Sheet — {plan.title}",
        "",
        (
            f"- Episode: `{plan.episode_id or '—'}` | Profile: `{plan.profile}` "
            f"| Language: {plan.language}"
        ),
        (
            f"- Scenes: {plan.scene_count} | Total: {plan.total_duration_sec:.1f}s "
            f"| Schema {plan.schema_version} / compiler {plan.compiler_version}"
        ),
        "",
    ]
    for note in plan.notes:
        lines.extend([f"> {note}", ""])

    lines.extend(
        [
            "## Sumário",
            "",
            "| # | Papel | Fonte | Arquétipo | Headline | s |",
            "|--:|---|---|---|---|--:|",
        ]
    )
    for brief in plan.briefs:
        lines.append(
            f"| {brief.scene_id} | {brief.role or '—'} | {brief.asset_source or '—'} "
            f"| `{brief.archetype.value}` | {brief.on_screen.headline} "
            f"| {brief.duration_sec:.0f} |"
        )
    lines.append("")

    for brief in plan.briefs:
        lines.extend(
            [
                f"## Cena {brief.scene_id} — {brief.on_screen.headline}",
                "",
                f"- **Arquétipo:** `{brief.archetype.value}` ({brief.archetype_reason})",
                f"- **Duração:** {brief.duration_sec:.1f}s",
                f"- **Câmera:** {brief.camera.rig.value} — {brief.camera.movement}",
                f"- **Timecode:** {brief.timecode or '—'}",
                f"- **Telemetria:** `{brief.on_screen.telemetry_code}`",
                f"- **Stamp:** {brief.on_screen.stamp}",
                f"- **Fonte:** {brief.on_screen.source_line or '—'}",
            ]
        )
        if brief.metrics:
            for metric in brief.metrics:
                lines.append(
                    f"- **Métrica:** {metric.label} = {metric.value} {metric.unit} "
                    f"_(trecho: {metric.source_span})_"
                )
        if brief.warnings:
            lines.append(f"- **Warnings:** {'; '.join(brief.warnings)}")
        lines.extend(
            [
                "",
                "### Motion Direction (código / Cinetic / engines DarkFactory)",
                "",
                "```text",
                render_motion_prompt(brief, target="motion_direction"),
                "```",
                "",
                "### Variante T2V (Runway / Kling / Veo / Luma)",
                "",
                "```text",
                render_motion_prompt(brief, target="t2v"),
                "```",
                "",
            ]
        )
    return "\n".join(lines)
