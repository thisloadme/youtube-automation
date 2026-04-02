"""Angle selector: chooses the optimal video angle from the available templates.

Templates: breaking_news, contrarian, story_driven.
"""

from __future__ import annotations

from pathlib import Path

from src.shared.logger import logger

PROMPT_FILE = Path(__file__).parent.parent.parent / "prompts" / "angle_selector.txt"


def select_angle(topic: str, article_context: str, llm_json_fn) -> dict:
    """Select the best angle for a YouTube video.

    Args:
        topic: The selected topic from research stage.
        article_context: Article context to inform the angle choice.
        llm_json_fn: Callable that takes (prompt) and returns parsed JSON dict.

    Returns:
        Dict with selected_angle, angle_description, and reason.
    """
    prompt_template = PROMPT_FILE.read_text()
    prompt = prompt_template.format(topic=topic, article_context=article_context[:2000])

    try:
        result = llm_json_fn(prompt)
        logger.info(f"Angle selected: {result.get('selected_angle', 'unknown')}")
        return result
    except Exception as exc:
        logger.warning(f"LLM angle selection failed, using breaking_news default: {exc}")
        return {
            "selected_angle": "breaking_news",
            "angle_description": f"Breaking news explainer about {topic}",
            "reason": "Fallback: LLM angle selection failed",
        }
