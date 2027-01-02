"""Prompt refiner, LLM output extraction and HTML contract validation (IMP-0037)."""

from __future__ import annotations

import pytest

from src.video.code_video_contracts import (
    AspectRatio,
    CodeVideoBrief,
    VideoProfile,
)
from src.video.code_video_prompt import (
    build_code_video_prompt,
    build_repair_prompt,
    extract_html_from_llm_output,
    validate_scene_html,
)


def _brief(**overrides: object) -> CodeVideoBrief:
    base = dict(
        scene_id=3,
        episode_slug="ep001",
        title="Chernobyl",
        role="explainer",
        narration="O teste de rotina caiu para trinta megawatts.",
        requested_duration_sec=15.0,
        duration_sec=15.0,
        width=1280,
        height=720,
        fps=24,
        profile=VideoProfile.DRAFT,
        aspect_ratio=AspectRatio.WIDESCREEN,
        archetype="isometric_blueprint",
        camera_rig="slow_push_in",
        headline="QUEDA DE POTENCIA",
        kicker="REATOR 4 // 01:23",
        refined_prompt="",
    )
    base.update(overrides)
    return CodeVideoBrief(**base)  # type: ignore[arg-type]


MINIMAL_HTML = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>cena</title></head>
<body style="margin:0;background:#0D0B0A">
<div id="stage" style="width:1280px;height:720px"></div>
<script>
window.__SCENE_DURATION__ = 15.0;
window.__timelines = window.__timelines || {};
const tl = gsap.timeline({paused:true});
tl.to("#stage", {opacity: 1, duration: 1});
window.__timelines["main"] = tl;
</script>
</body></html>"""


def test_build_prompt_contains_brief_and_contract() -> None:
    prompt = build_code_video_prompt(_brief())
    assert "isometric_blueprint" in prompt
    assert "QUEDA DE POTENCIA" in prompt
    assert "1280" in prompt and "720" in prompt
    assert "15.0" in prompt
    assert "__timelines" in prompt
    assert "pt-BR" in prompt
    # O prompt carrega a narracao para o codigo nao inventar copy.
    assert "trinta megawatts" in prompt


def test_build_repair_prompt_lists_errors() -> None:
    repair = build_repair_prompt(_brief(), "<html>ruim</html>", ["sem timeline", "duracao"])
    assert "sem timeline" in repair
    assert "duracao" in repair
    assert "<html>ruim</html>" in repair


def test_extract_html_from_markdown_fence() -> None:
    raw = "Aqui esta:\n```html\n<!doctype html><html></html>\n```\n"
    assert extract_html_from_llm_output(raw).startswith("<!doctype html>")


def test_extract_html_from_json_events() -> None:
    import json

    event = {"type": "message", "part": {"text": "<!doctype html><html>x</html>"}}
    raw = json.dumps(event, ensure_ascii=False)
    assert "<html>x</html>" in extract_html_from_llm_output(raw)


def test_extract_html_returns_empty_for_none() -> None:
    assert extract_html_from_llm_output(None) == ""
    assert extract_html_from_llm_output("   ") == ""


def test_validate_accepts_minimal_contract() -> None:
    result = validate_scene_html(MINIMAL_HTML, expected_duration_sec=15.0)
    assert result.ok, result.errors
    assert result.has_timeline
    assert result.declared_duration_sec == pytest.approx(15.0)


@pytest.mark.parametrize(
    "bad_fragment",
    [
        '<script src="https://cdn.example/x.js"></script>',
        "<script>fetch('https://evil.example')</script>",
        "<script>const ws = new WebSocket('wss://x')</script>",
        "<iframe src='https://x'></iframe>",
        "<script>Math.random()</script>",
        "<script>setTimeout(() => {}, 10)</script>",
        "<script>const d = Date.now()</script>",
        "<style>@import url('https://fonts.example/x.css');</style>",
    ],
)
def test_validate_rejects_forbidden_constructs(bad_fragment: str) -> None:
    html = MINIMAL_HTML.replace("</body>", f"{bad_fragment}</body>")
    result = validate_scene_html(html, expected_duration_sec=15.0)
    assert not result.ok
    assert result.errors


def test_validate_rejects_missing_timeline() -> None:
    html = MINIMAL_HTML.replace("window.__timelines", "window.__other")
    result = validate_scene_html(html, expected_duration_sec=15.0)
    assert not result.ok
    assert any("timeline" in e.lower() for e in result.errors)


def test_validate_rejects_duration_mismatch() -> None:
    html = MINIMAL_HTML.replace("15.0", "9.0")
    result = validate_scene_html(html, expected_duration_sec=15.0)
    assert not result.ok
    assert any("dura" in e.lower() for e in result.errors)


def test_validate_rejects_oversize_html() -> None:
    result = validate_scene_html(
        MINIMAL_HTML + "<!-- " + "x" * 500 + " -->",
        expected_duration_sec=15.0,
        max_bytes=200,
    )
    assert not result.ok
    assert any("tamanho" in e.lower() or "bytes" in e.lower() for e in result.errors)


def test_validate_rejects_non_document() -> None:
    result = validate_scene_html("apenas texto sem html", expected_duration_sec=15.0)
    assert not result.ok
