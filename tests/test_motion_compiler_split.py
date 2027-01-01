"""Caracterização do split IMP-0025 do Motion Brief Compiler (ADR-027).

O compiler monolítico (~1285 linhas) foi dividido em ``motion_extraction``
(normalização + léxico/gazetteer + extratores) e ``motion_prompt_views``
(prompt sheet + vista T2V), mantendo ``motion_brief_compiler`` como
fachada/orquestrador. Estes testes pinam:

1. a identidade dos objetos re-exportados pela fachada (mesma função,
   não cópia);
2. os hashes golden do EP001 (plano JSON + prompt sheet) gerados antes
   do split — qualquer divergência de comportamento quebra aqui.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.video import motion_brief_compiler as facade
from src.video import motion_extraction as extraction
from src.video import motion_prompt_views as prompt_views
from src.video.motion_brief_compiler import compile_shotlist_file, render_plan_markdown

REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_SHOTLIST = REPO_ROOT / "data" / "scripts" / "ep001_chernobyl_ptbr_shotlist.json"

# Hashes SHA-256 (strings em memória, \n) do EP001 pré-split.
GOLDEN_PLAN_JSON_SHA256 = (
    "c8a1aa036bb3dbf442f0873f7e734852660061057fa9865a1df89dccc872d335"
)
GOLDEN_PROMPTS_MD_SHA256 = (
    "4e8a24cd513219aeec7240330435dc995c7848ee14ea53f6e8d2d5b22cc29d3c"
)


def test_facade_reexports_extraction_objects() -> None:
    assert facade.normalize_scene_id is extraction.normalize_scene_id
    assert facade.normalize_duration is extraction.normalize_duration
    assert facade.episode_code is extraction.episode_code
    assert facade.episode_file_stem is extraction.episode_file_stem
    assert facade.TERM_LEXICON is extraction.TERM_LEXICON
    assert facade.HEADLINE_MAX_CHARS == extraction.HEADLINE_MAX_CHARS == 64


def test_facade_reexports_prompt_view_objects() -> None:
    assert facade.render_motion_prompt is prompt_views.render_motion_prompt
    assert facade.render_plan_markdown is prompt_views.render_plan_markdown


def test_facade_all_covers_public_api() -> None:
    expected = {
        "COMPILER_VERSION",
        "compile_episode",
        "compile_shotlist_file",
        "episode_file_stem",
        "normalize_duration",
        "normalize_scene_id",
        "render_motion_prompt",
        "render_plan_markdown",
        "write_plan_outputs",
    }
    assert expected.issubset(set(facade.__all__))


@pytest.mark.skipif(
    not REAL_SHOTLIST.is_file(), reason="shotlist real do EP001 não encontrado"
)
def test_ep001_golden_hashes_unchanged_after_split() -> None:
    # Enriquecimento desligado explicitamente: este golden prova o caminho
    # determinístico do split. O Degrau 2 (LLM) é por padrão no pipeline/CLI,
    # mas depende do modelo e não é estável para hash.
    plan = compile_shotlist_file(str(REAL_SHOTLIST), enrich_weak_headlines=False)

    assert plan.scene_count == 60
    assert plan.total_duration_sec == 900.0

    plan_json = plan.model_dump_json(indent=2)
    assert (
        hashlib.sha256(plan_json.encode("utf-8")).hexdigest() == GOLDEN_PLAN_JSON_SHA256
    )

    prompts_md = render_plan_markdown(plan)
    assert (
        hashlib.sha256(prompts_md.encode("utf-8")).hexdigest()
        == GOLDEN_PROMPTS_MD_SHA256
    )
