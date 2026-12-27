#!/usr/bin/env python3
"""DarkFactory YouTube Data API v3 Publisher.

Automates the publishing pipeline to YouTube Studio:
1. Authenticates via official Google OAuth 2.0 with persistent token storage.
2. Uploads videos (master episodes & 9:16 Shorts) using resumable chunked transfer.
3. Automatically sets privacy status to 'unlisted' by default for safety and approval gate.
4. Injects rich SEO metadata (Nolan paradoxical titles, chapters, timestamps, tags, category).
5. Sets custom IMAX thumbnail.
6. Provides 1-click transition method `update_video_privacy(video_id, 'public')`.
7. Records all upload transactions atomically to data/processed/youtube_upload_history.json per ADR-02.
"""
import argparse
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

# Try importing YouTubeComplianceQC and YouTubeAlgorithmBooster
try:
    from youtube_algorithm_booster import YouTubeAlgorithmBooster
    from youtube_compliance_qc import ComplianceStatus, YouTubeComplianceQC
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from youtube_algorithm_booster import YouTubeAlgorithmBooster
    from youtube_compliance_qc import ComplianceStatus, YouTubeComplianceQC

# ADR-01: UTF-8 stdout/stderr
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("YouTubePublisher")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_DIR = PROJECT_ROOT / "config"
PROCESSED_DIR = DATA_DIR / "processed"
UPLOAD_HISTORY_FILE = PROCESSED_DIR / "youtube_upload_history.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


@dataclass(frozen=True)
class _ComplianceGateInputs:
    title: str
    description: str
    tags: list[str]
    video_path: Path
    thumbnail_path: Path | None
    skip_qc: bool


@dataclass
class _BoosterMetadata:
    chapters: list[dict[str, Any]] | None = None
    localizations: dict[str, dict[str, str]] | None = None
    audio_tracks: dict[str, Any] | None = None
    pinned_comment_text: str | None = None


@dataclass(frozen=True)
class _UploadBodyInputs:
    title: str
    description: str
    tags: list[str]
    category_id: str
    privacy_status: str
    localizations: dict[str, dict[str, str]] | None


@dataclass(frozen=True)
class _ResumableUploadRequest:
    service: Any
    video_path: Path
    parts: str
    body: dict[str, Any]
    title: str
    privacy_status: str


@dataclass(frozen=True)
class _DryRunInputs:
    video_path: Path
    title: str
    privacy_status: str
    localizations: dict[str, dict[str, str]] | None
    caption_tracks: dict[str, Path] | None
    audio_tracks: dict[str, Any] | None
    chapters: list[dict[str, Any]] | None
    pinned_comment_text: str | None
    allow_audio_remixing: bool
    qc_report: Any


@dataclass(frozen=True)
class _UploadRecordInputs:
    """Bundle for _build_upload_record (IMP-0025 slice 12)."""

    video_id: Any
    video_url: str
    title: str
    privacy_status: str
    video_path: Path
    is_dry_run: bool
    localizations: dict[str, dict[str, str]] | None
    caption_tracks: dict[str, Path] | None
    audio_tracks: dict[str, Any] | None
    chapters: list[dict[str, Any]] | None
    allow_audio_remixing: bool
    qc_report: Any = None
    pinned_comment_text: str | None = None


@dataclass(frozen=True)
class _UploadOptions:
    """Optional upload settings bundle; legacy kwargs are mapped onto it by upload_video."""

    tags: list[str] | None = None
    privacy_status: str = "unlisted"
    category_id: str = "27"  # 27 = Education, 1 = Film & Animation
    thumbnail_path: Path | None = None
    dry_run: bool = False
    skip_qc: bool = False
    auto_boost: bool = True
    localizations: dict[str, dict[str, str]] | None = None
    caption_tracks: dict[str, Path] | None = None
    audio_tracks: dict[str, Any] | None = None
    chapters: list[dict[str, Any]] | None = None
    pinned_comment_text: str | None = None
    allow_audio_remixing: bool = True

    @classmethod
    def from_legacy(cls, legacy: dict[str, Any]) -> "_UploadOptions":
        valid = {f.name for f in fields(cls)}
        unknown = sorted(set(legacy) - valid)
        if unknown:
            raise TypeError(
                f"upload_video got unexpected keyword argument(s): {', '.join(unknown)}"
            )
        return cls(**legacy)


