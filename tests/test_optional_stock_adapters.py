"""TDD fatia 7 - adapters opcionais PD/stock com fetch injetavel (ADR-027)."""

from __future__ import annotations

from src.video.public_domain_research import collect_optional_stock_metadata


def test_collect_optional_stock_metadata_uses_injected_fetchers() -> None:
    def fake_fetch_json(url: str, headers: dict[str, str] | None = None):
        if "pexels.com" in url:
            return {"videos": [{"url": "https://www.pexels.com/video/123/", "image": "https://images.pexels.com/1.jpg", "user": {"name": "A"}}]}
        if "pixabay.com" in url:
            return {"hits": [{"pageURL": "https://pixabay.com/videos/id-1/", "user": "B"}]}
        if "loc.gov" in url:
            return {"results": [{"url": "https://www.loc.gov/item/xyz/", "title": "LOC item", "rights": ["Public Domain"]}]}
        if "archives.gov" in url:
            return {"opaResponse": {"results": {"result": [{"naId": "42", "description": {"item": {"title": "NARA item"}}}]}}}
        return {}

    assets = collect_optional_stock_metadata(
        "cold war",
        env={"PEXELS_API_KEY": "k1", "PIXABAY_API_KEY": "k2", "LOC_API_KEY": "", "NARA_API_KEY": ""},
        fetch_json=fake_fetch_json,
    )
    urls = {a.url for a in assets}
    assert "https://www.pexels.com/video/123/" in urls
    assert "https://pixabay.com/videos/id-1/" in urls
    assert "https://www.loc.gov/item/xyz/" in urls
    assert "https://catalog.archives.gov/id/42" in urls
