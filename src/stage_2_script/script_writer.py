"""Script writer: generates full YouTube scripts using template-based prompts."""

from __future__ import annotations

from pathlib import Path

from src.shared.constants import TEMPLATE_WORD_COUNTS
from src.shared.logger import logger

PROMPTS_DIR = Path(__file__).parent.parent.parent / "prompts"

TEMPLATE_PROMPT_MAP = {
    "breaking_news": "script_writer_breaking_news.txt",
    "contrarian": "script_writer_contrarian.txt",
    "story_driven": "script_writer_story_driven.txt",
}


def write_script(
    topic: str,
    angle_desc: str,
    selected_hook: str,
    article_context: str,
    template: str,
    llm_json_fn,
) -> dict:
    """Write a full YouTube script using the selected template.

    Args:
        topic: The selected topic.
        angle_desc: Angle description from selector.
        selected_hook: The chosen opening hook.
        article_context: Raw article context for factual grounding.
        template: Template name (breaking_news, contrarian, story_driven).
        llm_json_fn: Callable that takes (prompt) and returns parsed JSON dict.

    Returns:
        Dict with title, description, seo_tags, narration_text, search_keywords.
    """
    prompt_filename = TEMPLATE_PROMPT_MAP.get(template, "script_writer_breaking_news.txt")
    prompt_file = PROMPTS_DIR / prompt_filename

    if not prompt_file.exists():
        logger.error(f"Prompt file not found: {prompt_file}. Using breaking_news template.")
        prompt_file = PROMPTS_DIR / "script_writer_breaking_news.txt"

    prompt_template = prompt_file.read_text()
    prompt = prompt_template.format(
        topic=topic,
        angle=angle_desc,
        hook=selected_hook,
        article_context=article_context[:3000],
    )

    try:
        result = llm_json_fn(prompt)
        text = result.get("narration_text", "")
        if not text:
            raise ValueError("LLM returned empty narration_text")
        
        word_count = len(text.split())
        logger.info(
            f"Script written: template={template}, "
            f"words={word_count}, "
            f"title={result.get('title', '')[:60]}..."
        )
        return {
            "title": result.get("title", f"The Truth about {topic}"),
            "description": result.get("description", f"Analysis of {topic} from a {angle_desc} perspective."),
            "seo_tags": result.get("seo_tags", [topic, "geopolitics"]),
            "narration_text": text,
            "search_keywords": result.get("search_keywords", [topic]),
            "word_count": word_count,
        }
    except Exception as exc:
        logger.error(f"Script writing failed for template {template}: {exc}")
        # Fallback to a very minimal script so the pipeline can at least try to proceed
        fallback_text = f"{selected_hook}\n\nThis is a deep dive into {topic}. We are looking at this through the lens of {angle_desc}. [LLM Failed to generate full script context]"
        return {
            "title": f"The {topic} Report",
            "description": f"Breaking down {topic}.",
            "seo_tags": [topic, "geopolitics"],
            "narration_text": fallback_text,
            "search_keywords": [topic],
            "word_count": len(fallback_text.split()),
        }