class YouTubePublisher:
    """Manages YouTube Data API v3 operations."""

    def __init__(
        self,
        credentials_file: Path | None = None,
        token_file: Path | None = None,
        history_file: Path | None = None,
    ) -> None:
        self.credentials_file = credentials_file or (CONFIG_DIR / "client_secrets.json")
        self.token_file = token_file or (CONFIG_DIR / "youtube_token.json")
        self.history_file = history_file or UPLOAD_HISTORY_FILE
        self._service = None

    def get_authenticated_service(self):
        """Authenticates with Google OAuth 2.0 and returns the YouTube service resource."""
        if self._service is not None:
            return self._service

        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        creds = None
        if self.token_file.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(self.token_file), SCOPES)
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Error loading existing token: {e}")

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("Refreshing expired YouTube OAuth token...")
                creds.refresh(Request())
            else:
                if not self.credentials_file.exists():
                    raise FileNotFoundError(
                        f"YouTube OAuth credentials file not found at: {self.credentials_file}. "
                        "Please place your client_secrets.json in darkfactory/config/"
                    )
                logger.info("Initiating local web server OAuth authorization flow...")
                flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_file), SCOPES)
                creds = flow.run_local_server(port=0)

            self.token_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.token_file, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
            logger.info(f"OAuth credentials successfully saved to: {self.token_file.name}")

        self._service = build("youtube", "v3", credentials=creds)
        return self._service

    @staticmethod
    def _run_compliance_gate(inputs: _ComplianceGateInputs) -> tuple[str, str, Any]:
        """Runs the Compliance QC hard gate; BLOCKED raises, remediations replace metadata."""
        title, description = inputs.title, inputs.description
        if inputs.skip_qc:
            return title, description, None
        qc = YouTubeComplianceQC()
        qc_report = qc.evaluate_full_episode(
            project_id=inputs.video_path.stem[:30],
            title=title,
            description=description,
            tags=inputs.tags,
            video_path=inputs.video_path,
            thumbnail_path=inputs.thumbnail_path,
        )
        if qc_report.status == ComplianceStatus.BLOCKED_QUARANTINE:
            err_msg = (
                f"🚨 UPLOAD BLOCKED by YouTube Compliance QC (Score: {qc_report.compliance_score}/100)! "
                f"Asset moved to quarantine: {qc_report.quarantine_path}"
            )
            logger.error(err_msg)
            raise RuntimeError(err_msg)
        if qc_report.remediated_title:
            title = qc_report.remediated_title
        if qc_report.remediated_description:
            description = qc_report.remediated_description
        return title, description, qc_report

    @staticmethod
    def _apply_algorithm_booster(
        video_path: Path, title: str, description: str,
        metadata: _BoosterMetadata, auto_boost: bool,
    ) -> _BoosterMetadata:
        """Fills only missing booster metadata in place; any booster failure is swallowed."""
        if not auto_boost:
            return metadata
        try:
            booster = YouTubeAlgorithmBooster()
            if not metadata.chapters:
                metadata.chapters = booster.generate_video_chapters(video_duration_sec=60.0)
            if not metadata.localizations:
                metadata.localizations = booster.generate_multilingual_localizations(
                    title, description, chapters=metadata.chapters
                )
            if not metadata.audio_tracks:
                metadata.audio_tracks = booster.generate_multilingual_dubbing_manifest(video_path.stem)
            if not metadata.pinned_comment_text:
                metadata.pinned_comment_text = booster.generate_pinned_engagement_comment(
                    video_path.stem, title
                )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not generate automatic algorithm booster metadata: {e}")
        return metadata

    def _build_upload_record(self, inputs: _UploadRecordInputs) -> dict[str, Any]:
        """Builds the history record shared in shape by dry-run and real uploads."""
        record: dict[str, Any] = {
            "video_id": inputs.video_id,
            "video_url": inputs.video_url,
            "title": inputs.title,
            "privacy_status": inputs.privacy_status,
            "uploaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "file_path": str(inputs.video_path),
            "is_dry_run": inputs.is_dry_run,
        }
        if inputs.is_dry_run:
            record["compliance_score"] = inputs.qc_report.compliance_score if inputs.qc_report else 100
            record["compliance_status"] = inputs.qc_report.status.value if inputs.qc_report else "SKIPPED"
        record.update(self._record_metadata(
            inputs.localizations, inputs.caption_tracks, inputs.audio_tracks,
            inputs.chapters, inputs.allow_audio_remixing))
        if inputs.is_dry_run:
            record["pinned_comment_preview"] = (
                inputs.pinned_comment_text[:120] if inputs.pinned_comment_text else ""
            )
        return record

    @staticmethod
    def _record_metadata(
        localizations: dict[str, dict[str, str]] | None, caption_tracks: dict[str, Path] | None,
        audio_tracks: dict[str, Any] | None, chapters: list[dict[str, Any]] | None, allow_audio_remixing: bool,
    ) -> dict[str, Any]:
        """Shared multilingual/caption/audio/chapter fields of both record shapes."""
        return {
            "multilingual_localizations": list(localizations.keys()) if localizations else [],
            "caption_tracks_registered": list(caption_tracks.keys()) if caption_tracks else [],
            "multilingual_audio_tracks": list(audio_tracks.keys()) if audio_tracks else [],
            "chapters_count": len(chapters) if chapters else 0,
            "allow_audio_remixing": allow_audio_remixing,
        }

    @staticmethod
    def _build_upload_body(inputs: _UploadBodyInputs) -> tuple[dict[str, Any], str]:
        """Builds the videos.insert body (YouTube truncations) and the part list."""
        body: dict[str, Any] = {
            "snippet": {
                "title": inputs.title[:100],  # YouTube title limit is 100 chars
                "description": inputs.description[:5000],  # Description limit is 5000 chars
                "tags": inputs.tags[:50],
                "categoryId": inputs.category_id,
                "defaultLanguage": "en",
                "defaultAudioLanguage": "en",
            },
            "status": {
                "privacyStatus": inputs.privacy_status,
                "selfDeclaredMadeForKids": False,
            },
        }
        parts = "snippet,status"
        if inputs.localizations:
            body["localizations"] = inputs.localizations
            parts += ",localizations"
        return body, parts

    @staticmethod
    def _execute_resumable_upload(request: _ResumableUploadRequest) -> tuple[Any, str]:
        """Runs the chunked resumable upload loop and returns (video_id, video_url)."""
        from googleapiclient.http import MediaFileUpload

        media = MediaFileUpload(
            str(request.video_path),
            mimetype="video/mp4",
            chunksize=1024 * 1024 * 8,  # 8MB chunks
            resumable=True,
        )
        logger.info(f"Starting resumable upload of '{request.video_path.name}' (Title: {request.title})...")
        req = request.service.videos().insert(part=request.parts, body=request.body, media_body=media)

        response = None
        while response is None:
            status, response = req.next_chunk()
            if status:
                progress = int(status.progress() * 100)
                logger.info(f"Upload progress: {progress}%")

        video_id = response.get("id")
        video_url = f"https://youtu.be/{video_id}"
        logger.info(f"✅ Video uploaded successfully! Video ID: {video_id} ({video_url}) [Status: {request.privacy_status}]")
        return video_id, video_url

    @staticmethod
    def _upload_thumbnail(service: Any, thumbnail_path: Path | None, video_id: Any) -> None:
        """Sets the custom thumbnail when present; failures are swallowed."""
        if thumbnail_path and thumbnail_path.is_file() and video_id:
            try:
                from googleapiclient.http import MediaFileUpload

                thumb_media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
                service.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
                logger.info(f"✅ Custom thumbnail set for video {video_id}")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Could not upload custom thumbnail: {e}")

    def _post_pinned_comment(self, video_id: Any, pinned_comment_text: str | None) -> None:
        """Posts the pinned engagement comment when provided; failures are swallowed."""
        if pinned_comment_text and video_id:
            try:
                self.add_pinned_comment(video_id, pinned_comment_text)
                logger.info(f"✅ Pinned engagement comment posted to video {video_id}")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Could not post pinned comment: {e}")

    @staticmethod
    def _upload_caption_tracks(
        service: Any, caption_tracks: dict[str, Path] | None, video_id: Any
    ) -> None:
        """Uploads each existing .srt caption track; per-track failures are swallowed."""
        if caption_tracks and video_id:
            for lang, srt_p in caption_tracks.items():
                srt_path_obj = Path(srt_p)
                if srt_path_obj.is_file():
                    try:
                        from googleapiclient.http import MediaFileUpload

                        caption_body = {
                            "snippet": {
                                "videoId": video_id,
                                "language": lang,
                                "name": f"{lang.upper()} Subtitles",
                                "isDraft": False,
                            }
                        }
                        caption_media = MediaFileUpload(str(srt_path_obj), mimetype="application/x-subrip")
                        service.captions().insert(
                            part="snippet",
                            body=caption_body,
                            media_body=caption_media,
                        ).execute()
                        logger.info(f"✅ Caption track [{lang}] uploaded successfully for video {video_id}")
                    except Exception as e:  # noqa: BLE001
                        logger.warning(f"Could not upload caption track [{lang}]: {e}")

    def _dry_run_upload(self, inputs: _DryRunInputs) -> dict[str, Any]:
        """Simulates the upload, records the dry-run ledger entry, and returns it."""
        logger.info(f"[DRY-RUN] Simulating upload of '{inputs.video_path.name}' as '{inputs.privacy_status}'")
        simulated_id = f"simulated_yt_{int(time.time())}"
        record = self._build_upload_record(_UploadRecordInputs(
            video_id=simulated_id, video_url=f"https://youtu.be/{simulated_id}", title=inputs.title,
            privacy_status=inputs.privacy_status, video_path=inputs.video_path, is_dry_run=True,
            localizations=inputs.localizations, caption_tracks=inputs.caption_tracks,
            audio_tracks=inputs.audio_tracks, chapters=inputs.chapters,
            allow_audio_remixing=inputs.allow_audio_remixing,
            qc_report=inputs.qc_report, pinned_comment_text=inputs.pinned_comment_text,
        ))
        self.record_upload(record)
        return record

    def upload_video(
        self, video_path: Path, title: str, description: str,
        options: _UploadOptions | None = None, **legacy_kwargs: Any,
    ) -> dict[str, Any]:
        """Uploads a video to YouTube with resumable chunked transfer gated by Compliance QC and Algorithm Booster.

        Preferred form passes an _UploadOptions bundle; legacy keyword arguments
        (tags=, privacy_status=, ...) are still accepted and mapped onto it.
        """
        if options is not None and legacy_kwargs:
            raise TypeError("upload_video: pass either options= or legacy keyword arguments, not both")
        resolved = options if options is not None else _UploadOptions.from_legacy(legacy_kwargs)
        return self._upload_video_with_options(video_path, title, description, resolved)

    def _upload_video_with_options(
        self, video_path: Path, title: str, description: str, opts: _UploadOptions
    ) -> dict[str, Any]:
        if not video_path.exists():
            raise FileNotFoundError(f"Video file to upload does not exist: {video_path}")
        tags = opts.tags or ["documentary", "history", "cold war", "cinema", "untold history"]

        title, description, qc_report = self._run_compliance_gate(_ComplianceGateInputs(
            title=title, description=description, tags=tags, video_path=video_path,
            thumbnail_path=opts.thumbnail_path, skip_qc=opts.skip_qc))
        metadata = _BoosterMetadata(
            chapters=opts.chapters, localizations=opts.localizations,
            audio_tracks=opts.audio_tracks, pinned_comment_text=opts.pinned_comment_text)
        self._apply_algorithm_booster(video_path, title, description, metadata, opts.auto_boost)

        if opts.dry_run:
            return self._dry_run_upload(_DryRunInputs(
                video_path=video_path, title=title, privacy_status=opts.privacy_status,
                localizations=metadata.localizations, caption_tracks=opts.caption_tracks,
                audio_tracks=metadata.audio_tracks, chapters=metadata.chapters,
                pinned_comment_text=metadata.pinned_comment_text,
                allow_audio_remixing=opts.allow_audio_remixing, qc_report=qc_report))

        service = self.get_authenticated_service()
        body, parts = self._build_upload_body(_UploadBodyInputs(
            title=title, description=description, tags=tags, category_id=opts.category_id,
            privacy_status=opts.privacy_status, localizations=metadata.localizations))
        video_id, video_url = self._execute_resumable_upload(_ResumableUploadRequest(
            service=service, video_path=video_path, parts=parts, body=body,
            title=title, privacy_status=opts.privacy_status))
        self._upload_thumbnail(service, opts.thumbnail_path, video_id)
        self._post_pinned_comment(video_id, metadata.pinned_comment_text)
        self._upload_caption_tracks(service, opts.caption_tracks, video_id)

        record = self._build_upload_record(_UploadRecordInputs(
            video_id=video_id, video_url=video_url, title=title, privacy_status=opts.privacy_status,
            video_path=video_path, is_dry_run=False, localizations=metadata.localizations,
            caption_tracks=opts.caption_tracks, audio_tracks=metadata.audio_tracks,
            chapters=metadata.chapters, allow_audio_remixing=opts.allow_audio_remixing,
        ))
        self.record_upload(record)
        return record

    def update_video_privacy(self, video_id: str, new_status: str = "public", dry_run: bool = False) -> bool:
        """The 1-Click Approval Gateway: Transitions an unlisted video to public."""
        if dry_run:
            logger.info(f"[DRY-RUN] Updating privacy for video {video_id} to '{new_status}'")
            return True

        service = self.get_authenticated_service()
        try:
            req = service.videos().update(
                part="status",
                body={"id": video_id, "status": {"privacyStatus": new_status}},
            )
            req.execute()
            logger.info(f"🚀 Video {video_id} successfully changed to '{new_status}'!")
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to update video privacy for {video_id}: {e}")
            return False

    def add_pinned_comment(self, video_id: str, comment_text: str, dry_run: bool = False) -> bool:
        """Adds a top-level comment (e.g. linking to the full video from a Short)."""
        if dry_run:
            logger.info(f"[DRY-RUN] Posting comment on video {video_id}: '{comment_text}'")
            return True

        service = self.get_authenticated_service()
        try:
            body = {
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {"snippet": {"textOriginal": comment_text}},
                }
            }
            service.commentThreads().insert(part="snippet", body=body).execute()
            logger.info(f"✅ Comment posted to video {video_id}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not post comment to {video_id}: {e}")
            return False

    def record_upload(self, record: dict[str, Any]) -> None:
        """Records the upload transaction atomically to history ledger."""
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        history = {}
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception:  # noqa: BLE001
                history = {}

        v_id = record.get("video_id", f"unknown_{int(time.time())}")
        history[v_id] = record

        tmp_hist = self.history_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_hist, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
        tmp_hist.replace(self.history_file)


def main() -> None:
    parser = argparse.ArgumentParser(description="DarkFactory YouTube Data API Publisher")
    parser.add_argument("--video", type=str, required=True, help="Path to MP4 file to upload")
    parser.add_argument("--title", type=str, required=True, help="Video Title")
    parser.add_argument("--description", type=str, default="", help="Video Description")
    parser.add_argument("--thumbnail", type=str, default=None, help="Path to thumbnail JPG")
    parser.add_argument("--privacy", choices=["unlisted", "public", "private"], default="unlisted", help="Privacy status")
    parser.add_argument("--dry-run", action="store_true", help="Simulate upload without actual API requests")
    args = parser.parse_args()

    publisher = YouTubePublisher()
    video_path = Path(args.video)
    thumb_path = Path(args.thumbnail) if args.thumbnail else None

    res = publisher.upload_video(
        video_path=video_path,
        title=args.title,
        description=args.description,
        privacy_status=args.privacy,
        thumbnail_path=thumb_path,
        dry_run=args.dry_run,
    )
    print(f"\nUpload result: {json.dumps(res, indent=2)}")


if __name__ == "__main__":
    main()
