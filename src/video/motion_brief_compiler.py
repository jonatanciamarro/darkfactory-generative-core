"""DarkFactory — Motion Brief Compiler (ADR-027, Fatia 1).

Compila o shotlist/roteiro (schema canônico PT-BR *ou* schema legado Nolan)
em um :class:`~src.video.motion_contracts.EpisodeMotionPlan` validado,
determinístico e offline-first.

A saída tem duas vistas:

* ``*_motion_plan.json`` — contrato máquina (DTOs Pydantic);
* ``*_motion_prompts.md`` — prompt sheet humano com direção de motion por
  cena e uma variante T2V (Runway/Kling/Veo/...) quando fizer sentido.

Nenhum LLM é chamado aqui (Degrau 0/1 da escada de agência); enriquecimento
semântico opcional com LLM fica para fatia posterior atrás de flag premium.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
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

logger = logging.getLogger("DarkFactory.MotionBriefCompiler")

COMPILER_VERSION = "1.0.0"
HEADLINE_MAX_CHARS = 64

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_MOTION_PLAN_DIR = BASE_DIR / "data" / "processed" / "motion"

# ---------------------------------------------------------------------------
# Normalização de texto
# ---------------------------------------------------------------------------


def _fold(text: Any) -> str:
    """Remove acentos e coloca em maiúsculas para matching lexical."""
    normalized = unicodedata.normalize("NFKD", str(text or ""))
    ascii_only = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return ascii_only.upper()


def _slugify(value: str) -> str:
    return (
        re.sub(r"[^a-zA-Z0-9]+", "_", (value or "episode").strip().lower()).strip("_")[
            :60
        ]
        or "episode"
    )


def _clip(text: Any, limit: int) -> str:
    """Colapsa whitespace e corta no último espaço antes de ``limit``."""
    collapsed = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(collapsed) <= limit:
        return collapsed
    cut = collapsed[:limit].rsplit(" ", 1)[0].strip()
    return f"{cut or collapsed[:limit].strip()}..."


def normalize_scene_id(scene: dict[str, Any], index: int) -> int:
    """Normaliza o id da cena (``scene``, ``scene_id`` ou fallback posicional)."""
    raw = scene.get("scene_id", scene.get("scene", index))
    try:
        return int(raw)
    except (TypeError, ValueError):
        digits = "".join(ch for ch in str(raw) if ch.isdigit())
        if digits:
            return int(digits)
    return index


def normalize_duration(scene: dict[str, Any]) -> float:
    """Duração com a mesma precedência do Step 3.5 (``estimated`` > ``duracao``)."""
    raw = scene.get("estimated_duration_sec", scene.get("duracao_sec", 6.0))
    try:
        duration = float(raw)
    except (TypeError, ValueError):
        return 6.0
    return duration if duration > 0 else 6.0


def episode_code(episode_id: str, title: str) -> str:
    """Código curto de episódio para HUD/telemetria."""
    if episode_id and str(episode_id).strip():
        code = re.sub(r"[^A-Za-z0-9]+", "-", str(episode_id)).strip("-").upper()
        if code:
            return code[:20]
    words = re.findall(r"[A-Za-z0-9]+", title or "")
    return ("-".join(words[:2]).upper()[:20]) or "DF-ARCHIVE"


def episode_file_stem(path: str | Path, plan: EpisodeMotionPlan) -> str:
    """Nome base dos artefatos: prefixo ``epNNN`` do arquivo, senão slug do título."""
    match = re.match(r"\s*(ep\s*\d+)", Path(path).stem, flags=re.IGNORECASE)
    if match:
        return re.sub(r"\s+", "", match.group(1)).lower()
    return _slugify(plan.title)


# ---------------------------------------------------------------------------
# Extratores (Degrau 0/1: regex + gazetteer + léxico)
# ---------------------------------------------------------------------------

_PT_WRITTEN_TIME_RE = re.compile(
    r"(\d{1,2})\s*hora[s]?\s*,\s*(\d{1,2})\s*minuto[s]?\s*e\s*(\d{1,2})\s*segundo[s]?",
    flags=re.IGNORECASE,
)
_COLON_TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?\b")
_H_TIME_RE = re.compile(
    r"\b(\d{1,2})\s*h\s*(\d{1,2})(?:\s*min)?(?:\s*e?\s*(\d{1,2})\s*s(?:egundos?)?)?\b",
    flags=re.IGNORECASE,
)
_METRIC_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(%|mSv|Sv|Gy|MW|GW|kW|km|metros?|toneladas?)\b",
    flags=re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_CLAUSE_SPLIT_RE = re.compile(r"[,;:—–]")

_UNIT_LABEL = {
    "%": "PERCENTUAL",
    "MSV": "RADIACAO",
    "SV": "RADIACAO",
    "GY": "DOSE_ABSORVIDA",
    "MW": "POTENCIA_MW",
    "GW": "POTENCIA_GW",
    "KW": "POTENCIA_KW",
    "KM": "DISTANCIA_KM",
    "METRO": "DISTANCIA_M",
    "METROS": "DISTANCIA_M",
    "TONELADA": "MASSA_T",
    "TONELADAS": "MASSA_T",
}

# Gazetteer offline (coordenadas factuais de referência, não conteúdo do roteiro).
_GAZETTEER: dict[str, tuple[str, float, float, str]] = {
    "CHERNOBYL": ("CHERNOBYL", 51.3894, 30.0994, "plant"),
    "CHERNOBIL": ("CHERNOBYL", 51.3894, 30.0994, "plant"),
    "CHORNOBYL": ("CHERNOBYL", 51.3894, 30.0994, "plant"),
    "PRIPYAT": ("PRIPYAT", 51.4055, 30.0566, "city"),
    "PRIPIAT": ("PRIPYAT", 51.4055, 30.0566, "city"),
    "KIEV": ("KIEV", 50.4501, 30.5234, "city"),
    "KYIV": ("KIEV", 50.4501, 30.5234, "city"),
    "MOSCOU": ("MOSCOU", 55.7558, 37.6173, "city"),
    "MOSCOW": ("MOSCOU", 55.7558, 37.6173, "city"),
}
_GEO_COUNTRY_TERMS = ("UCRANIA", "UKRAINE", "BIELORRUSSIA", "BELARUS", "RUSSIA")

# Pistas de que o lugar é o assunto visual (e não menção incidental).
_GEO_CONTEXT_CUES = (
    "FICAVA",
    "LOCALIZADA",
    "LOCALIZADO",
    "NORTE DA",
    "SUL DA",
    "LESTE DA",
    "OESTE DA",
    "VIZINHA",
    "VIZINHO",
    "REGIAO",
    "COORDENAD",
    "MAPA",
    "FRONTEIRA",
    "DISTANCIA",
    "EXCLUSAO",
    "SETOR",
)

# Léxico operacional PT-BR (formas canônicas sem acento; matching sobre texto foldado).
TERM_LEXICON: dict[str, tuple[str, ...]] = {
    "mechanism": (
        "RBMK",
        "BARRAS DE CONTROLE",
        "AZ-5",
        "AZ5",
        "XENONIO",
        "XENON",
        "VAPOR",
        "TURBINA",
        "TURBINAS",
        "NEUTRONS",
        "REATIVIDADE",
        "GRAFITE",
        "COMBUSTIVEL",
        "AGUA",
        "BOMBAS",
        "VALVULAS",
        "NUCLEO",
        "POTENCIA",
        "TESTE DE SEGURANCA",
        "GERADORES DIESEL",
        "REATOR",
        "EXPERIMENTO",
        "DESLIGAMENTO",
    ),
    "time": (
        "HORA",
        "HORAS",
        "MINUTO",
        "MINUTOS",
        "SEGUNDO",
        "SEGUNDOS",
        "CRONOGRAMA",
        "TURNO",
        "MADRUGADA",
        "NOITE",
        "ADIADO",
        "TEMPO",
    ),
    "evacuation": (
        "EVACUAR",
        "EVACUACAO",
        "ONIBUS",
        "FILAS",
        "FAMILIAS",
        "MORADORES",
        "ABRIGO",
        "ESVAZIAR",
        "DESLOCAMENTO",
        "DEIXARAM CASAS",
    ),
    "radiation": (
        "RADIACAO",
        "RADIOATIVO",
        "RADIOATIVA",
        "DOSIMETRO",
        "DOSIMETROS",
        "CONTAMINACAO",
        "NUVEM",
        "EXPOSICAO",
        "INVISIVEL",
    ),
    "emergency": (
        "BOMBEIROS",
        "INCENDIO",
        "CHAMAS",
        "TELHADO",
        "DESTROCOS",
        "EXPLOSAO",
        "EXPLODIU",
    ),
    "institutional": (
        "AUTORIDADES",
        "SILENCIO",
        "INFORMACAO",
        "COMUNICACAO",
        "PROCEDIMENTO",
        "CULTURA",
        "PRESSAO",
        "NEGACAO",
        "PROTOCOLO",
        "DECISAO",
        "INSTITUCION",
    ),
}

_HEADLINE_PRIORITY = (
    "EXPERIMENTO",
    "TESTE DE SEGURANCA",
    "AZ-5",
    "BARRAS DE CONTROLE",
    "EXPLOSAO",
    "EXPLODIU",
    "EVACUACAO",
    "ONIBUS",
    "BOMBEIROS",
    "INCENDIO",
    "RADIACAO",
    "DOSIMETRO",
    "PRIPYAT",
    "CHERNOBYL",
    "RBMK",
    "XENONIO",
    "TURBINA",
    "VAPOR",
    "REATIVIDADE",
    "DESLIGAMENTO",
    "CRONOGRAMA",
    "AUTORIDADES",
    "FAMILIAS",
    "CRIANCAS",
    "SILENCIO",
    "FALHAS DE PROJETO",
    "DECISOES",
    "DESASTRE",
    "ACIDENTE",
    "MADRUGADA",
)

_STOPWORDS = {
    "A",
    "O",
    "AS",
    "OS",
    "UM",
    "UMA",
    "UNS",
    "UMAS",
    "DE",
    "DO",
    "DA",
    "DOS",
    "DAS",
    "EM",
    "NO",
    "NA",
    "NOS",
    "NAS",
    "PARA",
    "POR",
    "COM",
    "SEM",
    "SOBRE",
    "QUE",
    "E",
    "OU",
    "MAS",
    "SE",
    "COMO",
    "MAIS",
    "MENOS",
    "MUITO",
    "POUCO",
    "SUA",
    "SEU",
    "SUAS",
    "SEUS",
    "AO",
    "AOS",
    "ESTA",
    "ESTE",
    "ESTAS",
    "ESTES",
    "ISSO",
    "ISTO",
    "ERA",
    "FOI",
    "FORAM",
    "SER",
    "ESTAR",
    "ESTAVA",
    "HAVIA",
    "TINHA",
    "TINHAM",
    "JA",
    "TAMBEM",
    "ENTAO",
    "QUANDO",
    "ENQUANTO",
    "DEPOIS",
    "ANTES",
    "ATE",
    "DESDE",
    "DURANTE",
    "MESMO",
    "MESMA",
    "SO",
    "APENAS",
    "DELA",
    "DELE",
    "DELES",
    "DELAS",
}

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
# Extração
# ---------------------------------------------------------------------------


def _extract_timecode(text: str) -> tuple[str, str]:
    for pattern in (_PT_WRITTEN_TIME_RE, _COLON_TIME_RE, _H_TIME_RE):
        match = pattern.search(text)
        if not match:
            continue
        groups = match.groups()
        try:
            if pattern is _PT_WRITTEN_TIME_RE:
                hours, minutes, seconds = (int(g) for g in groups)
            elif pattern is _COLON_TIME_RE:
                hours, minutes = int(groups[0]), int(groups[1])
                seconds = int(groups[2] or 0)
            else:
                hours, minutes = int(groups[0]), int(groups[1])
                seconds = int(groups[2] or 0)
        except (TypeError, ValueError):
            continue
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}", match.group(0).strip()
    return "", ""


def _extract_metrics(text: str) -> list[BriefMetric]:
    metrics: list[BriefMetric] = []
    for match in _METRIC_RE.finditer(text):
        raw_value, raw_unit = match.group(1), match.group(2)
        value = raw_value.replace(",", ".")
        unit_key = raw_unit.upper()
        label = _UNIT_LABEL.get(unit_key, "MEDIDA")
        metrics.append(
            BriefMetric(
                label=label,
                value=value,
                unit=raw_unit,
                source_span=match.group(0).strip(),
            )
        )
    return metrics


def _extract_places(folded_text: str) -> list[MapPlace]:
    places: list[MapPlace] = []
    seen: set[str] = set()
    for key, (canonical, lat, lon, kind) in _GAZETTEER.items():
        if canonical in seen:
            continue
        if re.search(rf"\b{re.escape(key)}\b", folded_text):
            seen.add(canonical)
            places.append(MapPlace(name=canonical, lat=lat, lon=lon, kind=kind))
    return places


def _detect_terms(folded_text: str) -> tuple[dict[str, list[str]], list[str]]:
    categories: dict[str, list[str]] = {}
    signals: list[str] = []
    for category, terms in TERM_LEXICON.items():
        hits: list[str] = []
        for term in terms:
            if term in folded_text:
                term_id = term.lower().replace(" ", "-")
                hits.append(term_id)
                signal = f"term:{term_id}"
                if signal not in signals:
                    signals.append(signal)
        if hits:
            categories[category] = hits
    return categories, signals


def _tokenize_clause(text: str) -> list[str]:
    return re.findall(r"[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9'\-]*", text)


def _pick_clause(sentence: str, folded_term: str) -> str:
    for clause in _CLAUSE_SPLIT_RE.split(sentence):
        if folded_term in _fold(clause):
            return clause.strip()
    return sentence


def _find_anchor_index(tokens: list[str], folded_first_word: str) -> int | None:
    folded_tokens = [_fold(t) for t in tokens]
    return next(
        (
            i
            for i, tok in enumerate(folded_tokens)
            if tok == folded_first_word or tok.startswith(folded_first_word)
        ),
        None,
    )


def _select_headline_window(
    sentence: str,
    clause: str,
    folded_first_word: str,
    max_words: int = 6,
    anchor_span: int = 1,
) -> list[str]:
    """Recorta a melhor janela de palavras ao redor do termo-âncora.

    Prefere a cláusula quando ela é curta; em frases longas usa janela
    assimétrica (4 palavras antes, o termo-âncora + 2 depois) expandindo
    até ``max_words``. ``anchor_span`` é o número de palavras do termo
    âncora (ex.: "TESTE DE SEGURANCA" ocupa 3 tokens).
    """
    clause_tokens = _tokenize_clause(clause)
    clause_content = [t for t in clause_tokens if _fold(t) not in _STOPWORDS]
    if len(clause_content) >= 2 and len(clause_tokens) <= max_words + 2:
        return clause_tokens

    tokens = _tokenize_clause(sentence)
    if not tokens:
        return []
    idx = _find_anchor_index(tokens, folded_first_word)
    if idx is None:
        idx = max(range(len(tokens)), key=lambda i: len(tokens[i]))

    if len(tokens) <= max_words:
        return tokens

    start = max(0, idx - 4)
    end = min(len(tokens), idx + max(1, anchor_span) + 2)
    while end - start < max_words and start > 0:
        start -= 1
    return tokens[start:end]


def _headline_for(text: str, scene_id: int) -> tuple[str, str]:
    """Extrai headline curta (≤ 64 chars) e palavra de destaque literal."""
    if not text or not text.strip():
        return f"CENA {scene_id}", "CENA"

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    folded_full = _fold(text)

    anchor_term = ""
    anchor_sentence = sentences[0] if sentences else text
    for term in _HEADLINE_PRIORITY:
        if term in folded_full:
            for sentence in sentences:
                if term in _fold(sentence):
                    anchor_term = term
                    anchor_sentence = sentence
                    break
            if anchor_term:
                break

    if anchor_term:
        anchor_words = anchor_term.split()
        first_word = anchor_words[0]
        clause = _pick_clause(anchor_sentence, anchor_term)
        chosen = _select_headline_window(
            anchor_sentence,
            clause,
            first_word,
            anchor_span=len(anchor_words),
        )
    else:
        sentence_tokens = _tokenize_clause(anchor_sentence)
        content = [
            t for t in sentence_tokens if _fold(t) not in _STOPWORDS and len(t) > 3
        ]
        if not content:
            chosen = sentence_tokens[:5] or [f"CENA-{scene_id}"]
            anchor_term = _fold(chosen[-1])
        else:
            anchor_literal = max(content, key=len)
            anchor_term = _fold(anchor_literal)
            chosen = _select_headline_window(
                anchor_sentence,
                anchor_sentence,
                anchor_term.split()[0],
            )

    while len(chosen) > 1 and _fold(chosen[0]) in _STOPWORDS:
        chosen.pop(0)
    while len(chosen) > 1 and _fold(chosen[-1]) in _STOPWORDS:
        chosen.pop()

    headline = " ".join(chosen).upper()
    accent = ""
    for token in chosen:
        if _fold(token) == anchor_term.split()[0] or (
            anchor_term and _fold(token).startswith(anchor_term.split()[0])
        ):
            accent = token.upper()
            break
    if not accent:
        accent = max(chosen, key=len).upper() if chosen else f"CENA {scene_id}"
    return _cap_headline(headline, accent)


def _cap_headline(headline: str, accent: str) -> tuple[str, str]:
    words = headline.split()
    while len(" ".join(words)) > HEADLINE_MAX_CHARS and len(words) > 1:
        words.pop()
    capped = " ".join(words)
    if accent not in capped:
        accent = max(words, key=len) if words else accent
    return capped, accent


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
    path: str | Path, *, profile: str = "zero_quota"
) -> EpisodeMotionPlan:
    """Lê um arquivo shotlist JSON e compila o plano de motion."""
    shotlist_path = Path(path)
    data = json.loads(shotlist_path.read_text(encoding="utf-8"))
    return compile_episode(data, profile=profile, source_name=shotlist_path.name)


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
    args = parser.parse_args(argv)

    target = args.shotlist_opt or args.shotlist
    if not target:
        parser.error("Informe o caminho do shotlist (posicional ou --shotlist).")

    plan = compile_shotlist_file(target, profile=args.profile)
    stem = episode_file_stem(target, plan)
    json_path, md_path = write_plan_outputs(plan, args.out_dir, stem=stem)
    print(f"[motion-brief] {plan.scene_count} cenas / {plan.total_duration_sec:.1f}s")
    print(f"[motion-brief] JSON: {json_path}")
    print(f"[motion-brief] MD:   {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
