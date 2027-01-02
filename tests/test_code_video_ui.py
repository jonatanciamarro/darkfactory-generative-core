"""Contratos estáticos da aba Code Video no Dashboard (IMP-0037)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "src" / "dashboard" / "static" / "index.html"
JS = ROOT / "src" / "dashboard" / "static" / "js" / "code_video.js"
CSS = ROOT / "src" / "dashboard" / "static" / "css" / "cinema_dash.css"


def test_index_wires_code_video_tab_section_and_script() -> None:
    html = INDEX.read_text(encoding="utf-8")
    assert 'data-tab="codevideo"' in html
    assert 'id="tab-codevideo"' in html
    assert "/static/js/code_video.js" in html
    assert "cv-generate" in html
    assert "cv-player" in html


def test_code_video_js_uses_contract_endpoints() -> None:
    js = JS.read_text(encoding="utf-8")
    assert '"/api/v1/code-video"' in js
    assert "`${API}/scripts`" in js
    assert "`${API}/generate`" in js
    assert "`${API}/jobs/${jobId}`" in js
    assert "artifact_url" in js


def test_css_has_code_video_styles() -> None:
    css = CSS.read_text(encoding="utf-8")
    assert "#tab-codevideo" in css
    assert ".cv-btn-primary" in css
