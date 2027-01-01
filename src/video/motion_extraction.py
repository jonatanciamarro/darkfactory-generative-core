"""DarkFactory — Motion Brief Extraction (ADR-027, split IMP-0025).

Degrau 0/1 determinístico e offline-first: normalização de texto do
shotlist, gazetteer/léxico PT-BR e extratores (timecode, métricas,
lugares, termos, headline). Extraído verbatim de
``motion_brief_compiler.py``; o compiler permanece como fachada pública.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from src.video.motion_contracts import (
    BriefMetric,
    EpisodeMotionPlan,
    MapPlace,
)

HEADLINE_MAX_CHARS = 64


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
