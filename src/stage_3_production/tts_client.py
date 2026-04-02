"""Text-to-Speech client for ElevenLabs (primary) and Edge TTS (fallback)."""

from __future__ import annotations

import asyncio
import os

import edge_tts
import httpx

from src.shared.retry import with_retry
from src.shared.logger import logger


@with_retry()
def generate_elevenlabs(
    text: str,
    api_key: str,
    voice_id: str = "pNInz6obpgDQGcFmaJgB",
    output_path: str = "narration.mp3",
) -> str:
    """Generate narration using ElevenLabs API.

    Args:
        text: The narration text to convert to speech.
        api_key: ElevenLabs API key.
        voice_id: Voice model ID.
        output_path: Path to save the output audio file.

    Returns:
        Absolute path to the generated audio file.
    """
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }

    response = httpx.post(url, json=payload, headers=headers, timeout=120.0)
    response.raise_for_status()

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(response.content)

    logger.info(f"ElevenLabs audio generated: {output_path}")
    return os.path.abspath(output_path)


@with_retry()
def generate_edge_tts(
    text: str,
    voice: str = "en-US-GuyNeural",
    output_path: str = "narration.mp3",
) -> str:
    """Generate narration using free Edge TTS.

    Args:
        text: The narration text to convert to speech.
        voice: Voice name to use.
        output_path: Path to save the output audio file.

    Returns:
        Absolute path to the generated audio file.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    async def _generate() -> str:
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output_path)
        return output_path

    result = asyncio.run(_generate())
    logger.info(f"Edge TTS audio generated: {output_path}")
    return os.path.abspath(result)
