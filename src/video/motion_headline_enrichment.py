"""DarkFactory — Enriquecimento LLM de headlines fracas (ADR-027, Fatia 4).

Degrau 2 da escada de agência: o compiler determinístico (Degrau 0/1)
marca headlines com menos de 2 palavras de conteúdo com o warning
``weak_headline:revisar_ou_enriquecer_llm``. Este módulo permite trocá-las
por sugestões geradas pelo **LLM do OpenCode já configurado no ambiente**
(``opencode run``), sem cota externa paga e **somente mediante opt-in
explícito** (``--enrich-weak-headlines`` ou chamada programática).

Todo candidato passa por validação anti-alucinação antes de tocar o plano:

* tamanho entre 8 e ``HEADLINE_MAX_CHARS`` e uma única linha;
* não pode repetir a headline atual;
* sem tokens de chrome de outros episódios (Petrov/Serpukhov/DEFCON/...);
* nenhum número que não apareça na narração/fonte da cena;
* pelo menos uma palavra de conteúdo presente na narração (anti-deriva
  de tópico).

Falha do LLM, binário ausente ou candidato inválido ⇒ mantém a headline
original e o warning (fallback determinístico). O callable do LLM é
injetável para testes sem rede.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from src.video.motion_contracts import EpisodeMotionPlan, SceneMotionBrief
from src.video.motion_extraction import _STOPWORDS, HEADLINE_MAX_CHARS, _fold

logger = logging.getLogger("DarkFactory.MotionHeadlineEnrichment")

WEAK_HEADLINE_WARNING = "weak_headline:revisar_ou_enriquecer_llm"
ENRICHED_SIGNAL = "headline_enriched:opencode_llm"

_MIN_HEADLINE_CHARS = 8
_DEFAULT_TIMEOUT_SEC = 180

_FORBIDDEN_TOKENS = (
    "PETROV",
    "SERPUKHOV",
    "MISSILE",
    "MISSEIS",
    "MISSIL",
    "DEFCON",
    "OKO",
    "KGB",
    "COSMOS-1374",
    "MOLNIYA",
    "MALMSTROM",
    "MINUTEMAN",
    "ICBM",
    "SOVIET",
)

LlmCall = Callable[[str], "str | None"]


def build_headline_prompt(brief: SceneMotionBrief) -> str:
    """Prompt determinístico de enriquecimento para um brief fraco."""
    current = brief.on_screen.headline.strip()
    return (
        "Voce e um editor de headlines de documentarios investigativos "
        "em portugues brasileiro.\n"
        "Escreva UMA headline curta de tela para a cena abaixo, usando "
        "SOMENTE informacoes da narracao. Retorne SOMENTE a headline, "
        "sem aspas, sem explicacao, com no maximo "
        f"{HEADLINE_MAX_CHARS} caracteres.\n"
        "Nao invente numeros, datas, nomes ou eventos que nao estejam "
        "na narracao.\n\n"
        f"Narracao da cena: {brief.narration.strip()}\n"
        f"Headline atual (fraca, nao repita): {current}\n"
        f"Kicker: {brief.on_screen.kicker.strip()}\n"
        f"Fonte: {brief.on_screen.source_line.strip()}"
    )


def extract_candidate_text(raw: str | None) -> str:
    """Extrai o texto da headline de uma resposta bruta do LLM.

    Aceita texto puro (última linha não-vazia) e saída ``--format json``
    do ``opencode run`` (eventos JSON com campo de texto).
    """
    if not raw:
        return ""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    json_texts: list[str] = []
    for line in lines:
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
            json_texts.append(text.strip())
    if json_texts:
        return json_texts[-1]
    return lines[-1] if lines else ""


def _digit_set(text: str) -> set[str]:
    return {re.sub(r"\D", "", num) for num in re.findall(r"\d+(?:[.,]\d+)?", text)}


def validate_candidate(candidate: str, brief: SceneMotionBrief) -> str | None:
    """Valida o candidato e devolve a headline limpa, ou ``None``."""
    text = re.sub(r"\s+", " ", candidate.strip()).strip(" \t\r\n\"'`“”")
    if not (_MIN_HEADLINE_CHARS <= len(text) <= HEADLINE_MAX_CHARS):
        return None

    folded = _fold(text)
    if folded == _fold(brief.on_screen.headline):
        return None
    if any(token in folded for token in _FORBIDDEN_TOKENS):
        return None

    allowed_digits = _digit_set(f"{brief.narration} {brief.on_screen.source_line}")
    if _digit_set(text) - allowed_digits:
        return None

    narration_words = set(re.findall(r"[A-Z]+", _fold(brief.narration)))
    content_words = [
        word
        for word in re.findall(r"[A-Z]+", folded)
        if len(word) >= 4 and word not in _STOPWORDS
    ]
    if not content_words or not any(w in narration_words for w in content_words):
        return None

    return text


def enrich_weak_headlines(plan: EpisodeMotionPlan, llm_call: LlmCall | None) -> int:
    """Enriquece in-place apenas os briefs com headline fraca sinalizada.

    Retorna quantas headlines foram efetivamente trocadas. Com
    ``llm_call=None`` (ou em qualquer falha/candidato inválido) o plano
    permanece intacto — fallback determinístico.
    """
    if llm_call is None:
        return 0

    enriched = 0
    for brief in plan.briefs:
        if WEAK_HEADLINE_WARNING not in brief.warnings:
            continue
        try:
            raw = llm_call(build_headline_prompt(brief))
        except Exception as exc:  # noqa: BLE001 — LLM é fronteira externa: nunca derruba o plano
            logger.debug("Enriquecimento falhou na cena %s: %s", brief.scene_id, exc)
            continue
        candidate = validate_candidate(extract_candidate_text(raw), brief)
        if candidate is None:
            continue
        brief.on_screen.headline = candidate
        brief.warnings = [w for w in brief.warnings if w != WEAK_HEADLINE_WARNING]
        if ENRICHED_SIGNAL not in brief.signals:
            brief.signals.append(ENRICHED_SIGNAL)
        enriched += 1
    return enriched


def resolve_opencode_binary() -> Path | None:
    """Localiza o CLI do OpenCode (env > PATH > instalação desktop)."""
    override = os.environ.get("OPENCODE_BIN", "").strip()
    if override:
        candidate = Path(override).expanduser()
        return candidate if candidate.is_file() else None

    for name in ("opencode", "opencode-cli"):
        found = shutil.which(name)
        if found:
            return Path(found)

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        desktop = (
            Path(local_app_data)
            / "Programs"
            / "ai.opencode.desktop"
            / "opencode-cli.exe"
        )
        if desktop.is_file():
            return desktop
    return None


def make_opencode_llm_call(
    *,
    binary: Path | None = None,
    model: str | None = None,
    timeout_sec: int = _DEFAULT_TIMEOUT_SEC,
) -> LlmCall | None:
    """Cria o callable ``opencode run`` ou ``None`` se o CLI não existe."""
    executable = binary or resolve_opencode_binary()
    if executable is None:
        return None

    resolved_model = model or os.environ.get("OPENCODE_MODEL", "").strip() or None

    def _call(prompt: str) -> str | None:
        command = [str(executable), "run"]
        if resolved_model:
            command += ["--model", resolved_model]
        command += ["--format", "json", "--auto", prompt]
        try:
            proc = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.debug("opencode run falhou: %s", exc)
            return None
        if proc.returncode != 0:
            logger.debug(
                "opencode run exit=%s: %s",
                proc.returncode,
                (proc.stderr or "").strip()[-300:],
            )
            return None
        return proc.stdout

    return _call


def enrich_plan_with_opencode(
    plan: EpisodeMotionPlan, *, llm_call: LlmCall | None = None
) -> int:
    """Enriquece o plano via OpenCode local; 0 se o CLI estiver ausente."""
    call = llm_call if llm_call is not None else make_opencode_llm_call()
    if call is None:
        return 0
    return enrich_weak_headlines(plan, call)


def main(argv: list[str] | None = None) -> int:
    """CLI: compila um shotlist e enriquece headlines fracas via OpenCode."""
    parser = argparse.ArgumentParser(
        description=(
            "DarkFactory Motion Headline Enrichment "
            "(shotlist -> plano com headlines fracas enriquecidas via OpenCode LLM)."
        )
    )
    parser.add_argument("shotlist", help="Caminho do shotlist JSON.")
    parser.add_argument(
        "--out-dir",
        default="data/processed/motion",
        help="Diretório de saída do plano JSON + prompt sheet.",
    )
    parser.add_argument(
        "--profile",
        default="zero_quota",
        choices=["zero_quota", "hybrid_premium"],
    )
    args = parser.parse_args(argv)

    from src.video.motion_brief_compiler import (
        compile_shotlist_file,
        episode_file_stem,
        write_plan_outputs,
    )

    plan = compile_shotlist_file(args.shotlist, profile=args.profile)
    weak_before = sum(1 for b in plan.briefs if WEAK_HEADLINE_WARNING in b.warnings)
    enriched = enrich_plan_with_opencode(plan)
    stem = episode_file_stem(args.shotlist, plan)
    json_path, md_path = write_plan_outputs(plan, args.out_dir, stem=stem)
    print(f"[motion-enrich] headlines fracas: {weak_before} | enriquecidas: {enriched}")
    print(f"[motion-enrich] JSON: {json_path}")
    print(f"[motion-enrich] MD:   {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
