"""Stage 5 upload orchestrator: coordinates video upload to YouTube."""

from __future__ import annotations

import os
from datetime import datetime, timezone

from src.shared.config import AppConfig
from src.shared.models import ScriptResult
from src.stage_5_upload.youtube_client import YouTubeClient


class UploadOrchestrator:
    """Orchestrates Stage 5: YouTube upload."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        api_keys = config.api_keys
        self._client = YouTubeClient(
            client_id=api_keys.get("YOUTUBE_CLIENT_ID", config.upload.youtube_client_id),
            client_secret=api_keys.get("YOUTUBE_CLIENT_SECRET", config.upload.youtube_client_secret),
            token_file=config.upload.youtube_token_file,
        )

    def upload(
        self,
        video_path: str,
        script_result: ScriptResult,
        metadata_edits: dict | None = None,
    ) -> dict:
        """Upload a video to YouTube with metadata from script generation.

        Args:
            video_path: Path to the final video file.
            script_result: ScriptResult from Stage 2.
            metadata_edits: Optional metadata overrides (title, description, tags).

        Returns:
            Dict with video_id and upload_status.
        """
        title = (metadata_edits or {}).get("title") or script_result.title
        description = (metadata_edits or {}).get("description") or script_result.description
        tags = (metadata_edits or {}).get("seo_tags") or script_result.seo_tags

        return self._client.upload_video(
            video_path=video_path,
            title=title,
            description=description,
            tags=tags,
            category_id=self._config.upload.category_id,
            visibility=self._config.upload.default_visibility,
        )
