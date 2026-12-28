"""Contract tests for the GitHub Actions CI workflow (IMP-0016 Block B / ADR-023).

These tests pin the agreed CI design: fast quality gates on ubuntu-latest with
Python 3.12, read-only permissions, and a diff-based ratchet for ruff/mypy while
the full-repo baseline stays advisory.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_PATH = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"
DEV_REQUIREMENTS = PROJECT_ROOT / "requirements-dev.txt"
GITIGNORE_PATH = PROJECT_ROOT / ".gitignore"
INTEGRATION_TEST = PROJECT_ROOT / "tests" / "test_corporate_engineer_integration.py"


@pytest.fixture(scope="module")
def workflow_text() -> str:
    assert WORKFLOW_PATH.is_file(), f"Missing CI workflow: {WORKFLOW_PATH}"
    return WORKFLOW_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def workflow(workflow_text: str) -> dict[str, Any]:
    data = yaml.safe_load(workflow_text)
    assert isinstance(data, dict), "ci.yml must parse as a YAML mapping"
    return data


def _triggers(workflow: dict[str, Any]) -> Any:
    # PyYAML (YAML 1.1) parses the bare `on:` key as boolean True.
    raw: dict[Any, Any] = workflow
    return raw["on"] if "on" in raw else raw.get(True)


def test_workflow_exists_and_parses(workflow: dict[str, Any]) -> None:
    assert workflow, "ci.yml must not be empty"


def test_triggers_push_main_and_pull_request(workflow: dict[str, Any]) -> None:
    triggers = _triggers(workflow)
    assert isinstance(triggers, dict), f"Expected mapping triggers, got: {triggers!r}"
    assert "pull_request" in triggers
    assert "push" in triggers
    push = triggers["push"]
    branches = push.get("branches", []) if isinstance(push, dict) else []
    assert "main" in branches, "push trigger must be scoped to main"
    assert "pull_request_target" not in triggers, (
        "Never use pull_request_target: fork code would run with a write token"
    )


def test_permissions_are_read_only(workflow: dict[str, Any]) -> None:
    assert workflow.get("permissions") == {"contents": "read"}


def test_concurrency_and_timeout(workflow: dict[str, Any]) -> None:
    concurrency = workflow.get("concurrency")
    assert isinstance(concurrency, dict)
    assert concurrency.get("cancel-in-progress") is True
    jobs = workflow.get("jobs") or {}
    quality = jobs.get("quality")
    assert isinstance(quality, dict), "Expected a 'quality' job"
    assert quality.get("timeout-minutes") == 20


def test_runner_and_python_version(workflow: dict[str, Any]) -> None:
    quality = (workflow.get("jobs") or {}).get("quality") or {}
    assert quality.get("runs-on") == "ubuntu-latest"
    steps = quality.get("steps") or []
    setup = [
        s
        for s in steps
        if isinstance(s, dict) and "setup-python" in str(s.get("uses", ""))
    ]
    assert setup, "Expected an actions/setup-python step"
    with_block = setup[0].get("with") or {}
    assert str(with_block.get("python-version")) == "3.12"


def test_install_excludes_local_editable_line(workflow_text: str) -> None:
    # requirements.txt carries `-e "../corporate engineer"`, which does not exist
    # on the runner; the workflow must filter it instead of installing blindly.
    assert "pip install -r requirements.txt" not in workflow_text, (
        "Must not install requirements.txt verbatim (local editable path breaks CI)"
    )
    assert "requirements-dev.txt" in workflow_text
    assert "grep -v" in workflow_text or "filter" in workflow_text.lower()


def test_blocking_gates_present(workflow_text: str) -> None:
    assert "secret_scanner.py" in workflow_text, "Secret scan must be a blocking gate"
    assert (
        'pytest -m "not slow"' in workflow_text
        or "pytest -m 'not slow'" in workflow_text
    )
    assert "git diff" in workflow_text, "ruff/mypy must ratchet the changed files"
    assert "ruff" in workflow_text and "mypy" in workflow_text


def test_full_repo_scan_is_advisory(workflow: dict[str, Any]) -> None:
    steps = ((workflow.get("jobs") or {}).get("quality") or {}).get("steps") or []
    advisory = [
        s for s in steps if isinstance(s, dict) and s.get("continue-on-error") is True
    ]
    assert advisory, (
        "Full-repo ruff/mypy baseline must run as advisory (continue-on-error)"
    )


def test_requirements_dev_pins_quality_tools() -> None:
    assert DEV_REQUIREMENTS.is_file(), f"Missing {DEV_REQUIREMENTS}"
    content = DEV_REQUIREMENTS.read_text(encoding="utf-8").lower()
    for tool in ("ruff", "mypy", "pytest-timeout"):
        assert tool in content, f"requirements-dev.txt must pin {tool}"


def test_changed_files_ratchet_uses_event_base_sha(workflow_text: str) -> None:
    # IMP-0032: diffing against a shallow-fetched `origin/main...HEAD` yielded
    # an empty file list on PRs (no merge-base in the shallow clone), so the
    # blocking ruff/mypy ratchet steps were silently skipped. The diff must be
    # computed from the event base SHA, present in the fetch-depth: 0 history.
    assert "github.event.pull_request.base.sha" in workflow_text
    assert "$BASE_SHA" in workflow_text
    assert "origin/main...HEAD" not in workflow_text
    assert "--depth=1" not in workflow_text


def test_changed_files_collection_fails_loudly_on_missing_base(
    workflow_text: str,
) -> None:
    # IMP-0032: a missing base commit must fail the job, never degrade to an
    # empty diff that skips the ratchet without anyone noticing.
    assert "git cat-file -e" in workflow_text
    assert "git fetch origin main" not in workflow_text


def test_generated_data_artifacts_are_gitignored() -> None:
    # IMP-0023: directories/files regenerated by pipeline runs must stay out
    # of git status, or every execution dirties the working tree.
    assert GITIGNORE_PATH.is_file(), f"Missing .gitignore: {GITIGNORE_PATH}"
    lines = {
        line.strip()
        for line in GITIGNORE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for pattern in (
        "data/raw/",
        "data/subtitles/",
        "data/processed/algorithm_packages/",
        "data/processed/narrator_locks.json",
    ):
        assert pattern in lines, f".gitignore must ignore generated artifact: {pattern}"


def test_imp0031_generated_json_artifacts_are_gitignored() -> None:
    # IMP-0031: JSONs regenerados a cada run/suÃ­te saem do tracking; a Ã¡rvore
    # fica limpa apÃ³s execuÃ§Ã£o completa (templates/workflows permanecem).
    # sfx_manifest.json fica trackeado: Ã© o catÃ¡logo/index exigido pelo resolver
    # de foley em clone limpo (os WAVs locais ficam ignorados).
    lines = {
        line.strip()
        for line in GITIGNORE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for pattern in (
        "data/processed/*self_certification_manifest.json",
        "data/processed/darkfactory_daemon_state.json",
        "data/processed/google_veo_queue.json",
        "data/processed/minimax_t2v_queue.json",
        "data/processed/compliance_report.json",
        "data/processed/research_dossiers/",
        "data/processed/knowledge_audits/",
        "data/processed/video_coverage_audit.json",
    ):
        assert pattern in lines, f".gitignore must ignore generated artifact: {pattern}"
    assert "data/sfx/sfx_manifest.json" not in lines, (
        "sfx_manifest.json is the tracked SFX catalog index required by foley "
        "resolution/tests on clean clones; do not ignore it"
    )


def test_integration_tests_guard_local_dependencies() -> None:
    content = INTEGRATION_TEST.read_text(encoding="utf-8")
    assert 'importorskip("corporate_engineer")' in content, (
        "Package test must skip when corporate_engineer is not installed"
    )
    assert "skipif" in content, "Checkout-dependent tests must be skipped when absent"


def test_imp0029_requirements_local_editable_is_isolated() -> None:
    # IMP-0029: fresh clone must not require the sibling corporate-engineer repo.
    # The editable dep lives in requirements-local.txt (workspace/junction only).
    req = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
    local = PROJECT_ROOT / "requirements-local.txt"
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert '-e "../corporate engineer"' not in req, (
        "requirements.txt must not contain local editable path (breaks fresh clone)"
    )
    assert local.is_file(), "requirements-local.txt must exist for local/junction installs"
    local_text = local.read_text(encoding="utf-8")
    assert '-e "../corporate engineer"' in local_text
    assert "requirements-local.txt" in readme

