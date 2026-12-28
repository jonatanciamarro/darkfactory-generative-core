"""IMP-0027: __all__ must match real video modules (no phantom exports)."""

from src.video import __all__ as video_all


def test_video_all_has_no_phantom_research_engine() -> None:
    assert "research_engine" not in video_all
    assert "public_domain_research" in video_all


def test_public_domain_research_importable() -> None:
    from src.video import public_domain_research  # noqa: F401

    assert hasattr(public_domain_research, "PublicDomainResearchEngine")
