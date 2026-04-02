"""YouTube Data API v3 client with OAuth 2.0 authentication."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from src.shared.constants import CATEGORY_ID_NEWS, DEFAULT_VISIBILITY
from src.shared.logger import logger

YOUTUBE_UPLOAD_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


class YouTubeClient:
    """YouTube Data API v3 client with OAuth management."""

    def __init__(
        self,
        client_id: str = "",
        client_secret: str = "",
        token_file: str = "./secrets/youtube_token.json",
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.token_file = Path(token_file)
        self._credentials: Credentials | None = None
        self._service: Any = None

    @property
    def credentials(self) -> Credentials | None:
        """Load or refresh OAuth credentials."""
        if self._credentials is not None:
            return self._credentials

        creds = None
        if self.token_file.exists():
            creds = Credentials.from_authorized_user_file(
                str(self.token_file), scopes=YOUTUBE_UPLOAD_SCOPES
            )

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self._save_token(creds)
            logger.info("OAuth token refreshed")

        self._credentials = creds
        return creds

    def authenticate(self, client_secrets_file: str | None = None) -> None:
        """Run OAuth 2.0 flow (first-time authentication).

        Args:
            client_secrets_file: Path to client_secrets_*.json from Google Cloud Console.
        """
        if not client_secrets_file:
            raise ValueError("client_secrets_file is required for first-time authentication")

        flow = InstalledAppFlow.from_client_secrets_file(
            client_secrets_file, scopes=YOUTUBE_UPLOAD_SCOPES
        )
        creds = flow.run_local_server(port=8080)
        self._credentials = creds
        self._save_token(creds)
        logger.info("OAuth authentication complete. Token saved.")

    def _save_token(self, creds: Credentials) -> None:
        """Persist OAuth token to disk."""
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(creds.to_json())
        os.chmod(str(self.token_file), 0o600)  # Restrict permissions

    @property
    def service(self) -> Any:
        """Initialize the YouTube Data API v3 service with current credentials."""
        if self._service is not None:
            return self._service

        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = self.credentials
        if not creds or not creds.valid:
            raise RuntimeError(
                "OAuth credentials not configured. "
                "Run authenticate(client_secrets_file='path/to/client_secret.json') first."
            )

        self._service = build(
            "youtube", "v3",
            credentials=creds,
            cache_discovery=False,
        )
        return self._service

    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: list[str],
        category_id: str = CATEGORY_ID_NEWS,
        visibility: str = DEFAULT_VISIBILITY,
    ) -> dict:
        """Upload a video to YouTube.

        Args:
            video_path: Path to the MP4 file.
            title: Video title.
            description: Video description.
            tags: SEO tags (max 15 recommended).
            category_id: YouTube category ID.
            visibility: 'public' or 'scheduled'.

        Returns:
            Dict with video_id, title, upload_status.
        """
        service = self.service
        from googleapiclient.http import MediaFileUpload

        privacy = "public" if visibility == "public" else "scheduled"

        body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags[:15],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy,
            },
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=8 * 1024 * 1024,
        )

        request = service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        logger.info(f"Uploading video: {title}")
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                progress = status.progress() * 100
                logger.info(f"Upload progress: {progress:.1f}%")

        video_id = response.get("id", "")
        logger.info(
            f"Upload complete: video ID = {video_id}, "
            f"title = {response.get('snippet', {}).get('title', title)}"
        )

        return {
            "video_id": video_id,
            "title": response.get("snippet", {}).get("title", title),
            "upload_status": "success",
            "privacy": privacy,
        }
