"""Review queue management and CLI tool for manual video review."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.shared.constants import STATUS_APPROVED, STATUS_PENDING_REVIEW, STATUS_REJECTED, STATUS_PUBLISHED
from src.shared.logger import logger


@dataclass
class ReviewItem:
    """Single item in the review queue."""

    pipeline_id: str
    video_path: str
    script_path: str
    metadata_path: str
    status: str = STATUS_PENDING_REVIEW
    reviewed_at: str | None = None
    reviewer_notes: str | None = None
    metadata_edits: dict[str, Any] | None = None


class ReviewQueue:
    """Manages the review queue for generated videos."""

    def __init__(self, review_dir: str = "./review_queue") -> None:
        self.review_dir = Path(review_dir)
        self.review_dir.mkdir(parents=True, exist_ok=True)

    def add(self, pipeline_id: str, video_path: str, metadata: dict) -> str:
        """Add a video to the review queue.

        Args:
            pipeline_id: Unique pipeline run ID.
            video_path: Path to the final video file.
            metadata: Pipeline output JSON data.

        Returns:
            Path to the review metadata file.
        """
        item_dir = self.review_dir / pipeline_id
        item_dir.mkdir(parents=True, exist_ok=True)

        status_data = {
            "pipeline_id": pipeline_id,
            "video_path": video_path,
            "status": STATUS_PENDING_REVIEW,
            "reviewed_at": None,
            "reviewer_notes": None,
            "metadata_edits": {},
        }

        # Save metadata
        meta_path = item_dir / "pipeline_output.json"
        with open(meta_path, "w") as f:
            json.dump(metadata, f, indent=2)
        Path(item_dir / "video_link.txt").write_text(video_path)

        status_path = item_dir / "status.json"
        with open(status_path, "w") as f:
            json.dump(status_data, f, indent=2)

        logger.info(f"Video added to review queue: {pipeline_id}")
        return str(status_path)

    def approve(self, pipeline_id: str, notes: str = "", metadata_edits: dict | None = None) -> None:
        """Approve a video for publishing.

        Args:
            pipeline_id: The pipeline run ID.
            notes: Optional reviewer notes.
            metadata_edits: Any edits to metadata (title, description, tags).
        """
        self._update_status(pipeline_id, STATUS_APPROVED, notes, metadata_edits)
        logger.info(f"Video approved: {pipeline_id}")

    def reject(self, pipeline_id: str, notes: str = "") -> None:
        """Reject a video with notes.

        Args:
            pipeline_id: The pipeline run ID.
            notes: Reason for rejection.
        """
        self._update_status(pipeline_id, STATUS_REJECTED, notes)
        logger.info(f"Video rejected: {pipeline_id}. Reason: {notes}")

    def get_pending(self) -> list[str]:
        """Get list of pipeline IDs pending review.

        Returns:
            List of pipeline IDs with pending_review status.
        """
        pending = []
        for item_dir in self.review_dir.iterdir():
            status_path = item_dir / "status.json"
            if status_path.exists():
                with open(status_path) as f:
                    data = json.load(f)
                if data.get("status") == STATUS_PENDING_REVIEW:
                    pending.append(data["pipeline_id"])
        return pending

    def get_approved(self) -> list[str]:
        """Get list of pipeline IDs that are approved but not yet published.

        Returns:
            List of approved pipeline IDs.
        """
        approved = []
        for item_dir in self.review_dir.iterdir():
            if not item_dir.is_dir():
                continue
            status_path = item_dir / "status.json"
            if status_path.exists():
                with open(status_path) as f:
                    data = json.load(f)
                if data.get("status") == STATUS_APPROVED:
                    approved.append(data["pipeline_id"])
        return approved

    def mark_published(self, pipeline_id: str) -> None:
        """Mark a video as published after successful upload.

        Args:
            pipeline_id: The pipeline run ID.
        """
        self._update_status(pipeline_id, STATUS_PUBLISHED)
        logger.info(f"Video marked as published: {pipeline_id}")

    def _update_status(
        self,
        pipeline_id: str,
        status: str,
        notes: str | None = None,
        metadata_edits: dict | None = None,
    ) -> None:
        """Update the status of a review item.

        Args:
            pipeline_id: The pipeline run ID.
            status: New status value.
            notes: Reviewer notes.
            metadata_edits: Metadata edits to apply.
        """
        from datetime import datetime, timezone
        status_path = self.review_dir / pipeline_id / "status.json"
        if not status_path.exists():
            raise FileNotFoundError(f"No review item found for {pipeline_id}")

        with open(status_path) as f:
            data = json.load(f)

        data["status"] = status
        data["reviewed_at"] = datetime.now(timezone.utc).isoformat()
        if notes:
            data["reviewer_notes"] = notes
        if metadata_edits:
            existing_edits = data.get("metadata_edits") or {}
            existing_edits.update(metadata_edits)
            data["metadata_edits"] = existing_edits

        with open(status_path, "w") as f:
            json.dump(data, f, indent=2)
