"""Shift-Left TDD contracts for the YouTube booster pure-function DTOs (IMP-0013).

RED phase: retention parsing, title/thumbnail linting and chapter validation still
return bare dicts. These tests go GREEN once the frozen Pydantic v2 DTOs exist.
"""

from __future__ import annotations

import pytest

from src.video.youtube_booster import (
    ChaptersAudit,
    ChapterEntry,
    CodecReadinessAudit,
    OutroAudit,
    RetentionAudit,
    RetentionDropoff,
    RetentionPeakWindow,
    SeriesPlaylistMetadata,
    SteppsAudit,
    TitleThumbnailLint,
    YouTubeAlgorithmBoosterBridge,
)


@pytest.fixture
def bridge() -> YouTubeAlgorithmBoosterBridge:
    return YouTubeAlgorithmBoosterBridge()


def test_parse_retention_csv_returns_typed_audit(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    csv_text = "timestamp_sec,retention_pct\n0,100\n10,90\n20,70\n30,72\n40,60\n"

    audit = bridge.parse_retention_csv(csv_text)

    assert isinstance(audit, RetentionAudit)
    assert audit.sample_count == 5
    assert audit.avg_retention_pct == pytest.approx(78.4)
    assert audit.hook_30s_retention_pct == 72.0
    assert all(isinstance(d, RetentionDropoff) for d in audit.dropoff_events)
    assert all(isinstance(p, RetentionPeakWindow) for p in audit.peak_windows)
    assert [d.timestamp_sec for d in audit.dropoff_events] == [10.0, 20.0, 40.0]


def test_parse_retention_csv_empty_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.parse_retention_csv("")

    assert isinstance(audit, RetentionAudit)
    assert audit.sample_count == 0
    assert audit.hook_30s_retention_pct is None
    assert audit.avg_retention_pct == 0.0
    assert audit.dropoff_events == []
    assert audit.peak_windows == []


def test_lint_title_thumbnail_pair_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    lint = bridge.lint_title_thumbnail_pair(
        "The 1983 Soviet Glitch: 20 Minutes to Armageddon", "WHY HE REFUSED"
    )

    assert isinstance(lint, TitleThumbnailLint)
    assert lint.passed is True
    assert lint.thumbnail_word_count == 3
    assert lint.score == 100.0
    assert lint.issues == []


def test_validate_youtube_chapters_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.validate_youtube_chapters(
        "00:00 Cold Open\n00:30 The Alarm\n01:15 The Decision",
        total_duration_sec=120.0,
    )

    assert isinstance(audit, ChaptersAudit)
    assert audit.valid is True
    assert audit.chapter_count == 3
    assert all(isinstance(chapter, ChapterEntry) for chapter in audit.chapters)
    assert audit.chapters[0].seconds == 0.0
    assert audit.errors == []


def test_validate_youtube_chapters_reports_typed_errors(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.validate_youtube_chapters("00:10 Too Late\n00:15 Second")

    assert isinstance(audit, ChaptersAudit)
    assert audit.valid is False
    assert any("00:00" in error for error in audit.errors)
    assert any("At least 3 chapters" in error for error in audit.errors)


def test_outro_audit_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.validate_and_enforce_seamless_outro(
        "In conclusion, thank you for watching."
    )

    assert isinstance(audit, OutroAudit)
    assert audit.has_retention_risk is True
    assert len(audit.exit_cues_detected) >= 1


def test_series_playlist_metadata_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    meta = bridge.generate_official_series_playlist("series_1", "Cold War Files")

    assert isinstance(meta, SeriesPlaylistMetadata)
    assert meta.is_official_series is True


def test_codec_readiness_audit_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.verify_youtube_codec_readiness(3840, 2160)

    assert isinstance(audit, CodecReadinessAudit)
    assert audit.is_4k_or_1440p is True


def test_stepps_audit_returns_typed_contract(
    bridge: YouTubeAlgorithmBoosterBridge,
) -> None:
    audit = bridge.score_viral_stepps("The 1983 Soviet Glitch")

    assert isinstance(audit, SteppsAudit)
    assert 0.0 <= audit.total_score <= 100.0
