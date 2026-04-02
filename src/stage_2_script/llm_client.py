"""LLM client abstraction for Anthropic Claude and Ollama.

Provides a unified interface for calling LLM APIs from script generation stages.
"""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from src.shared.retry import with_retry

DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 0.7


class AnthropicClient:
    """Anthropic Claude API client."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514") -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.anthropic.com/v1/messages"
        self.headers = {
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
            "x-api-key": api_key,
        }

    @with_retry()
    def chat(self, prompt: str, system_message: str = "", max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
        """Send a chat request to Anthropic Claude.

        Args:
            prompt: User message content.
            system_message: System prompt for instructions.
            max_tokens: Maximum tokens to generate.

        Returns:
            Response text from Claude.
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_message:
            payload["system"] = system_message

        response = httpx.post(self.base_url, json=payload, headers=self.headers, timeout=120.0)
        response.raise_for_status()
        data = response.json()
        return data.get("content", [{}])[0].get("text", "")

    def json_chat(self, prompt: str, system_message: str = "", max_tokens: int = DEFAULT_MAX_TOKENS) -> dict:
        """Send chat request and parse JSON response.

        Args:
            prompt: User message content.
            system_message: System prompt for instructions.
            max_tokens: Maximum tokens to generate.

        Returns:
            Parsed JSON response.
        """
        text = self.chat(prompt, system_message, max_tokens)
        return _extract_json(text)


class OllamaClient:
    """Ollama local LLM API client."""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:14b") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    @with_retry()
    def chat(self, prompt: str, system_message: str = "", max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
        """Send a chat request to local Ollama.

        Args:
            prompt: User message content.
            system_message: System prompt for instructions.
            max_tokens: Maximum tokens to generate.

        Returns:
            Response text from local model.
        """
        url = f"{self.base_url}/api/chat"
        messages: list[dict] = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"num_predict": max_tokens, "temperature": DEFAULT_TEMPERATURE},
        }

        response = httpx.post(url, json=payload, timeout=300.0)
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "")

    def json_chat(self, prompt: str, system_message: str = "", max_tokens: int = DEFAULT_MAX_TOKENS) -> dict:
        """Send chat request and parse JSON response.

        Args:
            prompt: User message content.
            system_message: System prompt for instructions.
            max_tokens: Maximum tokens to generate.

        Returns:
            Parsed JSON response.
        """
        text = self.chat(prompt, system_message, max_tokens)
        return _extract_json(text)


def _extract_json(text: str) -> dict:
    """Extract JSON from LLM response text.

    Handles markdown code fences and non-JSON wrapping text.

    Args:
        text: Raw LLM response text.

    Returns:
        Parsed JSON dict.

    Raises:
        ValueError: If no valid JSON can be extracted.
    """
    text = text.strip()

    # 1. Try to parse directly (already stripped)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. Extract from markdown code fences if present
    if "```" in text:
        # Look for the innermost JSON block in markdown
        import re
        # Find all blocks between ```json and ```
        json_blocks = re.findall(r"```(?:json|JSON)?\s*(.*?)\s*```", text, re.DOTALL)
        for block in json_blocks:
            try:
                return json.loads(block.strip())
            except json.JSONDecodeError:
                continue

    # 3. Find the outermost braces { ... }
    brace_start = text.find("{")
    brace_end = text.rfind("}")
    if brace_start >= 0 and brace_end > brace_start:
        candidate = text[brace_start:brace_end + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # 4. Final attempt: look for anything that looks like a JSON object using regex
    # This is a bit more aggressive
    import re
    matches = re.finditer(r"(\{.*\})", text, re.DOTALL)
    for match in reversed(list(matches)): # Try last match first, often where the real JSON is
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            continue

    raise ValueError(f"Failed to extract JSON from LLM response. Response started with: {text[:100]}...")
