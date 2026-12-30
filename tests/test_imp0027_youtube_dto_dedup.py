"""IMP-0027: YouTube DTO dedup contract.

Canonical owner for overlapping DTOs is src.youtube_algorithm_booster.
The video bridge must re-export the same DTO objects to avoid drift.
"""

from __future__ import annotations

from src.video.youtube_booster import (
    CodecReadinessAudit as BridgeCodecReadinessAudit,
)
from src.video.youtube_booster import (
    OutroAudit as BridgeOutroAudit,
)
from src.video.youtube_booster import (
    SeriesPlaylistMetadata as BridgeSeriesPlaylistMetadata,
)
from src.youtube_algorithm_booster import (
    CodecReadinessAudit as CanonicalCodecReadinessAudit,
)
from src.youtube_algorithm_booster import (
    OutroAudit as CanonicalOutroAudit,
)
from src.youtube_algorithm_booster import (
    SeriesPlaylistMetadata as CanonicalSeriesPlaylistMetadata,
)


def test_overlapping_youtube_dtos_are_single_canonical_objects() -> None:
    assert BridgeOutroAudit is CanonicalOutroAudit
    assert BridgeSeriesPlaylistMetadata is CanonicalSeriesPlaylistMetadata
    assert BridgeCodecReadinessAudit is CanonicalCodecReadinessAudit


def test_bridge_dto_payloads_remain_compatible() -> None:
    outro = BridgeOutroAudit(
        exit_cues_detected=["in conclusion"],
        has_retention_risk=True,
        seamless_bridge_injected="But this was only the beginning...",
        remediated_script_outro="Bridge text",
        rule="no-exit-cues",
    )
    assert outro.model_dump()["has_retention_risk"] is True

    series = BridgeSeriesPlaylistMetadata(
        series_id="s1",
        series_title="Series",
        is_official_series=True,
        episode_position=1,
        total_episodes=3,
        next_episode_hook="Next",
        youtube_studio_setting="official",
        algorithmic_benefit="session",
    )
    assert series.episode_position == 1

    codec = BridgeCodecReadinessAudit(
        resolution="3840x2160",
        is_4k_or_1440p=True,
        allocated_youtube_codec="vp9/av1",
        recommendation="Upload 4K master",
    )
    assert codec.is_4k_or_1440p is True
