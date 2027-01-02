"""Metadados canônicos da esteira DarkFactory para a CLI de domínio.

As listas aqui são o catálogo agent-native de steps/fases. O teste
``test_step_and_phase_catalogs_match_legacy_parser`` garante (via AST) que
elas permaneçam idênticas às choices do argparse legado em
``run_pilot_pipeline.py``.
"""

from __future__ import annotations

STEP_CHOICES: tuple[str, ...] = (
    "auth",
    "direct",
    "research",
    "flow",
    "tts",
    "tts-local",
    "master",
    "sound",
    "motion",
    "video",
    "editorial-qa",
    "shorts",
    "qc",
    "boost",
    "publish",
    "all",
    "all-local",
)

PHASE_CHOICES: tuple[str, ...] = (
    "auth",
    "research",
    "script",
    "visual",
    "audio",
    "video",
    "render",
    "assembly",
    "all",
)
