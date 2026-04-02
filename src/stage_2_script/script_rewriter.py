"""Script rewriter: rewrites a script based on evaluation feedback."""

from __future__ import annotations

from pathlib import Path

from src.shared.constants import TEMPLATE_WORD_COUNTS
from src.shared.logger import logger

PROMPT_FILE = Path(__file__).parent.parent.parent / "prompts" / "script_rewriter.txt"


def rewrite_script(
    script_text: str,
    evaluation_report: dict,
    word_count_target: int = 1200,
    llm_json_fn=None,
) -> dict:
    """Rewrite a script based on evaluation feedback.

    Args:
        script_text: The original narration text.
        evaluation_report: The evaluation result with weak sentences and cuts.
        word_count_target: Target word count for the rewritten script.
        llm_json_fn: Callable that takes (prompt) and returns parsed JSON dict.

    Returns:
        Dict with narration_text, title, description, changes_summary.
    """
    prompt_template = PROMPT_FILE.read_text()
    prompt = prompt_template.format(
        script_text=script_text,
        evaluation_report=str(evaluation_report),
        word_count_target=word_count_target,
    )

    try:
        result = llm_json_fn(prompt)
        logger.info(
            f"Script rewritten: {result.get('changes_summary', 'no summary')}"
        )
        return result
    except Exception as exc:
        logger.error(f"Script rewrite failed: {exc}")
        return {
            "narration_text": script_text,
            "title": "",
            "description": "",
            "changes_summary": "Rewrite failed, kept original",
        }
