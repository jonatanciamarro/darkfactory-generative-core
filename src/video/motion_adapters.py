"""DarkFactory — Adapters Motion Brief -> DTOs de engine (ADR-027 Fatia 1).

Cada adapter é fino e não contém regra de negócio: apenas traduz
:class:`~src.video.motion_contracts.SceneMotionBrief` para o contrato que o
engine já espera. Imports dos engines são feitos dentro das funções para
manter o compiler leve e evitar import cycles.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.video.motion_contracts import (
    BriefArchetype,
    MotionChromeLabels,
    SceneMotionBrief,
)

if TYPE_CHECKING:
    from src.video.argon_documentary_motion import ArgonDocumentaryConfig
    from src.video.cinetic_episode_motion import CineticSceneConfig
    from src.video.netflix_investigative_motion import NetflixInvestigativeSceneDTO

# Slots determinísticos de posicionamento no quadro de cortiça 1920x1080.
_CORKBOARD_SLOTS: tuple[tuple[int, int], ...] = (
    (520, 430),
    (1030, 470),
    (1490, 570),
    (820, 770),
    (1340, 810),
    (300, 700),
)

_NETFLIX_ARCHETYPE_MAP: dict[BriefArchetype, str] = {
    BriefArchetype.EVIDENCE_BOARD: "CORKBOARD_CONSPIRACY",
    BriefArchetype.KEN_BURNS_ARCHIVE: "CORKBOARD_CONSPIRACY",
    BriefArchetype.KINETIC_TYPE: "CORKBOARD_CONSPIRACY",
    BriefArchetype.ZSPACE_PARALLAX: "CORKBOARD_CONSPIRACY",
    BriefArchetype.CLASSIFIED_DOSSIER: "TACTILE_CLASSIFIED_DOSSIER",
    BriefArchetype.ISOMETRIC_BLUEPRINT: "TACTILE_CLASSIFIED_DOSSIER",
    BriefArchetype.OSINT_DESKTOP: "NETFLIX_OSINT_DESKTOP",
    BriefArchetype.TACTICAL_MAP: "NETFLIX_OSINT_DESKTOP",
    BriefArchetype.RADAR_TELEMETRY: "NETFLIX_OSINT_DESKTOP",
}

_ARGON_ARCHETYPE_MAP: dict[BriefArchetype, str] = {
    BriefArchetype.RADAR_TELEMETRY: "RADAR_TELEMETRY",
    BriefArchetype.ZSPACE_PARALLAX: "ZSPACE_BUNKER_PARALLAX",
    BriefArchetype.KEN_BURNS_ARCHIVE: "ZSPACE_BUNKER_PARALLAX",
    BriefArchetype.CLASSIFIED_DOSSIER: "CLASSIFIED_DOSSIER_INVERSION",
    BriefArchetype.ISOMETRIC_BLUEPRINT: "CLASSIFIED_DOSSIER_INVERSION",
    BriefArchetype.EVIDENCE_BOARD: "CLASSIFIED_DOSSIER_INVERSION",
    BriefArchetype.OSINT_DESKTOP: "NETFLIX_OSINT_STAGE",
    BriefArchetype.TACTICAL_MAP: "NETFLIX_OSINT_STAGE",
    BriefArchetype.KINETIC_TYPE: "NETFLIX_OSINT_STAGE",
}


def _photo_path(brief: SceneMotionBrief, broll_dir: str | Path | None) -> str | None:
    if not broll_dir or not brief.image_hint:
        return None
    return str(Path(broll_dir) / brief.image_hint)


def _chrome_for_brief(brief: SceneMotionBrief) -> MotionChromeLabels:
    """Rótulos de HUD derivados do brief (ADR-027 Fatia 2).

    Substitui o chrome soviético hardcoded dos templates Argon/Netflix por
    valores episódio-neutros derivados deterministicamente do roteiro
    (código do episódio, timecode, métricas, lugares e fonte da cena).
    """
    places = list(brief.map_spec.places) if brief.map_spec else []
    place_names = [place.name for place in places if place.name]
    headline_upper = brief.on_screen.headline.strip().upper()

    coords = "—"
    for place in places:
        if place.lat is not None and place.lon is not None:
            coords = f"{place.lat:.4f}°, {place.lon:.4f}°"
            break

    def _metric(index: int) -> tuple[str, str]:
        if index < len(brief.metrics):
            metric = brief.metrics[index]
            value = f"{metric.value} {metric.unit}".strip()
            return metric.label.upper()[:24], value[:24]
        return "", ""

    kpi_1_label, kpi_1_value = _metric(0)
    kpi_2_label, kpi_2_value = _metric(1)
    kpi_3_label, kpi_3_value = _metric(2)

    source_ref = ""
    for evidence in brief.evidence:
        if evidence.source_ref:
            source_ref = evidence.source_ref.strip().rstrip(".")
            break
    if not source_ref:
        source_ref = brief.on_screen.source_line.strip().rstrip(".")

    episode_code = brief.episode_code.strip() or "DF-ARCHIVE"
    target_name = place_names[-1] if place_names else headline_upper[:32]

    return MotionChromeLabels(
        system_label=f"SYSTEM: {episode_code} // INVESTIGATIVE ARCHIVE",
        satellite_label=(
            f"RECONSTRUCTION // {place_names[0].upper()[:32]}"
            if place_names
            else "OSINT RECONSTRUCTION"
        ),
        kpi_1_label=kpi_1_label or "RADAR LOCK",
        kpi_1_value=kpi_1_value or "—",
        kpi_2_label=kpi_2_label or "TIMECODE",
        kpi_2_value=kpi_2_value or brief.timecode or "--:--:--",
        kpi_3_label=kpi_3_label or "EVIDENCE",
        kpi_3_value=kpi_3_value or "ARCHIVED",
        confidence_value=source_ref.upper()[:40] or "PUBLIC ARCHIVE",
        coordinates_value=coords,
        evidence_item_code=f"EVIDENCE ITEM // {episode_code}-{brief.scene_id:03d}",
        osint_window_title=f"RECONSTRUCTION // {headline_upper[:36]}"
        if headline_upper
        else "ORBITAL TRACK // RECONSTRUCTION",
        osint_kpi_sat_value=f"{episode_code} S{brief.scene_id:02d}",
        osint_map_marker=f"TARGET // {target_name.upper()[:36]}"
        if target_name
        else "TARGET // EVIDENCE SITE",
        nf_default_map_route=" -> ".join(place_names[:3]).upper()
        if place_names
        else "ARCHIVE -> EVIDENCE SITE",
        nf_target_label=f"TARGET: {target_name.upper()[:40]} [ACTIVE]"
        if target_name
        else "TARGET: EVIDENCE SITE [ACTIVE]",
        nf_terminal_line_1=(
            f"{episode_code} // {brief.timecode} - RECONSTRUCTION"
            if brief.timecode
            else "ARCHIVAL FEED - RECONSTRUCTION"
        ),
        nf_terminal_line_2=source_ref.upper()[:48] or "EVIDENCE UNDER REVIEW",
    )


def brief_to_cinetic_config(
    brief: SceneMotionBrief,
    *,
    base_image: Path | str | None = None,
    duration_sec: float | None = None,
) -> CineticSceneConfig:
    """Converte para :class:`CineticSceneConfig` (engine Cinetic de episódio)."""
    from src.video.cinetic_episode_motion import CineticSceneConfig

    return CineticSceneConfig(
        scene_id=brief.scene_id,
        headline=brief.on_screen.headline,
        accent_word=brief.on_screen.accent,
        stamp_text=brief.on_screen.stamp[:60] or "TOP SECRET // DECLASSIFIED",
        telemetry=brief.on_screen.telemetry_code[:120],
        duration_sec=float(
            duration_sec if duration_sec is not None else brief.duration_sec
        ),
        base_image=Path(base_image) if base_image else None,
        visual_style="INVESTIGATIVE_KEN_BURNS",
        timecode=brief.timecode or "00:00:00",
        dossier_code=f"{brief.episode_code}-ARCHIVE"[:40],
    )


def brief_to_argon_config(
    brief: SceneMotionBrief,
    *,
    broll_dir: str | Path | None = None,
    duration_sec: float | None = None,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> ArgonDocumentaryConfig:
    """Converte para :class:`ArgonDocumentaryConfig` (Swiss-Telemetry)."""
    from src.video.argon_documentary_motion import (
        ArgonDocumentaryConfig,
        ArgonMotionArchetype,
    )

    archetype_member = _ARGON_ARCHETYPE_MAP[brief.archetype]
    resolved_duration = float(
        duration_sec if duration_sec is not None else brief.duration_sec
    )
    # ArgonDocumentaryConfig limita duração a 30s e fps a [24, 60].
    resolved_duration = min(max(resolved_duration, 0.1), 30.0)
    resolved_fps = min(max(int(fps), 24), 60)

    metrics = {
        metric.label: f"{metric.value} {metric.unit}".strip()
        for metric in brief.metrics
    }

    return ArgonDocumentaryConfig(
        scene_id=brief.scene_id,
        archetype=ArgonMotionArchetype[archetype_member],
        title=brief.on_screen.headline,
        subtitle=brief.on_screen.accent,
        narrative_thesis=brief.narration[:240],
        telemetry_code=brief.on_screen.telemetry_code[:120],
        chrome=_chrome_for_brief(brief),
        metrics=metrics,
        archival_image_path=_photo_path(brief, broll_dir),
        duration_sec=resolved_duration,
        fps=resolved_fps,
        width=width,
        height=height,
    )


def _build_corkboard_items(
    brief: SceneMotionBrief, photo_path: str | None
) -> list[Any]:
    from src.video.netflix_investigative_motion import PinnedEvidenceItem

    items: list[Any] = []
    for index, evidence in enumerate(brief.evidence):
        slot = _CORKBOARD_SLOTS[index % len(_CORKBOARD_SLOTS)]
        image_path = photo_path if evidence.item_type == "photo" else None
        items.append(
            PinnedEvidenceItem(
                item_id=evidence.item_id,
                title=evidence.title[:48],
                item_type=evidence.item_type,
                image_path=image_path,
                note_text=evidence.note_text[:280] or None,
                position_xy=slot,
                rotation_deg=float(((index % 3) - 1) * 2),
                pin_color="red" if index == 0 else "brass",
            )
        )
    return items


def _build_osint_windows(brief: SceneMotionBrief) -> list[Any]:
    from src.video.netflix_investigative_motion import OSINTWindow

    place_names = [p.name for p in (brief.map_spec.places if brief.map_spec else [])]
    route = (
        " -> ".join(place_names[:3]) if place_names else brief.on_screen.headline[:48]
    )
    return [
        OSINTWindow(
            window_id="w_map",
            title=f"VECTOR MAP // {route[:42]}",
            window_type="map_route",
            rect=(120, 150, 820, 540),
            content_data={
                "route": route,
                "target": place_names[-1] if place_names else "",
            },
            z_index=1,
        ),
        OSINTWindow(
            window_id="w_evidence",
            title="FORENSIC EVIDENCE // NARRATION",
            window_type="split_evidence",
            rect=(980, 210, 820, 690),
            content_data={"broll": True, "headline": brief.on_screen.headline},
            z_index=2,
        ),
    ]


def brief_to_netflix_dto(
    brief: SceneMotionBrief,
    *,
    broll_dir: str | Path | None = None,
    duration_sec: float | None = None,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> NetflixInvestigativeSceneDTO:
    """Converte para :class:`NetflixInvestigativeSceneDTO` (3 arquétipos)."""
    from src.video.netflix_investigative_motion import (
        DossierConfig,
        MotionArchetype,
        NetflixInvestigativeSceneDTO,
        RedStringConnection,
    )

    archetype = MotionArchetype(_NETFLIX_ARCHETYPE_MAP[brief.archetype])
    photo_path = _photo_path(brief, broll_dir)
    resolved_duration = float(
        duration_sec if duration_sec is not None else brief.duration_sec
    )

    corkboard_items: list[Any] = []
    red_strings: list[Any] = []
    dossier_config: Any = None
    osint_windows: list[Any] = []

    if archetype == MotionArchetype.CORKBOARD_CONSPIRACY:
        corkboard_items = _build_corkboard_items(brief, photo_path)
        item_ids = {item.item_id for item in corkboard_items}
        red_strings = [
            RedStringConnection(
                from_item_id=conn.from_item_id,
                to_item_id=conn.to_item_id,
            )
            for conn in brief.connections
            if conn.from_item_id in item_ids and conn.to_item_id in item_ids
        ]
    elif archetype == MotionArchetype.TACTILE_CLASSIFIED_DOSSIER:
        dossier_config = DossierConfig(
            case_number=f"CASE {brief.episode_code} // SCENE {brief.scene_id:02d}",
            subject_title=brief.on_screen.headline[:60],
            stamp_headline=brief.on_screen.accent[:24] or "EVIDENCIA",
            stamp_subtitle=brief.on_screen.stamp[:60],
            stamped_badge=brief.on_screen.kicker[:60],
            pinned_photo_path=photo_path,
        )
    else:  # NETFLIX_OSINT_DESKTOP
        osint_windows = _build_osint_windows(brief)

    return NetflixInvestigativeSceneDTO(
        scene_id=brief.scene_id,
        archetype=archetype,
        duration_sec=resolved_duration,
        resolution=(int(width), int(height)),
        fps=int(fps),
        corkboard_items=corkboard_items,
        red_strings=red_strings,
        dossier_config=dossier_config,
        osint_windows=osint_windows,
        chrome=_chrome_for_brief(brief),
        camera_movement=brief.camera.movement,
        mirror_to_broll=True,
    )


def brief_to_hyperframes_template(brief: SceneMotionBrief) -> str:
    """Mapeia o brief para o nome de template do HyperFramesMotionEngine."""
    if brief.archetype == BriefArchetype.CLASSIFIED_DOSSIER:
        return "declassified_dossier"
    if brief.archetype == BriefArchetype.ISOMETRIC_BLUEPRINT:
        if "blueprint" in brief.visual_style_hint.lower():
            return "blueprint_notebook"
        return "anatomy_mechanical"
    return "anatomy_mechanical"
