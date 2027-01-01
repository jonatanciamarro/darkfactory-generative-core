"""ADR-027 Fatia 4: enriquecimento LLM opcional de headlines fracas.

O compiler determinístico marca headlines com <2 palavras de conteúdo
com ``weak_headline:revisar_ou_enriquecer_llm`` (ex.: cena 22 do EP001,
headline ``"VAPOR"``). Esta fatia permite enriquecer **só essas** via
LLM do OpenCode (sem cota externa), com validação anti-alucinação e
fallback determinístico: candidato inválido ou LLM indisponível mantém
a headline original e o warning.

Nenhum teste aqui chama rede/LLM real: o callable do LLM é injetado.
"""

from __future__ import annotations

import json

import pytest

from src.video.motion_brief_compiler import compile_episode
from src.video.motion_headline_enrichment import (
    WEAK_HEADLINE_WARNING,
    build_headline_prompt,
    enrich_plan_with_opencode,
    enrich_weak_headlines,
    extract_candidate_text,
    make_opencode_llm_call,
    resolve_opencode_binary,
)

GOOD_CANDIDATE = '"Vapor procurou saida do reator"'


def _shotlist() -> dict:
    return {
        "episode_id": "EPENRICH",
        "language": "pt-BR",
        "title": "Chernobyl 1986: Teste do Reator 4",
        "topic": "Acidente nuclear de Chernobyl (1986)",
        "scenes": [
            {
                "scene": 22,
                "role": "hero",
                "asset_source": "ai",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "O combustivel superaqueceu. Os canais de pressao "
                    "romperam. O vapor e a energia acumulada procuraram "
                    "saida em um reator que ja nao conseguia conte-los."
                ),
                "fonte_evidencia": "IAEA INSAG-7.",
            },
            {
                "scene": 16,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "A 1 hora, 23 minutos e 04 segundos, o experimento "
                    "comecou. As valvulas de vapor para as turbinas foram "
                    "fechadas, exatamente como previsto no roteiro."
                ),
                "fonte_evidencia": "IAEA INSAG-7.",
            },
        ],
    }


@pytest.fixture()
def plan():
    compiled = compile_episode(_shotlist())
    weak = [b for b in compiled.briefs if WEAK_HEADLINE_WARNING in b.warnings]
    assert len(weak) == 1 and weak[0].scene_id == 22
    assert weak[0].on_screen.headline == "VAPOR"
    return compiled


def _brief(plan, scene_id: int):
    brief = plan.brief_for(scene_id)
    assert brief is not None
    return brief


def test_enrich_replaces_weak_headline_and_clears_warning(plan) -> None:
    brief22 = _brief(plan, 22)
    strong_before = _brief(plan, 16).model_dump_json()
    accent_before = brief22.on_screen.accent
    other_warnings_before = [w for w in brief22.warnings if w != WEAK_HEADLINE_WARNING]

    calls: list[str] = []

    def fake_llm(prompt: str) -> str:
        calls.append(prompt)
        return GOOD_CANDIDATE

    enriched = enrich_weak_headlines(plan, fake_llm)

    assert enriched == 1
    assert len(calls) == 1  # LLM chamado só para o brief fraco
    assert brief22.on_screen.headline == "Vapor procurou saida do reator"
    assert WEAK_HEADLINE_WARNING not in brief22.warnings
    assert [w for w in brief22.warnings if w != WEAK_HEADLINE_WARNING] == (
        other_warnings_before
    )
    assert any(s.startswith("headline_enriched") for s in brief22.signals)
    assert brief22.on_screen.accent == accent_before
    # Brief forte intacto byte a byte.
    assert _brief(plan, 16).model_dump_json() == strong_before


@pytest.mark.parametrize(
    "reply",
    [
        "",  # vazio
        "   \n  ",  # só whitespace
        "VAPOR",  # igual à atual (sem ganho)
        "X" * 80,  # longo demais (> HEADLINE_MAX_CHARS)
        "Vapor atingiu 500 graus no nucleo",  # número inventado (500)
        "Serpukhov vapor sem controle algum",  # token proibido de template
        "Explosao cosmica destruiu a cidade inteira",  # sem overlap lexical
    ],
)
def test_enrich_rejects_invalid_candidates(plan, reply: str) -> None:
    enriched = enrich_weak_headlines(plan, lambda prompt: reply)
    brief22 = _brief(plan, 22)
    assert enriched == 0
    assert brief22.on_screen.headline == "VAPOR"
    assert WEAK_HEADLINE_WARNING in brief22.warnings
    assert not any(s.startswith("headline_enriched") for s in brief22.signals)


