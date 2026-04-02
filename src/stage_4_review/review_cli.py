"""Stage 4 review CLI tool for manual video preview and approval."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from src.shared.constants import STATUS_PENDING_REVIEW
from src.stage_4_review.review_queue import ReviewQueue


def review_cli(review_dir: str = "./review_queue") -> None:
    """Run the CLI review tool.

    Usage:
        python -m src.stage_4_review.review_cli [review_dir]
    """
    queue = ReviewQueue(review_dir)
    pending = queue.get_pending()

    if not pending:
        print("No videos pending review.")
        return

    print(f"\n=== Review Queue ({len(pending)} items) ===")
    for i, pid in enumerate(pending, 1):
        item_dir = Path(review_dir) / pid
        status_path = item_dir / "status.json"
        with open(status_path) as f:
            data = json.load(f)
        video_path = data.get("video_path", "unknown")
        print(f"{i}. [{pid}] -> {video_path}")

    while True:
        print("\nEnter item number (or 'q' to quit): ", end="")
        choice = input().strip()
        if choice.lower() == "q":
            break

        try:
            idx = int(choice) - 1
            pid = pending[idx]
        except (IndexError, ValueError):
            continue

        _review_item(queue, pid, review_dir)


def _review_item(queue: ReviewQueue, pipeline_id: str, review_dir: str) -> None:
    """Review and approve/reject a single video."""
    item_dir = Path(review_dir) / pipeline_id
    status_path = item_dir / "status.json"

    with open(status_path) as f:
        data = json.load(f)

    video_path = data.get("video_path")
    meta_path = item_dir / "pipeline_output.json"
    with open(meta_path) as f:
        metadata = json.load(f)

    # Show metadata for review
    script = metadata.get("stage_2_script", {})
    title = script.get("title", "N/A")
    description = script.get("description", "N/A")
    tags = script.get("seo_tags", [])

    print(f"\n=== Review: {pipeline_id} ===")
    print(f"Video: {video_path}")
    print(f"Title: {title}")
    print(f"Description: {description[:150]}...")
    print(f"Tags: {', '.join(tags)}")

    scores = script.get("evaluation_scores", {})
    total = scores.get("total", "N/A")
    print(f"Quality Score: {total}/60")

    action = input("\nAction [A]pprove / [R]eject: ").strip().lower()
    notes = input("Notes (optional): ").strip()

    if action == "a":
        # Allow metadata edits
        title_edit = input("Edit title (Enter to keep current): ").strip()
        desc_edit = input("Edit description (Enter to keep current): ").strip()
        tags_edit = input("Edit tags (comma-separated, Enter to keep current): ").strip()
        edits: dict | None = {}
        if title_edit:
            edits["title"] = title_edit
        if desc_edit:
            edits["description"] = desc_edit
        if tags_edit:
            edits["seo_tags"] = [t.strip() for t in tags_edit.split(",") if t.strip()]
        if not edits:
            edits = None

        queue.approve(pipeline_id, notes, edits)
        print(f"\nApproved: {pipeline_id}")
    elif action == "r":
        queue.reject(pipeline_id, notes)
        print(f"\nRejected: {pipeline_id}")
    else:
        print("Invalid action.")


if __name__ == "__main__":
    review_dir_arg = sys.argv[1] if len(sys.argv) > 1 else "./review_queue"
    review_cli(review_dir_arg)
