"""IMP-0036 / ADR-028 Fatia 1 — documentation contract for AI agents.

The DarkFactory agent guide (``docs/AI_AGENT_GUIDE.md``) and ADR-028 are part
of the product surface: autonomous agents read them before touching code.
These tests keep them present, structured and truthful to the repository:

- required operational sections exist;
- every repository path cited as inline code actually exists on disk;
- the ADR records the accepted decision, the four slices and the security
  fail-closed rule (``allow_mutations``).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "AI_AGENT_GUIDE.md"
ADR = ROOT / "docs" / "adr" / "ADR-028-agent-native-surface.md"

_PATH_RE = re.compile(
    r"`((?:src|scripts|docs|\.agents|\.opencode|\.claude|\.codex|\.github)/"
    r"[A-Za-z0-9_./-]+)`"
)


def _guide_text() -> str:
    assert GUIDE.is_file(), "docs/AI_AGENT_GUIDE.md must exist"
    return GUIDE.read_text(encoding="utf-8")


def test_guide_boot_order_and_canonical_sources():
    text = _guide_text()
    lower = text.lower()

    assert "leitura obrigatória" in lower or "leitura obrigatoria" in lower
    for needle in [
        "state.md",
        "AGENTS.md",
        "docs/AI_AGENT_GUIDE.md",
        "docs/adr/ADR-028-agent-native-surface.md",
        ".agents/workflows/corp-pipeline.md",
        "corporate-engineer",
    ]:
        assert needle in text


def test_guide_documents_real_repository_surface():
    text = _guide_text()

    for needle in [
        "run_pilot_pipeline.py",
        "src/mcp/google_flow_server.py",
        "src/agent_surface/contracts.py",
        "run_dashboard.bat",
        "src/dashboard/app.py",
        ".agents/hooks.json",
        "flow_audit_inventory",
        "flow_generate_scene",
    ]:
        assert needle in text


def test_guide_documents_agent_surface_contracts_and_security():
    text = _guide_text()
    lower = text.lower()

    for needle in ["ToolSpec", "ToolResult", "ToolError", "ToolCatalog"]:
        assert needle in text

    for needle in [
        "allow_mutations",
        "zero_quota",
        "SideEffect",
        "ToolErrorCode",
        "ToolSpec.from_model",
        "tool_ok",
        "tool_error",
    ]:
        assert needle in text

    assert "dry-run" in lower or "--dry-run" in lower
    assert "secret" in lower


def test_guide_requires_operational_sections():
    text = _guide_text().lower()
    for section in [
        "inventário",
        "cadeia de conexão",
        "playbooks",
        "definition of done",
        "armadilhas",
        "glossário",
        "fase 0",
        "gate 1",
        "gate 2",
    ]:
        assert section in text, f"missing guide section: {section}"


def test_guide_does_not_cite_nonexistent_repo_paths():
    text = _guide_text()
    cited = sorted(set(_PATH_RE.findall(text)))
    assert cited, "guide must cite real repository paths"

    missing = [path for path in cited if not (ROOT / path).exists()]
    assert missing == [], f"guide cites paths that do not exist: {missing}"


def test_adr_028_records_accepted_decision():
    assert ADR.is_file(), "ADR-028 must exist"
    text = ADR.read_text(encoding="utf-8")

    assert text.startswith("# ADR-028")
    assert "Accepted" in text
    for needle in [
        "IMP-0036",
        "docs/AI_AGENT_GUIDE.md",
        "src/agent_surface/contracts.py",
        "Fatia 1",
        "Fatia 2",
        "Fatia 3",
        "Fatia 4",
        "allow_mutations",
        "ToolSpec",
        "google_flow_server.py",
    ]:
        assert needle in text


def test_adr_028_records_consequences_and_rollback():
    text = ADR.read_text(encoding="utf-8").lower()
    for section in ["consequências", "rollback", "segurança", "fatiamento"]:
        assert section in text, f"ADR-028 missing section: {section}"
