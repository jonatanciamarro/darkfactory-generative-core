"""Unit tests for DarkFactory Story & Retention Validator."""

from src.video.story_validator import DarkFactoryAuditReport, DarkFactoryStoryValidator


def test_story_validator_with_cold_war_manifest():
    validator = DarkFactoryStoryValidator()

    # Exemplary high-retention DarkFactory scene manifest
    scenes = [
        {
            "scene_id": 1,
            "title": "False Alarm Beacon",
            "narrative_beat": "Serpukhov-15 bunker sirens ignite under emergency red strobes.",
            "shot_a": {
                "duration": 3.8,
                "subject": "Soviet duty officer Lieutenant Colonel Petrov staring in sheer disbelief at the flashing klaxon.",
            },
            "shot_b": {
                "duration": 4.0,
                "subject": "Macro probe lens drifting across glowing green phosphor CRT screen showing ballistic trajectories.",
            },
        },
        {
            "scene_id": 2,
            "title": "Defying Protocol",
            "narrative_beat": "Petrov grasps the bakelite phone, refusing to confirm automated retaliatory strike.",
            "shot_a": {
                "duration": 3.5,
                "subject": "Petrov with beads of cold sweat on his forehead, speaking with hushed intensity into the receiver.",
            },
            "shot_b": {
                "duration": 3.8,
                "subject": "Mechanical analog timer ticking down towards zero with relentless precision.",
            },
        },
        {
            "scene_id": 3,
            "title": "The Sixty Second Rehook",
            "narrative_beat": "The computer repeats confirmation. Petrov has 30 seconds left.",
            "shot_a": {
                "duration": 3.5,
                "subject": "Wide tracking shot of the bunker control room frozen in stunned dread.",
            },
            "shot_b": {
                "duration": 4.0,
                "subject": "Close-up on the radar satellite glitch telemetry.",
            },
        },
    ]

    clean_narration = "At 12:15 AM, the Serpukhov-15 early warning satellite confirmed what every officer dreaded. Five nuclear warheads were already in flight."
    report = validator.audit_episode_manifest(
        project_title="The 1983 Soviet Glitch: 20 Minutes to Armageddon",
        scenes=scenes,
        script_narration_full=clean_narration,
        premise="Declassified KGB military archives reveal how Stanislav Petrov disobeyed orders during an AI radar anomaly.",
        tags=["declassified", "nuclear", "war", "kgb", "survival"],
    )

    assert isinstance(report, DarkFactoryAuditReport)
    assert report.overall_retention_score >= 80.0
    assert report.grade in ["A+", "A"]
    assert report.is_production_ready is True
    assert report.hook_point_3s_compliant is True
    assert report.total_cuts == 5  # 6 shots -> 5 cuts
    assert report.mean_shot_length <= 4.2
    assert report.first_minute_audit.has_exit_cue_risk is False

    d = report.to_dict()
    assert "overall_retention_score" in d
    assert "remediation_roadmap" in d


def test_story_validator_catches_bad_retention():
    validator = DarkFactoryStoryValidator()

    # Manifest with extreme dead air, exit cues and no curiosity progression
    bad_scenes = [
        {
            "scene_id": 1,
            "title": "Boring Intro",
            "narrative_beat": "A generic introduction to the cold war.",
            "shot_a": {"duration": 9.0, "subject": "Static map on wall"},
            "shot_b": {"duration": 8.0, "subject": "Empty hallway"},
        }
    ]
    bad_narration = "In conclusion, thank you for watching, and see you next time!"

    report = validator.audit_episode_manifest(
        project_title="Cold War Overview",
        scenes=bad_scenes,
        script_narration_full=bad_narration,
        premise="A historical lecture about missiles.",
        tags=["lecture", "history"],
        has_declassified_secrets=False,
    )

    assert report.is_production_ready is False
    assert report.first_minute_audit.has_dead_air is True
    assert report.first_minute_audit.has_exit_cue_risk is True
    assert len(report.remediation_roadmap) > 0


