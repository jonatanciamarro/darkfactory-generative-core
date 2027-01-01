"""Fatia 2 (ADR-027): chrome dos engines de motion deve ser episódio-neutro.

O brief de Chernobyl não pode renderizar texto soviético hardcoded
(Petrov/Serpukhov/mísseis/DEFCON/1983) nos templates Argon/Netflix.
Os rótulos de HUD passam a vir do contrato ``MotionChromeLabels``.
"""

from __future__ import annotations

import inspect
import re

import pytest

from src.video.motion_adapters import (
    brief_to_argon_config,
    brief_to_netflix_dto,
)
from src.video.motion_brief_compiler import compile_episode
from src.video.motion_contracts import MotionChromeLabels

_DATA_URI_RE = re.compile(r"data:[^\"')]+;base64,[A-Za-z0-9+/=]+")


def _visible_html(html: str) -> str:
    """Remove payloads base64 (fontes) antes de varrer tokens de chrome."""
    return _DATA_URI_RE.sub("", html)


FORBIDDEN_CHROME_TOKENS = (
    "PETROV",
    "SERPUKHOV",
    "MISSILE",
    "DEFCON",
    "1983",
    "OKO",
    "KGB",
    "COSMOS-1374",
    "MOLNIYA",
    "MALMSTROM",
    "MINUTEMAN",
    "ICBM",
    "SOVIET",
)


def _chernobyl_shotlist() -> dict:
    return {
        "episode_id": "EPCHROME",
        "language": "pt-BR",
        "title": "Chernobyl 1986: Teste do Reator 4",
        "topic": "Acidente nuclear de Chernobyl (1986)",
        "scenes": [
            {
                "scene": 16,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "A 1 hora, 23 minutos e 04 segundos, o experimento "
                    "comecou; as valvulas de vapor foram fechadas."
                ),
                "fonte_evidencia": "IAEA INSAG-7.",
            },
            {
                "scene": 2,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "Foi uma sequencia de decisoes, falhas de projeto e "
                    "silencios institucionais."
                ),
                "fonte_evidencia": "IAEA INSAG-7.",
            },
            {
                "scene": 29,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "A cidade vizinha de Pripyat acordou sob uma manha "
                    "normal, sem saber da radiacao."
                ),
                "fonte_evidencia": "UNSCEAR 2008.",
            },
            {
                "scene": 3,
                "role": "support",
                "asset_source": "broll_archive",
                "duracao_sec": 8,
                "narracao_ptbr": (
                    "A usina nuclear ficava no norte da Ucrania; o reator "
                    "quatro seria o palco do teste."
                ),
                "fonte_evidencia": "WNA.",
            },
        ],
    }


@pytest.fixture()
def plan():
    return compile_episode(_chernobyl_shotlist())


def test_default_chrome_labels_are_episode_neutral() -> None:
    chrome = MotionChromeLabels()
    dumped = chrome.model_dump_json().upper()
    for token in FORBIDDEN_CHROME_TOKENS:
        assert token not in dumped, f"default chrome leaks {token}"


@pytest.mark.parametrize(
    "scene_id",
    [16, 2, 29, 3],
)
def test_argon_html_for_chernobyl_brief_has_no_soviet_chrome(
    tmp_path, plan, scene_id: int
) -> None:
    from src.video.argon_documentary_motion import ArgonMotionEngine

    brief = plan.brief_for(scene_id)
    assert brief is not None
    config = brief_to_argon_config(brief)
    engine = ArgonMotionEngine(output_dir=tmp_path, broll_dir=tmp_path)
    html = engine.build_html(config)

    upper = _visible_html(html).upper()
    for token in FORBIDDEN_CHROME_TOKENS:
        assert token not in upper, f"Argon scene {scene_id} leaks {token}"
    assert brief.on_screen.headline in html


def test_argon_chrome_override_is_rendered(tmp_path, plan) -> None:
    from src.video.argon_documentary_motion import ArgonMotionEngine

    brief = plan.brief_for(16)
    assert brief is not None
    config = brief_to_argon_config(brief)
    assert config.chrome.system_label  # preenchido pelo adapter
    engine = ArgonMotionEngine(output_dir=tmp_path, broll_dir=tmp_path)
    html = engine.build_html(config)
    assert "EPCHROME" in html


def test_netflix_osint_dto_chrome_is_clean_and_frame_renders(plan) -> None:
    from src.video.netflix_investigative_motion import (
        render_netflix_osint_desktop_scene,
    )

    brief = plan.brief_for(29)
    assert brief is not None
    dto = brief_to_netflix_dto(brief)
    dumped = dto.model_dump_json().upper()
    for token in FORBIDDEN_CHROME_TOKENS:
        assert token not in dumped, f"Netflix DTO leaks {token}"

    frame = render_netflix_osint_desktop_scene(dto, progress=1.0)
    assert frame is not None
    assert frame.shape[0] == dto.resolution[1]
    assert frame.shape[1] == dto.resolution[0]


def test_netflix_osint_renderer_source_has_no_hardcoded_soviet_chrome() -> None:
    from src.video import netflix_investigative_motion as netflix

    source = inspect.getsource(netflix.render_netflix_osint_desktop_scene).upper()
    for token in (
        "SERPUKHOV",
        "PETROV",
        "MISSILE",
        "DEFCON",
        "OKO",
        "KGB",
        "MINUTEMAN",
        "MOSCOW SECTOR",
    ):
        assert token not in source, f"OSINT renderer still hardcodes {token}"
