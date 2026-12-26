#!/usr/bin/env python3
"""Unit tests for DarkFactory YouTube Data API v3 Publisher."""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ADR-01: Windows UTF-8 stdout/stderr
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import youtube_publisher as yp
from youtube_compliance_qc import ComplianceStatus, FullComplianceReport
from youtube_publisher import YouTubePublisher


def test_publisher_initialization(tmp_path):
    secrets = tmp_path / "secrets.json"
    token = tmp_path / "token.json"
    history = tmp_path / "history.json"

    pub = YouTubePublisher(credentials_file=secrets, token_file=token, history_file=history)
    assert pub.credentials_file == secrets
    assert pub.token_file == token
    assert pub.history_file == history


def test_upload_missing_video(tmp_path):
    pub = YouTubePublisher(history_file=tmp_path / "history.json")
    non_existent = tmp_path / "ghost.mp4"
    with pytest.raises(FileNotFoundError):
        pub.upload_video(video_path=non_existent, title="Ghost Video", description="Desc")


def test_upload_dry_run(tmp_path):
    history_file = tmp_path / "history.json"
    pub = YouTubePublisher(history_file=history_file)
    dummy_video = tmp_path / "sample_pilot.mp4"
    dummy_video.write_bytes(b"dummy_mp4_bytes")

    record = pub.upload_video(
        video_path=dummy_video,
        title="1983 Soviet Glitch",
        description="A Cold War documentary",
        privacy_status="unlisted",
        dry_run=True,
    )

    assert record["is_dry_run"] is True
    assert record["privacy_status"] == "unlisted"
    assert "https://youtu.be/" in record["video_url"]
    assert history_file.exists()

    with open(history_file, "r", encoding="utf-8") as f:
        hist_data = json.load(f)
    assert record["video_id"] in hist_data


def test_update_video_privacy_dry_run():
    pub = YouTubePublisher()
    assert pub.update_video_privacy("simulated_123", "public", dry_run=True) is True


def test_add_pinned_comment_dry_run():
    pub = YouTubePublisher()
    assert pub.add_pinned_comment("simulated_123", "Watch full video here: https://youtu.be/xxx", dry_run=True) is True


@patch.object(YouTubePublisher, "get_authenticated_service")
@patch("googleapiclient.http.MediaFileUpload")
def test_upload_video_mocked_service(mock_media, mock_get_service, tmp_path):
    mock_service = MagicMock()
    mock_get_service.return_value = mock_service

    # Mock the chunked upload response
    mock_request = MagicMock()
    mock_status = MagicMock()
    mock_status.progress.return_value = 1.0
    mock_response = {"id": "real_yt_abc123"}
    mock_request.next_chunk.return_value = (mock_status, mock_response)
    mock_service.videos().insert.return_value = mock_request

    dummy_video = tmp_path / "real_video.mp4"
    dummy_video.write_bytes(b"video_bytes")
    history_file = tmp_path / "mock_history.json"

    pub = YouTubePublisher(history_file=history_file)
    record = pub.upload_video(
        video_path=dummy_video,
        title="Oppenheimer vs Petrov",
        description="Detailed documentary.",
        privacy_status="unlisted",
        dry_run=False,
    )

    assert record["video_id"] == "real_yt_abc123"
    assert record["video_url"] == "https://youtu.be/real_yt_abc123"
    assert record["privacy_status"] == "unlisted"
    assert mock_service.videos().insert.called


def test_upload_dry_run_with_audio_tracks_and_chapters(tmp_path):
    history_file = tmp_path / "history_full.json"
    pub = YouTubePublisher(history_file=history_file)
    dummy_video = tmp_path / "sample_pilot_full.mp4"
    dummy_video.write_bytes(b"dummy_mp4_bytes")

    record = pub.upload_video(
        video_path=dummy_video,
        title="1983 Soviet Glitch Extended",
        description="A Cold War documentary with chapters and audio dubbing.",
        privacy_status="unlisted",
        dry_run=True,
        auto_boost=True,
    )

    assert record["is_dry_run"] is True
    assert record["chapters_count"] >= 3
    assert len(record["multilingual_audio_tracks"]) >= 5
    assert record["allow_audio_remixing"] is True
    assert len(record["pinned_comment_preview"]) > 0


