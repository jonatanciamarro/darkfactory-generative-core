"""Refiner de prompt e contrato HTML/GSAP do Code Video Generator (IMP-0037).

O prompt bruto da cena Nolan **não** vai direto para a LLM: ele é estruturado a
partir de um :class:`~src.video.code_video_contracts.CodeVideoBrief` (que por sua
vez nasce do Motion Brief Compiler). A LLM responde com um único documento
HTML autocontido, validado estaticamente antes de qualquer render.
"""

from __future__ import annotations

import json
import re

from src.video.code_video_contracts import (
    DURATION_TOLERANCE_SEC,
    MAX_HTML_BYTES,
    CodeVideoBrief,
    HtmlValidationResult,
)

_HTML_FENCE_RE = re.compile(r"```(?:html)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
_DURATION_JS_RE = re.compile(
    r"__SCENE_DURATION__\s*=\s*([0-9]+(?:\.[0-9]+)?)"
)
_DURATION_META_RE = re.compile(
    r'<meta[^>]+name=["\']duration["\'][^>]+content=["\']([0-9]+(?:\.[0-9]+)?)["\']',
    re.IGNORECASE,
)

# Construtos que quebram determinismo, sandbox ou autocontenção.
_FORBIDDEN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"<iframe\b", re.IGNORECASE), "iframe não é permitido"),
    (
        re.compile(r"<script[^>]+\bsrc\s*=", re.IGNORECASE),
        "script externo não é permitido (GSAP é injetado pelo renderer)",
    ),
    (
        re.compile(r'<(?:link|img|source|video|audio)[^>]+\bhref\s*=\s*["\']https?:', re.IGNORECASE),
        "recurso externo via href/http não é permitido",
    ),
    (
        re.compile(r'<(?:img|source|video|audio)[^>]+\bsrc\s*=\s*["\']https?:', re.IGNORECASE),
        "recurso externo via src/http não é permitido",
    ),
    (
        re.compile(r"@import\s+(?:url\()?\s*['\"]?https?:", re.IGNORECASE),
        "@import de URL externa não é permitido",
    ),
    (
        re.compile(r"url\(\s*['\"]?https?:", re.IGNORECASE),
        "url() externa não é permitida",
    ),
    (re.compile(r"\bfetch\s*\("), "fetch() de rede não é permitido"),
    (re.compile(r"\bXMLHttpRequest\b"), "XMLHttpRequest não é permitido"),
    (re.compile(r"\bWebSocket\b"), "WebSocket não é permitido"),
    (re.compile(r"\bEventSource\b"), "EventSource não é permitido"),
    (re.compile(r"navigator\.sendBeacon"), "sendBeacon não é permitido"),
    (re.compile(r"\bimport\s*\("), "import() dinâmico não é permitido"),
    (re.compile(r"Math\.random"), "Math.random quebra determinismo"),
    (re.compile(r"Date\.now"), "Date.now quebra determinismo"),
    (re.compile(r"new\s+Date\s*\("), "new Date() quebra determinismo"),
    (re.compile(r"\bsetTimeout\s*\("), "setTimeout quebra seek determinístico"),
    (re.compile(r"\bsetInterval\s*\("), "setInterval quebra seek determinístico"),
)

_CONTRACT_HEADER = """Você é um engenheiro sênior de motion graphics investigativo (estilo Netflix/BBC).
Sua tarefa é escrever UMA cena de vídeo completa em HTML + CSS + JavaScript/GSAP, renderizada depois por Chromium headless com seek quadro a quadro.

REGRAS OBRIGATÓRIAS:
1. Responda SOMENTE com um documento HTML5 completo (<!doctype html><html>...</html>), sem markdown, sem explicações.
2. O palco tem tamanho fixo {width}x{height} pixels. Use esse tamanho exato em #stage/body; body com margin:0 e overflow:hidden.
3. O GSAP 3 JÁ ESTÁ DISPONÍVEL como global `gsap` (injetado pelo renderer). NÃO inclua <script src>, CDN, npm, fontes externas, imagens externas ou @import de URL. Use apenas CSS, SVG inline, Canvas 2D e fontes do sistema (stack: "Segoe UI", Arial, sans-serif; títulos podem usar Impact/"Arial Black"; mono: Consolas, "Courier New").
4. Crie a timeline pausada e publique no contrato:
   const tl = gsap.timeline({{ paused: true }});
   ... tweens ...
   window.__timelines = window.__timelines || {{}};
   window.__timelines["main"] = tl;
   window.__SCENE_DURATION__ = {duration};
   A duração total de tl.duration() DEVE ser exatamente {duration} segundos. Posicione todos os tweens dentro desse intervalo; não use repetições infinitas (repeat:-1).
5. A animação deve ser 100% determinística: sem Math.random, Date.now, timers, rede, áudio ou navegação.
6. Todo texto em tela deve estar em português brasileiro e vir EXATAMENTE do brief abaixo (headline/kicker/stamp/métricas/narração). Não invente números, datas, nomes ou eventos. Se o brief não trouxer um dado, não o exiba.
7. Estética: paleta investigativa escura (tinta #0D0B0A, vermelho de evidência #DC2626, papel #F2EFEF), tipografia forte, grid sutil, vinheta/grão opcional via CSS/SVG. Respeite margens seguras (~64px laterais, 44px inferior, 36px topo). Nada de timecode de debug ou selo "DESCLASSIFICADO" em reconstruções.
8. A cena deve funcionar com seek: o renderer chama tl.seek(t) para cada quadro. Não dependa de estado inicial de eventos do usuário.
9. Mantenha o HTML abaixo de 400 KB. Prefira SVG/CSS a imagens.
"""


