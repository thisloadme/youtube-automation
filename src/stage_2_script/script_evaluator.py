"""Script evaluator: audits a generated script against quality metrics.

Returns scores and identifies weak sentences that need rewriting.
"""

from __future__ import annotations

from pathlib import Path

from src.shared.constants import AI_BLACKLISTED_PHRASES, MIN_TOTAL_QUALITY_SCORE
from src.shared.logger import logger

PROMPT_FILE = Path(__file__).parent.parent.parent / "prompts" / "script_evaluator.txt"


def _detect_blacklisted_phrases(script_text: str) -> list[dict]:
    """Detect AI blacklisted phrases in the script text.

    Args:
        script_text: The narration text to check.

    Returns:
        List of dicts with phrase and sentence context.
    """
    found = []
    lower_text = script_text.lower()
    for phrase in AI_BLACKLISTED_PHRASES:
        if phrase.lower() in lower_text:
            idx = lower_text.index(phrase.lower())
            start = max(0, idx - 50)
            end = min(len(script_text), idx + len(phrase) + 50)
            context = script_text[start:end].strip()
            found.append({"phrase": phrase, "context": context})
    return found


def evaluate_script(script_text: str, llm_json_fn) -> dict:
    """Evaluate a script against 6 quality dimensions.

    Args:
        script_text: The full narration text to evaluate.
        llm_json_fn: Callable that takes (prompt) and returns parsed JSON dict.

    Returns:
        Dict with scores, weak_sentences, cuts_suggested, passes_quality_threshold.
    """
    prompt_template = PROMPT_FILE.read_text()
    prompt = prompt_template.format(script_text=script_text)

    try:
        result = llm_json_fn(prompt)
        total = result.get("total", 0)
        passes = total >= MIN_TOTAL_QUALITY_SCORE
        logger.info(
            f"Script evaluation: total={total}, "
            f"ai_risk={result.get('ai_risk', 'N/A')}, "
            f"passes={passes}"
        )
        result["passes_quality_threshold"] = passes

        # Inject blacklist detection results
        blacklist_found = _detect_blacklisted_phrases(script_text)
        result["blacklisted_phrases_found"] = blacklist_found
        if blacklist_found:
            logger.warning(f"Found {len(blacklist_found)} blacklisted AI phrases in script")

        return result
    except Exception as exc:
        logger.error(f"Script evaluation failed: {exc}")
        return {
            "hook_strength": 5,
            "curiosity_gap": 5,
            "spoken_naturalness": 5,
            "emotional_pacing": 5,
            "originality": 5,
            "ai_risk": 5,
            "total": 30,
            "passes_quality_threshold": False,
            "weak_sentences": [],
            "cuts_suggested": [],
            "overall_verdict": "NEEDS_REWRITE",
            "blacklisted_phrases_found": _detect_blacklisted_phrases(script_text),
        }
