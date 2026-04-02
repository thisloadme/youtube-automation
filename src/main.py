"""Main pipeline orchestrator for YouTube Automation System.

Runs stages 1-4 end-to-end:
  1. Topic Research (Tavily/NewsAPI + LLM ranking)
  2. Script Generation (Angle -> Hook -> Write -> Evaluate -> Rewrite)
  3. Production (TTS -> B-Roll -> Subtitles -> Render)
  4. Review Queue (add for manual review before upload)

Optional Stage 5: YouTube upload (after approval)
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone

from src.shared.config import load_config
from src.shared.logger import logger, timed_stage
from src.shared.models import PipelineRecord
from src.shared.exceptions import StageExecutionError


def run_pipeline(
    auto_upload: bool = False,
    config_path: str | None = None,
) -> dict:
    """Execute the full automation pipeline.

    Args:
        auto_upload: If True, also run Stage 5 (upload approved videos).
        config_path: Optional custom config path.

    Returns:
        Pipeline result as dict.
    """
    config = load_config(config_path)
    pipeline_id = str(uuid.uuid4())
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_dir = os.path.join(config.general.output_dir, date_str, pipeline_id)
    os.makedirs(output_dir, exist_ok=True)

    notifier = _build_notifier(config)

    logger.info(f"Pipeline {pipeline_id[:8]} started, output: {output_dir}")
    record = PipelineRecord(
        pipeline_id=pipeline_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        niche=config.general.niche,
    )
    errors: list[str] = []

    # ---- Stage 1: Research ----
    try:
        with timed_stage("topic_research"):
            from src.stage_1_research.researcher import ResearchProvider
            llm_client = _build_llm_client(config)
            researcher = ResearchProvider(config)
            research_result = researcher.run(
                llm_call_fn=lambda p, s: llm_client.json_chat(p, s)
            )
            record.stage_1_research = research_result
            logger.info(f"Topic selected: {research_result.selected_topic[:80]}...")
    except Exception as exc:
        errors.append(f"Stage 1 research failed: {exc}")
        logger.error(f"Stage 1 failed: {exc}")
        record.metadata = {"errors": errors}
        _save_pipeline_record(output_dir, record)
        _notify_failure(notifier, pipeline_id, errors, config)
        return {"pipeline_id": pipeline_id, "status": "failed", "errors": errors}

    # ---- Stage 2: Script Generation ----
    try:
        with timed_stage("script_generation"):
            from src.stage_2_script.script_generator import generate_script
            script_result = generate_script(research_result, config, llm_client)
            record.stage_2_script = script_result
            logger.info(
                f"Script generated: template={script_result.template_used}, "
                f"words={script_result.word_count}, "
                f"score={script_result.evaluation_scores.total if script_result.evaluation_scores else 'N/A'}"
            )
    except Exception as exc:
        errors.append(f"Stage 2 script generation failed: {exc}")
        logger.error(f"Stage 2 failed: {exc}")
        record.metadata = {"errors": errors}
        _save_pipeline_record(output_dir, record)
        _notify_failure(notifier, pipeline_id, errors, config)
        return {"pipeline_id": pipeline_id, "status": "failed", "errors": errors}

    # ---- Stage 3: Production ----
    try:
        with timed_stage("production"):
            from src.stage_3_production.producer import ProductionOrchestrator
            producer = ProductionOrchestrator(config, pipeline_id, date_str)
            production_result = producer.run(script_result)
            record.stage_3_production = production_result
            logger.info(
                f"Production complete: video={production_result.get('final_video', 'unknown')}"
            )
    except Exception as exc:
        errors.append(f"Stage 3 production failed: {exc}")
        logger.error(f"Stage 3 failed: {exc}")
        record.metadata = {"errors": errors}
        _save_pipeline_record(output_dir, record)
        _notify_failure(notifier, pipeline_id, errors, config)
        return {"pipeline_id": pipeline_id, "status": "failed", "errors": errors}

    # ---- Stage 4: Review Queue ----
    try:
        with timed_stage("review_queue"):
            from src.stage_4_review.review_queue import ReviewQueue
            review_queue = ReviewQueue(config.review.review_dir)
            pipeline_data = record.model_dump() if hasattr(record, "model_dump") else record.dict()
            video_path = production_result["final_video"]
            status_path = review_queue.add(pipeline_id, video_path, pipeline_data)
            record.stage_4_review = {
                "video_path": video_path,
                "status": "pending_review",
                "review_status_file": status_path,
            }
            logger.info(f"Added to review queue: {pipeline_id}")

            if config.review.notify_on_ready:
                notifier.send(
                    f"New video ready for review: {script_result.title}\n"
                    f"Pipeline: {pipeline_id[:8]}"
                )
    except Exception as exc:
        errors.append(f"Stage 4 review queue failed: {exc}")
        logger.error(f"Stage 4 failed: {exc}")
        record.metadata = {"errors": errors}
        _save_pipeline_record(output_dir, record)
        _notify_failure(notifier, pipeline_id, errors, config)
        return {"pipeline_id": pipeline_id, "status": "failed", "errors": errors}

    # ---- Stage 5: Upload approved videos (if auto_upload) ----
    if auto_upload:
        try:
            with timed_stage("upload"):
                from src.stage_5_upload.uploader import UploadOrchestrator
                upload_result = _upload_approved(config, review_queue)
                if upload_result:
                    record.stage_5_upload = upload_result
                    logger.info(f"Upload complete: {upload_result.get('video_id', 'unknown')}")
        except Exception as exc:
            errors.append(f"Stage 5 upload failed: {exc}")
            logger.error(f"Stage 5 failed: {exc}")

    # ---- Save pipeline record ----
    _save_pipeline_record(output_dir, record)

    logger.info(f"Pipeline {pipeline_id[:8]} complete. Video ready for review.")
    return {
        "pipeline_id": pipeline_id,
        "status": "pending_review",
        "video_path": video_path,
        "title": script_result.title,
        "score": script_result.evaluation_scores.total if script_result.evaluation_scores else "N/A",
    }


def upload_approved(config_path: str | None = None) -> list[dict]:
    """Upload all approved videos from the review queue to YouTube.

    Args:
        config_path: Optional custom config path.

    Returns:
        List of upload result dicts.
    """
    config = load_config(config_path)
    from src.stage_4_review.review_queue import ReviewQueue

    review_queue = ReviewQueue(config.review.review_dir)
    return _upload_approved(config, review_queue)


def _upload_approved(config, review_queue) -> list[dict]:
    """Find and upload all approved videos from the review queue.

    Args:
        config: AppConfig instance.
        review_queue: ReviewQueue instance.

    Returns:
        List of upload result dicts.
    """
    from src.stage_5_upload.uploader import UploadOrchestrator
    from src.shared.models import ScriptResult

    uploader = UploadOrchestrator(config)
    approved = review_queue.get_approved()
    results = []

    for pipeline_id in approved:
        item_dir = review_queue.review_dir / pipeline_id
        status_path = item_dir / "status.json"

        with open(status_path) as f:
            status_data = json.load(f)

        video_path = status_data.get("video_path", "")
        metadata_edits = status_data.get("metadata_edits")

        meta_path = item_dir / "pipeline_output.json"
        with open(meta_path) as f:
            metadata = json.load(f)

        script_data = metadata.get("stage_2_script", {})
        script_result = ScriptResult(**script_data)

        try:
            upload_data = uploader.upload(video_path, script_result, metadata_edits)
            results.append(upload_data)
            logger.info(f"Uploaded {pipeline_id}: {upload_data.get('video_id', '')}")
        except Exception as exc:
            logger.error(f"Failed to upload {pipeline_id}: {exc}")

    return results


def _build_notifier(config):
    """Build notification service from config.

    Args:
        config: AppConfig instance.

    Returns:
        NotificationService instance.
    """
    from src.shared.notifier import build_notifier
    return build_notifier(config)


def _notify_failure(notifier, pipeline_id: str, errors: list[str], config) -> None:
    """Send failure notification if enabled.

    Args:
        notifier: NotificationService instance.
        pipeline_id: Pipeline run ID.
        errors: List of error messages.
        config: AppConfig instance.
    """
    if config.notification.enabled:
        try:
            error_summary = "\n".join(errors[:3])
            notifier.send(
                f"Pipeline {pipeline_id[:8]} FAILED:\n{error_summary}"
            )
        except Exception:
            pass


def _build_llm_client(config):
    """Create the LLM client based on config provider.

    Args:
        config: AppConfig instance.

    Returns:
        AnthropicClient or OllamaClient instance.
    """
    from src.stage_2_script.llm_client import AnthropicClient, OllamaClient
    api_keys = config.api_keys
    if config.script.provider == "anthropic":
        api_key = api_keys.get("ANTHROPIC_API_KEY", config.script.anthropic_api_key)
        if not api_key:
            raise StageExecutionError("ANTHROPIC_API_KEY not set")
        return AnthropicClient(api_key, config.script.anthropic_model)
    else:
        return OllamaClient(config.script.ollama_base_url, config.script.ollama_model)


def _save_pipeline_record(output_dir: str, record: PipelineRecord) -> None:
    """Persist the pipeline record as JSON.

    Args:
        output_dir: Directory to save the record.
        record: The pipeline data model.
    """
    record_path = os.path.join(output_dir, "pipeline_output.json")
    data = record.model_dump() if hasattr(record, "model_dump") else record.dict()
    with open(record_path, "w") as f:
        json.dump(data, f, indent=2)
    logger.info(f"Pipeline record saved: {record_path}")


if __name__ == "__main__":
    auto_upload_flag = "--upload" in sys.argv
    run_pipeline(auto_upload=auto_upload_flag)