def test_episode_manifest_golden_characterization():
    """Golden freeze of the full audit report (guards the IMP-0014 modularization)."""
    validator = DarkFactoryStoryValidator()
    scenes = [
        {
            "scene_id": 1,
            "title": "False Alarm",
            "narrative_beat": "Bunker sirens ignite.",
            "shot_a": {
                "duration": 3.8,
                "subject": "Soviet duty officer staring at the flashing klaxon in disbelief.",
            },
            "shot_b": {
                "duration": 4.0,
                "subject": "Macro probe lens drifting across phosphor CRT telemetry.",
            },
        },
        {
            "scene_id": 2,
            "title": "Defying Protocol",
            "narrative_beat": "Petrov refuses to confirm the strike.",
            "shot_a": {
                "duration": 3.5,
                "subject": "Petrov speaking with hushed intensity into the bakelite receiver.",
            },
            "shot_b": {
                "duration": 3.8,
                "subject": "Analog timer ticking towards zero with relentless precision.",
            },
        },
    ]
    report = validator.audit_episode_manifest(
        project_title="Golden Manifest",
        scenes=scenes,
        script_narration_full="At 12:15 AM, the Soviet early warning system reported five inbound missiles.",
        premise="Declassified archive of a Cold War false alarm.",
        tags=["history", "documentary"],
        has_declassified_secrets=True,
    ).to_dict()

    expected = {
        "copy_clarity_audit": {
            "estimated_spoken_sec": 4.29,
            "filler_buzzwords": [],
            "issues": [],
            "opening_sentence": "At 12:15 AM, the Soviet early warning system reported five inbound missiles.",
            "opening_word_count": 12,
            "passed": True,
            "recommendations": [],
            "score": 100.0,
        },
        "cron_storytelling_audit": {
            "cause_effect_score": 88.0,
            "critical_drop_timestamps": [],
            "has_internal_stakes": True,
            "is_compliant": True,
            "max_interval_without_gap_sec": 7.8,
            "recommendations": [],
            "score": 100.0,
            "total_gaps_opened": 2,
        },
        "first_minute_audit": {
            "avg_stimulus_interval_sec": 3.77,
            "first_minute_score": 100.0,
            "has_60s_rehook": True,
            "has_dead_air": False,
            "has_exit_cue_risk": False,
            "identified_issues": [],
            "is_compliant": True,
            "remediation_steps": [],
        },
        "grade": "A+",
        "hook_point_3s_compliant": True,
        "is_production_ready": True,
        "mean_shot_length": 3.78,
        "murch_editing_audit": {
            "emotion_preservation": 51.0,
            "eye_trace_continuity": 7.0,
            "is_compliant": True,
            "notes": [],
            "plane_compliance_2d": 5.0,
            "rhythm_alignment": 10.0,
            "score": 100.0,
            "space_continuity_3d": 4.0,
            "story_advancement": 23.0,
        },
        "overall_retention_score": 97.3,
        "project_title": "Golden Manifest",
        "remediation_roadmap": [],
        "total_cuts": 3,
        "total_duration_sec": 15.1,
        "viral_stepps_audit": {
            "high_arousal_emotion": 9.5,
            "practical_value": 8.0,
            "primary_arousal_emotion": "dread",
            "public_visibility": 8.5,
            "social_currency": 10.0,
            "stories_trope": 9.0,
            "total_score": 86.6,
            "triggers": 6.2,
            "virality_tier": "high",
        },
    }
    # avg_stimulus_interval_sec is round(mean, 2) over an exact tie (3.775):
    # the last digit varies by platform/Python, so tolerate ±0.01 (IMP-0022).
    actual_avg = report["first_minute_audit"].pop("avg_stimulus_interval_sec")
    expected_avg = expected["first_minute_audit"].pop("avg_stimulus_interval_sec")
    assert report == expected
    assert abs(actual_avg - expected_avg) <= 0.01
