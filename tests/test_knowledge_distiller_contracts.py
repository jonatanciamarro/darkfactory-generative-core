"""Shift-Left TDD contracts for the knowledge distiller DTOs (IMP-0013 / ADR-022).

RED phase: these tests fail while ``src/video/knowledge_distiller.py`` still
returns bare ``dict`` payloads from ``scan_available_books`` and builds the
master index as an untyped dict. GREEN once the frozen Pydantic v2 DTOs exist
and are wired through. The ``_build_*_knowledge`` documents and the artifact
map remain serialization-edge ``dict`` payloads by the ADR-022 triage.
"""

import gc
import warnings
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.video.knowledge_distiller import (
    BookMetadata,
    KnowledgeModules,
    MasterKnowledgeDistiller,
    MasterKnowledgeIndex,
)


def _book_payload(**overrides) -> dict:
    payload = {
        "filename": "book.pdf",
        "stem": "book",
        "pages": 42,
        "title": "Book",
        "size_bytes": 1024,
        "path": "C:/books/book.pdf",
    }
    payload.update(overrides)
    return payload


def _modules_payload() -> dict:
    return {
        "editing": "walter_murch_editing.json",
        "retention": "mrbeast_production.json",
        "storytelling": "lisa_cron_story.json",
        "virality": "viral_retention_stepps.json",
        "growth": "youtube_growth_packaging.json",
    }


def _index_payload(**overrides) -> dict:
    payload = {
        "version": "1.0.0",
        "system": "DarkFactory Knowledge Vault",
        "source_directory": "C:/books",
        "books_count": 0,
        "modules": _modules_payload(),
        "status": "ready",
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# scan_available_books -> List[BookMetadata]
# ---------------------------------------------------------------------------


def test_scan_available_books_returns_empty_list_without_books_dir(tmp_path: Path):
    distiller = MasterKnowledgeDistiller(
        books_dir=tmp_path / "missing_books", output_dir=tmp_path / "out"
    )
    assert distiller.scan_available_books() == []


def test_scan_available_books_reads_real_pdf_as_dto(tmp_path: Path):
    pypdf = pytest.importorskip("pypdf")
    books_dir = tmp_path / "books"
    books_dir.mkdir()
    pdf_path = books_dir / "sample.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with open(pdf_path, "wb") as fh:
        writer.write(fh)

    distiller = MasterKnowledgeDistiller(
        books_dir=books_dir, output_dir=tmp_path / "out"
    )
    books = distiller.scan_available_books()

    assert len(books) == 1
    assert isinstance(books[0], BookMetadata)
    assert books[0].filename == "sample.pdf"
    assert books[0].pages == 1
    assert books[0].size_bytes > 0


# ---------------------------------------------------------------------------
# Frozen + closed contracts
# ---------------------------------------------------------------------------


def test_book_metadata_is_frozen_and_closed():
    meta = BookMetadata(**_book_payload())

    with pytest.raises(ValidationError):
        meta.pages = 7
    with pytest.raises(ValidationError):
        BookMetadata(**_book_payload(), rogue_field=True)


def test_knowledge_modules_are_frozen_and_closed():
    modules = KnowledgeModules(**_modules_payload())

    with pytest.raises(ValidationError):
        modules.editing = "other.json"
    with pytest.raises(ValidationError):
        KnowledgeModules(**_modules_payload(), rogue_module="x.json")
    with pytest.raises(ValidationError):
        KnowledgeModules(editing="only-one.json")


# ---------------------------------------------------------------------------
# JSON round-trip
# ---------------------------------------------------------------------------


def test_master_knowledge_index_json_roundtrip():
    index = MasterKnowledgeIndex.model_validate(_index_payload())
    restored = MasterKnowledgeIndex.model_validate_json(index.model_dump_json())

    assert restored == index
    assert restored.modules.virality == "viral_retention_stepps.json"


# ---------------------------------------------------------------------------
# distill_all_and_save keeps the artifact map and writes a valid typed index
# ---------------------------------------------------------------------------


def test_distill_all_and_save_writes_valid_master_index(tmp_path: Path):
    distiller = MasterKnowledgeDistiller(
        books_dir=tmp_path / "missing_books", output_dir=tmp_path / "knowledge"
    )
    outputs = distiller.distill_all_and_save()

    assert isinstance(outputs, dict)
    assert set(outputs) == {
        "walter_murch",
        "mrbeast",
        "lisa_cron",
        "virality",
        "growth",
        "index",
    }
    for path in outputs.values():
        assert path.exists()

    index = MasterKnowledgeIndex.model_validate_json(
        outputs["index"].read_text(encoding="utf-8")
    )
    assert index.status == "ready"
    assert index.books_count == 0
    assert index.modules.editing == "walter_murch_editing.json"


# ---------------------------------------------------------------------------
# CHAOS-001: distillation leaks no resources
# ---------------------------------------------------------------------------


def test_chaos_baseline_cancellation(tmp_path: Path):
    # Freeze pre-existing objects so only resources allocated by this run can
    # warn inside the capture window (IMP-0022 pattern, hardened in IMP-0024).
    gc.collect()
    gc.freeze()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            distiller = MasterKnowledgeDistiller(
                books_dir=tmp_path / "missing_books", output_dir=tmp_path / "chaos"
            )
            distiller.distill_all_and_save()
            del distiller
            gc.collect()
    finally:
        gc.unfreeze()

    leaks = [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert leaks == [], [f"{w.category.__name__}: {w.message}" for w in leaks]