def test_enrich_llm_exception_keeps_original(plan) -> None:
    def boom(prompt: str) -> str:
        raise RuntimeError("provider unavailable")

    assert enrich_weak_headlines(plan, boom) == 0
    assert _brief(plan, 22).on_screen.headline == "VAPOR"
    assert WEAK_HEADLINE_WARNING in _brief(plan, 22).warnings


def test_enrich_without_llm_call_is_noop(plan) -> None:
    before = plan.model_dump_json()
    assert enrich_weak_headlines(plan, None) == 0
    assert plan.model_dump_json() == before


def test_prompt_contains_narration_headline_and_constraints(plan) -> None:
    prompt = build_headline_prompt(_brief(plan, 22))
    assert "canais de pressao" in prompt
    assert "VAPOR" in prompt
    assert "64" in prompt


def test_extract_candidate_text_plain_and_json_lines() -> None:
    noisy = "Claro! Aqui esta a sugestao:\nVapor procurou saida do reator\n"
    assert extract_candidate_text(noisy) == "Vapor procurou saida do reator"

    json_line = json.dumps(
        {
            "type": "text",
            "part": {"type": "text", "text": "Vapor procurou saida do reator"},
        }
    )
    assert extract_candidate_text(json_line) == "Vapor procurou saida do reator"


def test_resolve_opencode_binary_env_override(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = tmp_path / "does-not-exist"
    monkeypatch.setenv("OPENCODE_BIN", str(missing))
    assert resolve_opencode_binary() is None

    fake = tmp_path / "opencode-cli.exe"
    fake.write_text("", encoding="utf-8")
    monkeypatch.setenv("OPENCODE_BIN", str(fake))
    assert resolve_opencode_binary() == fake


def test_make_opencode_llm_call_unavailable_without_binary(
    tmp_path, monkeypatch: pytest.MonkeyPatch, plan
) -> None:
    monkeypatch.setenv("OPENCODE_BIN", str(tmp_path / "missing"))
    monkeypatch.setenv("PATH", "")
    assert make_opencode_llm_call() is None
    before = plan.model_dump_json()
    assert enrich_plan_with_opencode(plan) == 0
    assert plan.model_dump_json() == before


def test_cli_enriches_by_default_and_can_be_disabled(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.video import motion_brief_compiler as facade
    from src.video import motion_headline_enrichment as enrichment

    shotlist_path = tmp_path / "ep999_shotlist.json"
    shotlist_path.write_text(
        json.dumps(_shotlist(), ensure_ascii=False), encoding="utf-8"
    )
    out_dir = tmp_path / "out"

    seen: dict[str, int] = {"calls": 0}

    def fake_enrich(plan_arg) -> int:
        seen["calls"] += 1
        return enrichment.enrich_weak_headlines(
            plan_arg, lambda prompt: GOOD_CANDIDATE
        )

    monkeypatch.setattr(enrichment, "enrich_plan_with_opencode", fake_enrich)

    # Padrão: enriquecimento ligado (seguro; no-op quando CLI ausente).
    assert facade.main([str(shotlist_path), "--out-dir", str(out_dir)]) == 0
    assert seen["calls"] == 1
    written = json.loads(
        (out_dir / "ep999_motion_plan.json").read_text(encoding="utf-8")
    )
    brief22 = next(b for b in written["briefs"] if b["scene_id"] == 22)
    assert brief22["on_screen"]["headline"] == "Vapor procurou saida do reator"
    assert WEAK_HEADLINE_WARNING not in brief22["warnings"]

    # Opt-out explícito: não chama o enriquecimento.
    seen["calls"] = 0
    out_dir2 = tmp_path / "out2"
    assert (
        facade.main(
            [
                str(shotlist_path),
                "--out-dir",
                str(out_dir2),
                "--no-enrich-weak-headlines",
            ]
        )
        == 0
    )
    assert seen["calls"] == 0
    written2 = json.loads(
        (out_dir2 / "ep999_motion_plan.json").read_text(encoding="utf-8")
    )
    brief22b = next(b for b in written2["briefs"] if b["scene_id"] == 22)
    assert brief22b["on_screen"]["headline"] == "VAPOR"
    assert WEAK_HEADLINE_WARNING in brief22b["warnings"]