def build_code_video_prompt(brief: CodeVideoBrief) -> str:
    """Monta o prompt estruturado (refiner) para a LLM de código."""
    header = _CONTRACT_HEADER.format(
        width=brief.width, height=brief.height, duration=f"{brief.duration_sec:.2f}"
    )
    payload = {
        "scene_id": brief.scene_id,
        "episode_code": brief.episode_code,
        "title": brief.title,
        "role": brief.role,
        "language": brief.language,
        "archetype": brief.archetype,
        "camera": {"rig": brief.camera_rig},
        "duration_sec": brief.duration_sec,
        "on_screen": {
            "kicker": brief.kicker,
            "headline": brief.headline,
            "accent": brief.accent,
            "stamp": brief.stamp,
            "source_line": brief.source_line,
        },
        "visual_style_hint": brief.visual_style_hint,
        "narration": brief.narration,
        "sound_design": brief.sound_design,
    }
    return (
        header
        + "\n=== BRIEF ESTRUTURADO DA CENA (MOTION BRIEF REFINADO) ===\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
        + "\n\n=== DIREÇÃO DE CÂMERA / COMPOSIÇÃO ===\n"
        + f"Arquétipo: {brief.archetype}; câmera: {brief.camera_rig}.\n"
        + "Traduza o arquétipo em composição, movimento e hierarquia visual claros.\n"
        + "\nGere agora o documento HTML completo da cena."
    )


def build_repair_prompt(
    brief: CodeVideoBrief, previous_html: str, errors: list[str] | tuple[str, ...]
) -> str:
    """Prompt de reparo alimentando os erros exatos do validador."""
    base = build_code_video_prompt(brief)
    error_block = "\n".join(f"- {err}" for err in errors) or "- contrato inválido"
    return (
        base
        + "\n\n=== TENTATIVA ANTERIOR REJEITADA ===\n"
        + previous_html[:20_000]
        + "\n\n=== ERROS DO VALIDADOR (CORRIJA TODOS) ===\n"
        + error_block
        + "\n\nDevolva APENAS o HTML completo corrigido."
    )


def _text_from_json_events(raw: str) -> str:
    """Extrai texto de eventos JSON-lines do `opencode run --format json`."""
    texts: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            continue
        if not isinstance(event, dict):
            continue
        text = event.get("text")
        part = event.get("part")
        if isinstance(part, dict) and isinstance(part.get("text"), str):
            text = part["text"]
        if isinstance(text, str) and text.strip():
            texts.append(text)
    if not texts:
        return ""
    # O HTML costuma estar no maior bloco de texto.
    return max(texts, key=len)


def extract_html_from_llm_output(raw: str | None) -> str:
    """Extrai um documento HTML da resposta da LLM (fence, JSON events ou cru)."""
    if not raw or not raw.strip():
        return ""

    candidate = raw
    json_text = _text_from_json_events(raw)
    if json_text and ("<html" in json_text.lower() or "<!doctype" in json_text.lower()):
        candidate = json_text

    fence = _HTML_FENCE_RE.search(candidate)
    if fence and "<html" in fence.group(1).lower():
        candidate = fence.group(1)

    lower = candidate.lower()
    start = -1
    for marker in ("<!doctype html", "<html"):
        idx = lower.find(marker)
        if idx != -1 and (start == -1 or idx < start):
            start = idx
    end = lower.rfind("</html>")
    if start != -1 and end != -1 and end > start:
        return candidate[start : end + len("</html>")].strip()
    if "<html" in lower:
        return candidate.strip()
    return candidate.strip()


def _extract_declared_duration(html: str) -> float | None:
    match = _DURATION_JS_RE.search(html) or _DURATION_META_RE.search(html)
    if not match:
        return None
    try:
        return float(match.group(1))
    except (TypeError, ValueError):
        return None


def validate_scene_html(
    html: str,
    *,
    expected_duration_sec: float,
    max_bytes: int = MAX_HTML_BYTES,
) -> HtmlValidationResult:
    """Validação estática do contrato HTML/GSAP (não executa JS)."""
    errors: list[str] = []
    warnings: list[str] = []

    if not html or not html.strip():
        return HtmlValidationResult(ok=False, errors=("HTML vazio.",))

    size = len(html.encode("utf-8"))
    if size > max_bytes:
        errors.append(f"HTML excede o tamanho máximo: {size} bytes > {max_bytes}.")

    lower = html.lower()
    if "<html" not in lower or "</html>" not in lower:
        errors.append("Documento HTML completo ausente (<html>...</html>).")

    has_timeline = "__timelines" in html and '"main"' in html and "gsap.timeline" in html
    if not has_timeline:
        errors.append(
            "Contrato de timeline ausente: defina window.__timelines['main'] = gsap.timeline(...)."
        )

    for pattern, message in _FORBIDDEN_PATTERNS:
        if pattern.search(html):
            errors.append(message)

    declared = _extract_declared_duration(html)
    if declared is None:
        errors.append("Duração declarada ausente: defina window.__SCENE_DURATION__.")
    elif abs(declared - float(expected_duration_sec)) > DURATION_TOLERANCE_SEC + 1e-6:
        errors.append(
            f"Duração declarada {declared:.2f}s difere da esperada "
            f"{expected_duration_sec:.2f}s (±{DURATION_TOLERANCE_SEC:.2f}s)."
        )

    if "repeat: -1" in html.replace(" ", "") or "repeat:-1" in html.replace(" ", ""):
        errors.append("Repetição infinita (repeat: -1) não é permitida.")

    if "<img" in lower and "data:image" not in lower:
        warnings.append("Imagem <img> sem data URI pode quebrar no render offline.")

    return HtmlValidationResult(
        ok=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        declared_duration_sec=declared,
        has_timeline=has_timeline,
    )