class TestUploadVideoCharacterization:
    """IMP-0025 slice 6: locks upload_video behavior (QC gate/remediation,
    booster fill-only-missing + swallowed failures, dry-run record shape,
    chunked real upload truncations/parts, and thumbnail/pinned/caption
    post-steps with swallowed failures) before decomposition. YouTube
    service, MediaFileUpload, QC and booster are faked at module borders."""

    @staticmethod
    def _pub(tmp_path):
        return YouTubePublisher(history_file=tmp_path / "history.json")

    @staticmethod
    def _video(tmp_path, name="episode_master.mp4"):
        video = tmp_path / name
        video.write_bytes(b"video-bytes")
        return video

    @staticmethod
    def _report(status=ComplianceStatus.APPROVED, score=100, **kwargs):
        return FullComplianceReport(
            project_id="episode_master", status=status, compliance_score=score,
            timestamp="2026-12-26T00:00:00Z", **kwargs,
        )

    @staticmethod
    def _fake_qc(monkeypatch, report, captured):
        class _FakeQC:
            def evaluate_full_episode(self, **kwargs):
                captured.update(kwargs)
                return report

        monkeypatch.setattr(yp, "YouTubeComplianceQC", _FakeQC)

    @staticmethod
    def _fake_booster(monkeypatch, captured, *, chapters=None, localizations=None,
                      audio_tracks=None, pinned=None):
        class _FakeBooster:
            def generate_video_chapters(self, **kwargs):
                captured["chapters_kwargs"] = kwargs
                return chapters if chapters is not None else [{"time_sec": 0}]

            def generate_multilingual_localizations(self, title, description, chapters=None):
                captured["localizations_args"] = (title, description, chapters)
                return localizations if localizations is not None else {"es": {}}

            def generate_multilingual_dubbing_manifest(self, project_id):
                captured["dubbing_project"] = project_id
                return audio_tracks if audio_tracks is not None else {"es": {}}

            def generate_pinned_engagement_comment(self, project_id, title):
                captured["pinned_args"] = (project_id, title)
                return pinned if pinned is not None else "pinned!"

        monkeypatch.setattr(yp, "YouTubeAlgorithmBooster", _FakeBooster)

    @staticmethod
    def _chunk(progress, response):
        status = MagicMock()
        status.progress.return_value = progress
        return status, response

    def _install_service(self, monkeypatch, pub, chunks):
        mock_service = MagicMock()
        request = MagicMock()
        request.next_chunk.side_effect = chunks
        mock_service.videos().insert.return_value = request
        monkeypatch.setattr(pub, "get_authenticated_service", lambda: mock_service)
        return mock_service, request

    @staticmethod
    def _fake_media(monkeypatch):
        media_calls = []

        class _FakeMedia:
            def __init__(self, *args, **kwargs) -> None:
                media_calls.append((args, kwargs))

        monkeypatch.setattr("googleapiclient.http.MediaFileUpload", _FakeMedia)
        return media_calls

    def test_qc_blocked_quarantine_raises_and_records_nothing(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        qc_cap: dict = {}
        self._fake_qc(
            monkeypatch,
            self._report(
                ComplianceStatus.BLOCKED_QUARANTINE, score=42,
                quarantine_path="data/quarantine/episode_master",
            ),
            qc_cap,
        )
        history = tmp_path / "history.json"

        with pytest.raises(RuntimeError, match="UPLOAD BLOCKED by YouTube Compliance QC \\(Score: 42/100\\)"):
            pub.upload_video(
                video_path=video, title="Original Title", description="Desc",
                tags=["t1"], dry_run=True, auto_boost=False,
            )

        assert qc_cap["project_id"] == "episode_master"
        assert qc_cap["title"] == "Original Title"
        assert qc_cap["tags"] == ["t1"]
        assert qc_cap["video_path"] == video
        assert not history.exists()

    def test_qc_remediation_replaces_title_and_description(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path, name="x" * 40 + ".mp4")
        qc_cap: dict = {}
        self._fake_qc(
            monkeypatch,
            self._report(
                ComplianceStatus.AUTO_REMEDIATED, score=88,
                remediated_title="Remediated Title", remediated_description="Clean desc",
            ),
            qc_cap,
        )
        booster_cap: dict = {}
        self._fake_booster(monkeypatch, booster_cap)

        record = pub.upload_video(
            video_path=video, title="Original Title", description="Risky desc",
            dry_run=True, auto_boost=True,
        )

        assert qc_cap["project_id"] == "x" * 30  # stem truncated to 30 chars
        assert record["title"] == "Remediated Title"
        assert record["compliance_score"] == 88
        assert record["compliance_status"] == "AUTO_REMEDIATED"
        # Booster receives the remediated metadata.
        assert booster_cap["localizations_args"][0] == "Remediated Title"
        assert booster_cap["localizations_args"][1] == "Clean desc"

    def test_skip_qc_dry_run_defaults(self, tmp_path, monkeypatch):
        def _exploding_qc():
            raise AssertionError("QC must not run when skip_qc=True")

        monkeypatch.setattr(yp, "YouTubeComplianceQC", _exploding_qc)
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=True,
            skip_qc=True, auto_boost=False,
            caption_tracks={"en": tmp_path / "en.srt"},
        )

        assert record["compliance_score"] == 100
        assert record["compliance_status"] == "SKIPPED"
        assert record["video_id"].startswith("simulated_yt_")
        assert record["caption_tracks_registered"] == ["en"]
        assert record["pinned_comment_preview"] == ""
        assert record["chapters_count"] == 0

    def test_booster_only_fills_missing_values(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        booster_cap: dict = {}
        self._fake_booster(monkeypatch, booster_cap)  # would return sentinels if called

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=True, auto_boost=True,
            chapters=[{"time_sec": 0}, {"time_sec": 30}],
            localizations={"de": {"title": "DE"}},
            audio_tracks={"fr": {}, "it": {}},
            caption_tracks={"en": tmp_path / "en.srt"},
            pinned_comment_text="Provided pinned",
        )

        assert booster_cap == {}  # nothing was missing: booster never called
        assert record["chapters_count"] == 2
        assert record["multilingual_localizations"] == ["de"]
        assert record["multilingual_audio_tracks"] == ["fr", "it"]
        assert record["pinned_comment_preview"] == "Provided pinned"

    def test_booster_fills_all_missing_values(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        booster_cap: dict = {}
        fake_chapters = [{"time_sec": 0}, {"time_sec": 60}, {"time_sec": 120}]
        self._fake_booster(
            monkeypatch, booster_cap, chapters=fake_chapters,
            localizations={"es": {}, "pt-BR": {}}, audio_tracks={"ja": {}}, pinned="Pinned!",
        )

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=True, auto_boost=True,
        )

        assert booster_cap["chapters_kwargs"] == {"video_duration_sec": 60.0}
        assert booster_cap["localizations_args"][2] == fake_chapters
        assert booster_cap["dubbing_project"] == "episode_master"
        assert booster_cap["pinned_args"] == ("episode_master", "T")
        assert record["chapters_count"] == 3
        assert record["multilingual_localizations"] == ["es", "pt-BR"]
        assert record["multilingual_audio_tracks"] == ["ja"]
        assert record["pinned_comment_preview"] == "Pinned!"

    def test_booster_failure_is_swallowed(self, tmp_path, monkeypatch):
        class _ExplodingBooster:
            def __init__(self) -> None:
                raise RuntimeError("booster down")

        monkeypatch.setattr(yp, "YouTubeAlgorithmBooster", _ExplodingBooster)
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=True, auto_boost=True,
        )

        assert record["is_dry_run"] is True
        assert record["chapters_count"] == 0
        assert record["multilingual_localizations"] == []
        assert record["pinned_comment_preview"] == ""

    def test_real_upload_body_truncation_parts_and_post_steps(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        thumb = tmp_path / "thumb.jpg"
        thumb.write_bytes(b"jpg")
        srt_en = tmp_path / "en.srt"
        srt_en.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
        mock_service, request = self._install_service(
            monkeypatch, pub,
            [self._chunk(0.5, None), self._chunk(1.0, {"id": "vid123"})],
        )
        media_calls = self._fake_media(monkeypatch)
        pinned_calls: list = []
        monkeypatch.setattr(
            pub, "add_pinned_comment",
            lambda video_id, text: pinned_calls.append((video_id, text)) or True,
        )

        record = pub.upload_video(
            video_path=video, title="T" * 120, description="D" * 6000,
            tags=[f"tag{i}" for i in range(60)], privacy_status="private",
            category_id="27", thumbnail_path=thumb, dry_run=False,
            skip_qc=True, auto_boost=False,
            localizations={"es": {"title": "ES"}},
            caption_tracks={"en": srt_en, "de": tmp_path / "missing.srt"},
            pinned_comment_text="Pin me", allow_audio_remixing=False,
        )

        assert record["video_id"] == "vid123"
        assert record["video_url"] == "https://youtu.be/vid123"
        assert record["is_dry_run"] is False
        assert record["allow_audio_remixing"] is False
        assert "compliance_score" not in record
        assert "pinned_comment_preview" not in record
        assert request.next_chunk.call_count == 2

        insert_kwargs = mock_service.videos().insert.call_args.kwargs
        assert insert_kwargs["part"] == "snippet,status,localizations"
        body = insert_kwargs["body"]
        assert len(body["snippet"]["title"]) == 100
        assert len(body["snippet"]["description"]) == 5000
        assert len(body["snippet"]["tags"]) == 50
        assert body["snippet"]["categoryId"] == "27"
        assert body["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
        assert body["localizations"] == {"es": {"title": "ES"}}

        video_media_args, video_media_kwargs = media_calls[0]
        assert video_media_args == (str(video),)
        assert video_media_kwargs["mimetype"] == "video/mp4"
        assert video_media_kwargs["resumable"] is True

        mock_service.thumbnails().set.assert_called_once()
        assert mock_service.thumbnails().set.call_args.kwargs["videoId"] == "vid123"
        assert pinned_calls == [("vid123", "Pin me")]

        # Only the existing .srt is uploaded; the missing one is skipped.
        assert mock_service.captions().insert.call_count == 1
        caption_kwargs = mock_service.captions().insert.call_args.kwargs
        assert caption_kwargs["part"] == "snippet"
        assert caption_kwargs["body"]["snippet"] == {
            "videoId": "vid123", "language": "en", "name": "EN Subtitles", "isDraft": False,
        }
        history = json.loads((tmp_path / "history.json").read_text(encoding="utf-8"))
        assert "vid123" in history

    def test_real_upload_without_localizations_part(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        mock_service, _request = self._install_service(
            monkeypatch, pub, [self._chunk(1.0, {"id": "vid9"})],
        )
        self._fake_media(monkeypatch)

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=False,
            skip_qc=True, auto_boost=False,
        )

        assert record["video_id"] == "vid9"
        insert_kwargs = mock_service.videos().insert.call_args.kwargs
        assert insert_kwargs["part"] == "snippet,status"
        assert "localizations" not in insert_kwargs["body"]
        # Default tags when none are given.
        assert insert_kwargs["body"]["snippet"]["tags"] == [
            "documentary", "history", "cold war", "cinema", "untold history",
        ]

    def test_real_upload_post_step_failures_are_swallowed(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        thumb = tmp_path / "thumb.jpg"
        thumb.write_bytes(b"jpg")
        srt = tmp_path / "en.srt"
        srt.write_text("x", encoding="utf-8")
        mock_service, _request = self._install_service(
            monkeypatch, pub, [self._chunk(1.0, {"id": "vid42"})],
        )
        self._fake_media(monkeypatch)
        mock_service.thumbnails().set.side_effect = RuntimeError("thumb down")
        mock_service.captions().insert.side_effect = RuntimeError("caption down")

        def _pinned_down(video_id, text):
            raise RuntimeError("pinned down")

        monkeypatch.setattr(pub, "add_pinned_comment", _pinned_down)

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=False,
            skip_qc=True, auto_boost=False, thumbnail_path=thumb,
            caption_tracks={"en": srt}, pinned_comment_text="Pin",
        )

        assert record["video_id"] == "vid42"
        assert record["is_dry_run"] is False

    def test_real_upload_missing_thumbnail_file_skips_thumbnail(self, tmp_path, monkeypatch):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)
        mock_service, _request = self._install_service(
            monkeypatch, pub, [self._chunk(1.0, {"id": "vid7"})],
        )
        self._fake_media(monkeypatch)

        record = pub.upload_video(
            video_path=video, title="T", description="D", dry_run=False,
            skip_qc=True, auto_boost=False, thumbnail_path=tmp_path / "nope.jpg",
        )

        assert record["video_id"] == "vid7"
        assert not mock_service.thumbnails().set.called

    def test_upload_options_object_dry_run(self, tmp_path):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)

        record = pub.upload_video(
            video_path=video, title="T", description="D",
            options=yp._UploadOptions(
                privacy_status="private", dry_run=True, skip_qc=True, auto_boost=False,
                pinned_comment_text="opts pinned",
            ),
        )

        assert record["is_dry_run"] is True
        assert record["privacy_status"] == "private"
        assert record["compliance_status"] == "SKIPPED"
        assert record["pinned_comment_preview"] == "opts pinned"

    def test_upload_unknown_legacy_kwarg_raises_type_error(self, tmp_path):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)

        with pytest.raises(TypeError, match="unexpected keyword"):
            pub.upload_video(
                video_path=video, title="T", description="D", bogus_option=True,
            )

    def test_upload_options_and_legacy_kwargs_conflict_raises(self, tmp_path):
        pub = self._pub(tmp_path)
        video = self._video(tmp_path)

        with pytest.raises(TypeError, match="either options"):
            pub.upload_video(
                video_path=video, title="T", description="D",
                options=yp._UploadOptions(dry_run=True), dry_run=True,
            )
