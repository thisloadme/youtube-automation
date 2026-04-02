"""Hook writer: generates opening hooks for a YouTube video.

Produces 5 hook options, one is auto-selected or used by the script writer.
"""

from __future__ import annotations

import random
from pathlib import Path

from src.shared.logger import logger

PROMPT_FILE = Path(__file__).parent.parent.parent / "prompts" / "hook_writer.txt"


def generate_hooks(topic: str, angle: str, llm_json_fn) -> list[str]:
    """Generate 5 opening hooks for a YouTube video.

    Args:
        topic: The selected topic from research stage.
        angle: The angle description from angle selector.
        llm_json_fn: Callable that takes (prompt) and returns parsed JSON dict.

    Returns:
        List of up to 5 hook strings. At least 1 will be returned.
    """
    prompt_template = PROMPT_FILE.read_text()
    prompt = prompt_template.format(
        topic=topic,
        angle=angle,
    )

    try:
        result = llm_json_fn(prompt)
        hooks = result.get("hooks", [])
        if hooks:
            logger.info(f"Generated {len(hooks)} hooks")
            return hooks
        raise ValueError("LLM returned empty hooks")
    except Exception as exc:
        logger.warning(f"LLM hook generation failed, using fallback: {exc}")
        fallback = [f"What you're about to hear about {topic} is not what most people think."]
        return fallback


def select_best_hook(hooks: list[str], auto: bool = True) -> str:
    """Select a hook from the generated list.

    Args:
        hooks: List of hook strings.
        auto: If True, auto-select (first). If False, random.

    Returns:
        Selected hook string.
    """
    if not hooks:
        return ""
    if auto:
        return hooks[0]
    return random.choice(hooks)
