"""Script generator orchestrator: runs the full prompt chain from angle selection to final script."""

from __future__ import annotations

from src.shared.config import AppConfig
from src.shared.constants import MAX_REWRITE_ATTEMPTS, MIN_TOTAL_QUALITY_SCORE, TEMPLATE_WORD_COUNTS
from src.shared.logger import logger, timed_stage
from src.shared.models import EvaluationScores, ScriptResult
from src.stage_2_script.angle_selector import select_angle
from src.stage_2_script.hook_writer import generate_hooks, select_best_hook
from src.stage_2_script.script_evaluator import evaluate_script
from src.stage_2_script.script_rewriter import rewrite_script
from src.stage_2_script.script_writer import write_script


def _build_llm_callers(llm_client):
    """Create prompt and json caller functions from an LLM client.

    Args:
        llm_client: AnthropicClient or OllamaClient instance.

    Returns:
        Tuple of (json_fn) where json_fn(prompt) -> parsed dict.
    """
    def json_fn(prompt: str) -> dict:
        return llm_client.json_chat(prompt)

    return json_fn


def generate_script(research_result, config: AppConfig, llm_client) -> ScriptResult:
    """Run the full script generation pipeline.

    Steps:
    1. Select angle
    2. Generate hooks
    3. Write script using template
    4. Evaluate quality
    5. Rewrite if quality below threshold (up to max attempts)

    Args:
        config: Application configuration.
        research_result: ResearchResult from Stage 1.
        llm_client: LLM client instance (Anthropic or Ollama).

    Returns:
        ScriptResult with all fields populated.
    """
    topic = research_result.selected_topic
    article_context = "\n\n".join(
        f"{a.title}: {a.content}" for a in research_result.raw_articles
    )
    json_fn = _build_llm_callers(llm_client)

    with timed_stage("angle_selection"):
        angle_result = select_angle(topic, article_context, json_fn)
        selected_angle = angle_result.get("selected_angle", config.script.default_template)
        angle_desc = angle_result.get("angle_description", "")

    with timed_stage("hook_generation"):
        hooks = generate_hooks(topic, angle_desc, json_fn)
        selected_hook = select_best_hook(hooks)

    target_min, target_max = TEMPLATE_WORD_COUNTS.get(
        selected_angle, TEMPLATE_WORD_COUNTS["breaking_news"]
    )
    word_count_target = (target_min + target_max) // 2

    with timed_stage("script_writing"):
        script_data = write_script(
            topic=topic,
            angle_desc=angle_desc,
            selected_hook=selected_hook,
            article_context=article_context,
            template=selected_angle,
            llm_json_fn=json_fn,
        )

    narration = script_data.get("narration_text", "")
    rewrite_count = 0

    # Evaluate and potentially rewrite (loop up to max attempts)
    with timed_stage("script_evaluation"):
        eval_result = evaluate_script(narration, json_fn)

    while not eval_result.get("passes_quality_threshold", False) and rewrite_count < MAX_REWRITE_ATTEMPTS:
        with timed_stage("script_rewrite"):
            rewrite_result = rewrite_script(
                script_text=narration,
                evaluation_report=eval_result,
                word_count_target=word_count_target,
                llm_json_fn=json_fn,
            )
            narration = rewrite_result.get("narration_text", narration)
            rewrite_count += 1
            logger.info(f"Rewrite #{rewrite_count} complete")

        with timed_stage("re_evaluation"):
            eval_result = evaluate_script(narration, json_fn)

    scores = EvaluationScores(
        hook_strength=eval_result.get("hook_strength", 5),
        curiosity_gap=eval_result.get("curiosity_gap", 5),
        spoken_naturalness=eval_result.get("spoken_naturalness", 5),
        emotional_pacing=eval_result.get("emotional_pacing", 5),
        originality=eval_result.get("originality", 5),
        ai_risk=eval_result.get("ai_risk", 5),
    )

    logger.info(
        f"Script generation complete: template={selected_angle}, "
        f"words={len(narration.split())}, score={scores.total}, "
        f"rewrites={rewrite_count}"
    )

    return ScriptResult(
        template_used=selected_angle,
        angle=angle_desc,
        title=script_data.get("title", ""),
        description=script_data.get("description", ""),
        seo_tags=script_data.get("seo_tags", []),
        hooks=hooks,
        selected_hook=selected_hook,
        narration_text=narration,
        search_keywords=script_data.get("search_keywords", []),
        word_count=len(narration.split()),
        evaluation_scores=scores,
        rewrite_count=rewrite_count,
    )
