"""DarkFactory — Motion Brief Compiler (ADR-027, Fatia 1; split IMP-0025).

Compila o shotlist/roteiro (schema canônico PT-BR *ou* schema legado Nolan)
em um :class:`~src.video.motion_contracts.EpisodeMotionPlan` validado,
determinístico e offline-first.

A saída tem duas vistas:

* ``*_motion_plan.json`` — contrato máquina (DTOs Pydantic);
* ``*_motion_prompts.md`` — prompt sheet humano com direção de motion por
  cena e uma variante T2V (Runway/Kling/Veo/...) quando fizer sentido.

Nenhum LLM é chamado no Degrau 0/1 (extração determinística). O Degrau 2
(enriquecimento opcional de headlines fracas via LLM local do OpenCode,
``motion_headline_enrichment``) roda **por padrão** e degrada com
fallback determinístico quando o CLI do OpenCode não está disponível ou
o candidato é inválido; use ``--no-enrich-weak-headlines`` para desligar.

Este módulo é a fachada/orquestrador: a extração determinística vive em
``motion_extraction`` e as vistas de prompt em ``motion_prompt_views``
(split behavior-preserving IMP-0025; hashes do EP001 idênticos ao baseline).
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any

from src.video.motion_contracts import (
    BriefArchetype,
    BriefCamera,
    BriefConnection,
    BriefCopy,
    BriefEvidence,
    BriefMetric,
    CameraRig,
    EpisodeMotionPlan,
    MapPlace,
    MapSpec,
    SceneMotionBrief,
)
from src.video.motion_extraction import (
    _GEO_CONTEXT_CUES,
    _STOPWORDS,
    HEADLINE_MAX_CHARS,
    TERM_LEXICON,
    _clip,
    _detect_terms,
    _extract_metrics,
    _extract_places,
    _extract_timecode,
    _fold,
    _headline_for,
    _slugify,
    episode_code,
    episode_file_stem,
    normalize_duration,
    normalize_scene_id,
)
from src.video.motion_prompt_views import (
    render_motion_prompt,
    render_plan_markdown,
)

__all__ = [
    "COMPILER_VERSION",
    "DEFAULT_MOTION_PLAN_DIR",
    "HEADLINE_MAX_CHARS",
    "TERM_LEXICON",
    "compile_episode",
    "compile_shotlist_file",
    "episode_code",
    "episode_file_stem",
    "main",
    "normalize_duration",
    "normalize_scene_id",
    "render_motion_prompt",
    "render_plan_markdown",
    "write_plan_outputs",
]

logger = logging.getLogger("DarkFactory.MotionBriefCompiler")

COMPILER_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_MOTION_PLAN_DIR = BASE_DIR / "data" / "processed" / "motion"


_CAMERA_BY_ARCHETYPE: dict[BriefArchetype, tuple[CameraRig, str, str, float]] = {
    BriefArchetype.EVIDENCE_BOARD: (
        CameraRig.CONTINUOUS_BOARD,
        "Continuous slow camera move across a 3D evidence board with parallax depth",
        "power1.inOut",
        0.45,
    ),
    BriefArchetype.CLASSIFIED_DOSSIER: (
        CameraRig.SLOW_PUSH_IN,
        "Slow physical push-in over the classified dossier",
        "power2.out",
        0.4,
    ),
    BriefArchetype.OSINT_DESKTOP: (
        CameraRig.LATERAL_PAN,
        "Lateral pan across the multi-window OSINT desktop",
        "power1.inOut",
        0.5,
    ),
    BriefArchetype.RADAR_TELEMETRY: (
        CameraRig.STATIC_HUD,
        "Locked-off telemetry camera with a subtle push-in",
        "sine.inOut",
        0.25,
    ),
    BriefArchetype.ZSPACE_PARALLAX: (
        CameraRig.PARALLAX_Z,
        "Z-axis parallax move through layered archival planes",
        "power2.inOut",
        0.6,
    ),
    BriefArchetype.TACTICAL_MAP: (
        CameraRig.LATERAL_PAN,
        "Top-down lateral track following the animated map route draw-on",
        "power1.inOut",
        0.5,
    ),
    BriefArchetype.ISOMETRIC_BLUEPRINT: (
        CameraRig.SLOW_PUSH_IN,
        "Slow push-in across the isometric blueprint as line work draws on",
        "power2.out",
        0.4,
    ),
    BriefArchetype.KEN_BURNS_ARCHIVE: (
        CameraRig.KEN_BURNS,
        "Ken Burns slow zoom and drift over the archival plate",
        "sine.inOut",
        0.35,
    ),
    BriefArchetype.KINETIC_TYPE: (
        CameraRig.SLOW_PUSH_IN,
        "Kinetic typography push-in with a single red accent word",
        "power2.out",
        0.5,
    ),
}


# ---------------------------------------------------------------------------
# Seleção de arquétipo e construção do brief
# ---------------------------------------------------------------------------


def _select_archetype(
    *,
    style_hint: str,
    role: str,
    asset_source: str,
    categories: dict[str, list[str]],
    has_timecode: bool,
    places: list[MapPlace],
    geo_context: bool,
    profile: str,
) -> tuple[BriefArchetype, str]:
    style = (style_hint or "").upper()
    if style and "HERO_AI_DUAL_SHOT" not in style:
        if "MAP" in style:
            return BriefArchetype.TACTICAL_MAP, "legacy_style:map"
        if "DOSSIER" in style:
            return BriefArchetype.CLASSIFIED_DOSSIER, "legacy_style:dossier"
        if "BLUEPRINT" in style or "ANATOMY" in style or "ISOMETRIC" in style:
            return BriefArchetype.ISOMETRIC_BLUEPRINT, "legacy_style:blueprint"
        if "ARCHIVAL" in style or "KEN_BURNS" in style:
            return BriefArchetype.KEN_BURNS_ARCHIVE, "legacy_style:archive"

    source = (asset_source or "").strip().lower()
    role_l = (role or "").strip().lower()

    if source == "broll_archive" or role_l == "support":
        return BriefArchetype.KEN_BURNS_ARCHIVE, "source:broll_archive"
    if source == "ai" or role_l == "hero":
        if profile == "hybrid_premium":
            return BriefArchetype.KINETIC_TYPE, "hero:premium_kinetic"
        return BriefArchetype.EVIDENCE_BOARD, "hero:zero_quota_fallback"

    # A ordem abaixo é semântica: sequência temporal e ação humana forte
    # vencem menções geográficas/abstratas incidentais.
    if has_timecode and (categories.get("mechanism") or categories.get("time")):
        return BriefArchetype.RADAR_TELEMETRY, "explainer:timecode_sequence"
    if categories.get("evacuation"):
        return BriefArchetype.EVIDENCE_BOARD, "explainer:evacuation"
    if categories.get("institutional"):
        return BriefArchetype.CLASSIFIED_DOSSIER, "explainer:institutional"
    if places and geo_context:
        return BriefArchetype.OSINT_DESKTOP, "explainer:geo_entities"
    if categories.get("emergency") or categories.get("radiation"):
        return BriefArchetype.EVIDENCE_BOARD, "explainer:emergency_or_radiation"
    if categories.get("mechanism"):
        return BriefArchetype.ISOMETRIC_BLUEPRINT, "explainer:mechanism"
    return BriefArchetype.EVIDENCE_BOARD, "explainer:default_board"


def _source_line(raw_source: Any) -> str:
    source = re.sub(
        r"^fontes?\s*(a\s+confirmar)?\s*:\s*",
        "",
        str(raw_source or "").strip(),
        flags=re.IGNORECASE,
    )
    return _clip(source, 140)


def _build_evidence(
    scene_id: int,
    narration: str,
    source_raw: str,
    source_line: str,
    places: list[MapPlace],
    metrics: list[BriefMetric],
) -> tuple[list[BriefEvidence], list[BriefConnection]]:
    evidence = [
        BriefEvidence(
            item_id=f"photo_{scene_id}",
            title="REGISTRO FOTOGRAFICO",
            item_type="photo",
            image_hint=f"scene_{scene_id}.jpg",
        ),
        BriefEvidence(
            item_id=f"note_{scene_id}",
            title="NARRATIVA",
            item_type="note",
            note_text=_clip(narration, 220),
        ),
        BriefEvidence(
            item_id=f"source_{scene_id}",
            title="FONTE",
            item_type="document",
            note_text=_clip(source_raw or source_line, 240),
            source_ref=source_line,
        ),
    ]
    connections = [
        BriefConnection(
            from_item_id=f"photo_{scene_id}", to_item_id=f"note_{scene_id}"
        ),
        BriefConnection(
            from_item_id=f"note_{scene_id}", to_item_id=f"source_{scene_id}"
        ),
    ]
    if metrics:
        metric = metrics[0]
        evidence.append(
            BriefEvidence(
                item_id=f"metric_{scene_id}",
                title=metric.label,
                item_type="metric",
                note_text=f"{metric.label}: {metric.value} {metric.unit}".strip(),
            )
        )
        connections.append(
            BriefConnection(
                from_item_id=f"metric_{scene_id}", to_item_id=f"note_{scene_id}"
            )
        )
    if places:
        names = ", ".join(p.name for p in places[:3])
        evidence.append(
            BriefEvidence(
                item_id=f"map_{scene_id}",
                title=f"MAPA: {names}",
                item_type="map",
            )
        )
        connections.append(
            BriefConnection(
                from_item_id=f"map_{scene_id}", to_item_id=f"note_{scene_id}"
            )
        )
    return evidence, connections


def _build_brief(
    scene: dict[str, Any],
    index: int,
    episode_code_value: str,
    profile: str,
    episode_year: str,
) -> SceneMotionBrief:
    scene_id = normalize_scene_id(scene, index)
    duration = normalize_duration(scene)

    narration = str(
        scene.get("narracao_ptbr")
        or scene.get("narration_pt")
        or scene.get("narration")
        or scene.get("descricao")
        or ""
    ).strip()
    role = str(scene.get("role") or "").strip()
    asset_source = str(scene.get("asset_source") or "").strip()
    style_hint = str(scene.get("visual_style_type") or "").strip()
    marker = str(scene.get("timestamp_marker") or "").strip()
    source_raw = str(scene.get("fonte_evidencia") or scene.get("source") or "").strip()
    source_line = _source_line(source_raw)

    folded = _fold(narration)
    timecode, _ = _extract_timecode(narration)
    metrics = _extract_metrics(narration)
    places = _extract_places(folded)
    geo_context = any(cue in folded for cue in _GEO_CONTEXT_CUES)
    categories, term_signals = _detect_terms(folded)

    signals: list[str] = []
    schema_signal = (
        "schema:ptbr_shotlist" if scene.get("narracao_ptbr") else "schema:legacy_nolan"
    )
    signals.append(schema_signal)
    if timecode:
        signals.append(f"timecode:{timecode}")
    for place in places:
        signals.append(f"place:{place.name.lower()}")
    if metrics:
        signals.append("metric:explicit")
    signals.extend(term_signals[:24])

    archetype, reason = _select_archetype(
        style_hint=style_hint,
        role=role,
        asset_source=asset_source,
        categories=categories,
        has_timecode=bool(timecode),
        places=places,
        geo_context=geo_context,
        profile=profile,
    )

    headline, accent = _headline_for(narration, scene_id)
    kicker = f"{episode_code_value} // QUADRO DE EVIDENCIAS"
    stamp = f"ARQUIVO // {episode_year}" if episode_year else "ARQUIVO // INVESTIGACAO"

    telemetry_parts = [episode_code_value, f"CENA {scene_id:02d}"]
    if timecode:
        telemetry_parts.append(timecode)
    elif marker:
        telemetry_parts.append(_clip(marker, 48))
    telemetry_code = " // ".join(telemetry_parts)[:120]

    rig, movement, easing, intensity = _CAMERA_BY_ARCHETYPE[archetype]
    camera = BriefCamera(rig=rig, movement=movement, easing=easing, intensity=intensity)

    evidence, connections = _build_evidence(
        scene_id, narration, source_raw, source_line, places, metrics
    )

    warnings: list[str] = []
    if not narration:
        warnings.append("missing:narracao_ptbr")
    if (
        (asset_source or role)
        and (asset_source == "ai" or role == "hero")
        and profile == "zero_quota"
    ):
        warnings.append("hero_ai_unavailable_zero_quota:usando motion de fallback")
    if reason == "explainer:default_board":
        warnings.append("weak_signals:default_evidence_board")
    headline_content_words = [
        word for word in headline.split() if _fold(word) not in _STOPWORDS
    ]
    if len(headline_content_words) < 2:
        warnings.append("weak_headline:revisar_ou_enriquecer_llm")

    map_spec = (
        MapSpec(
            theater="CHERNOBYL REGION" if places else "",
            places=places,
            route_label="",
        )
        if places
        else None
    )

    return SceneMotionBrief(
        scene_id=scene_id,
        episode_code=episode_code_value,
        role=role,
        asset_source=asset_source,
        duration_sec=duration,
        narration=narration,
        archetype=archetype,
        archetype_reason=reason,
        on_screen=BriefCopy(
            kicker=kicker,
            headline=headline,
            accent=accent,
            telemetry_code=telemetry_code,
            stamp=stamp,
            source_line=source_line,
        ),
        camera=camera,
        timecode=timecode,
        evidence=evidence,
        connections=connections,
        metrics=metrics,
        map_spec=map_spec,
        visual_style_hint=style_hint,
        image_hint=f"scene_{scene_id}.jpg",
        signals=signals,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Compilação do episódio + IO
# ---------------------------------------------------------------------------


def compile_episode(
    shotlist: dict[str, Any],
    *,
    profile: str = "zero_quota",
    source_name: str = "",
) -> EpisodeMotionPlan:
    """Compila um shotlist carregado em :class:`EpisodeMotionPlan`."""
    if not isinstance(shotlist, dict):
        raise TypeError("shotlist deve ser um objeto JSON (dict).")
    raw_scenes = shotlist.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValueError("Shotlist sem cenas: campo 'scenes' ausente ou vazio.")

    title = str(shotlist.get("title") or shotlist.get("topic") or "Untitled Episode")
    topic = str(shotlist.get("topic") or "")
    episode_id = str(shotlist.get("episode_id") or "").strip()
    language = str(shotlist.get("language") or "pt-BR")
    code = episode_code(episode_id, title)
    year_match = re.search(r"(?:19|20)\d{2}", f"{title} {topic}")
    episode_year = year_match.group(0) if year_match else ""

    briefs: list[SceneMotionBrief] = []
    total_duration = 0.0
    for index, raw_scene in enumerate(raw_scenes, start=1):
        if not isinstance(raw_scene, dict):
            continue
        brief = _build_brief(raw_scene, index, code, profile, episode_year)
        briefs.append(brief)
        total_duration += brief.duration_sec

    if not briefs:
        raise ValueError("Nenhuma cena válida encontrada no shotlist.")

    optional_empty = all(
        not str(scene.get("titulo_cena", "")).strip()
        and not str(scene.get("texto_tela_ptbr", "")).strip()
        and not str(scene.get("direcao_visual", "")).strip()
        for scene in raw_scenes
        if isinstance(scene, dict)
    )
    notes: list[str] = []
    if optional_empty:
        notes.append(
            "shotlist: titulo_cena/texto_tela_ptbr/direcao_visual vazios; "
            "copy derivada deterministicamente da narracao."
        )
    notes.append(
        "engine_caveat: templates Argon e OSINT ainda possuem chrome textual "
        "hardcoded dentro do proprio engine; a Fatia 1 cobre contratos, plano, "
        "prompt sheet e adapters de config/DTO."
    )
    if source_name:
        notes.append(f"source: {source_name}")

    return EpisodeMotionPlan(
        compiler_version=COMPILER_VERSION,
        episode_id=episode_id,
        title=title,
        topic=topic,
        language=language,
        profile=profile,
        total_duration_sec=round(total_duration, 3),
        scene_count=len(briefs),
        briefs=briefs,
        notes=notes,
    )


def compile_shotlist_file(
    path: str | Path,
    *,
    profile: str = "zero_quota",
    enrich_weak_headlines: bool = True,
) -> EpisodeMotionPlan:
    """Lê um arquivo shotlist JSON e compila o plano de motion.

    Por padrão enriquece headlines fracas via LLM local do OpenCode
    (Degrau 2), com fallback determinístico quando o CLI não está
    disponível. Passe ``enrich_weak_headlines=False`` para desativar.
    """
    shotlist_path = Path(path)
    data = json.loads(shotlist_path.read_text(encoding="utf-8"))
    plan = compile_episode(data, profile=profile, source_name=shotlist_path.name)
    if enrich_weak_headlines:
        from src.video.motion_headline_enrichment import enrich_plan_with_opencode

        enriched = enrich_plan_with_opencode(plan)
        if enriched:
            logger.info("Headlines fracas enriquecidas via OpenCode LLM: %s", enriched)
    return plan

def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{uuid.uuid4().hex[:8]}")
    try:
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def write_plan_outputs(
    plan: EpisodeMotionPlan,
    out_dir: str | Path,
    *,
    stem: str | None = None,
) -> tuple[Path, Path]:
    """Escreve o plano JSON e o prompt sheet Markdown (escrita atômica)."""
    output_dir = Path(out_dir)
    base = (stem or _slugify(plan.title))[:60] or "episode"
    json_path = output_dir / f"{base}_motion_plan.json"
    md_path = output_dir / f"{base}_motion_prompts.md"
    _atomic_write_text(json_path, plan.model_dump_json(indent=2))
    _atomic_write_text(md_path, render_plan_markdown(plan))
    logger.info("Motion plan escrito: %s + %s", json_path.name, md_path.name)
    return json_path, md_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """CLI: compila um shotlist em plano JSON + prompt sheet Markdown."""
    import argparse

    parser = argparse.ArgumentParser(
        description="DarkFactory Motion Brief Compiler (shotlist -> motion plan + prompts)."
    )
    parser.add_argument("shotlist", nargs="?", help="Caminho do shotlist JSON.")
    parser.add_argument("--shotlist", dest="shotlist_opt", default="")
    parser.add_argument(
        "--profile",
        default="zero_quota",
        choices=["zero_quota", "hybrid_premium"],
    )
    parser.add_argument("--out-dir", default=str(DEFAULT_MOTION_PLAN_DIR))
    parser.add_argument(
        "--no-enrich-weak-headlines",
        dest="enrich_weak_headlines",
        action="store_false",
        help=(
            "Desativa o enriquecimento LLM (Degrau 2) de headlines fracas. "
            "Por padrão o enriquecimento está ligado e degrada com fallback "
            "determinístico quando o OpenCode CLI não está disponível."
        ),
    )
    parser.set_defaults(enrich_weak_headlines=True)
    args = parser.parse_args(argv)

    target = args.shotlist_opt or args.shotlist
    if not target:
        parser.error("Informe o caminho do shotlist (posicional ou --shotlist).")

    plan = compile_shotlist_file(
        target,
        profile=args.profile,
        enrich_weak_headlines=args.enrich_weak_headlines,
    )
    if not args.enrich_weak_headlines:
        print("[motion-brief] enriquecimento LLM de headlines fracas: desativado")
    stem = episode_file_stem(target, plan)
    json_path, md_path = write_plan_outputs(plan, args.out_dir, stem=stem)
    print(f"[motion-brief] {plan.scene_count} cenas / {plan.total_duration_sec:.1f}s")
    print(f"[motion-brief] JSON: {json_path}")
    print(f"[motion-brief] MD:   {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
