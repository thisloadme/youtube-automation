"""LLM-based topic ranking and selection."""

from __future__ import annotations

from src.shared.retry import with_retry
from src.shared.logger import logger

LLM_TOPIC_RANK_PROMPT = """
You are an expert geopolitical analyst and YouTube content strategist.

Given the following articles about current global events, select the SINGLE best topic for a geopolitical YouTube video (8-10 minutes, English audience).

Scoring criteria:
1. Geopolitical significance: How important is this to global affairs?
2. Virality potential: Will people want to share/watch this?
3. Angle availability: Can we find a unique angle or contrarian take?

ARTICLES:
{articles_summary}

Respond in this exact JSON format:
{{
  "selected_topic": "The single best topic (1-2 sentences) for a YouTube video",
  "reason": "Why this topic was chosen (2-3 sentences)"
}}

Focus on topics with clear geopolitical tension, conflict, or second-order effects.
"""


def _format_articles_for_ranking(articles: list[dict]) -> str:
    """Format articles into a single string for LLM ranking."""
    parts = []
    for i, article in enumerate(articles, 1):
        parts.append(
            f"Article {i}:\n"
            f"Title: {article.get('title', '')}\n"
            f"Source: {article.get('source', '')}\n"
            f"URL: {article.get('url', '')}\n"
            f"Content: {article.get('content', '')[:500]}...\n"
        )
    return "\n".join(parts)


def rank_topics(articles: list[dict], llm_call_fn) -> dict:
    """Use LLM to select the best topic from collected articles.

    Args:
        articles: List of article dicts from research stage.
        llm_call_fn: Callable that takes (prompt, system_message) and returns JSON string.

    Returns:
        Dict with selected_topic and reason.
    """
    articles_summary = _format_articles_for_ranking(articles)
    prompt = LLM_TOPIC_RANK_PROMPT.format(articles_summary=articles_summary)
    system_message = "You are an expert geopolitical analyst. Output ONLY valid JSON."

    try:
        import json
        response = llm_call_fn(prompt, system_message)
        result = json.loads(response)
        logger.info(f"Selected topic: {result.get('selected_topic', 'unknown')[:100]}...")
        return result
    except Exception as exc:
        logger.warning(f"LLM topic ranking failed, falling back to first article topic: {exc}")
        fallback_topic = articles[0].get("title", "Unknown topic") if articles else "Unknown topic"
        return {"selected_topic": fallback_topic, "reason": "Fallback: LLM ranking failed"}
