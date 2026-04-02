"""Stage 3 production orchestrator: audio, visuals, subtitle, and rendering."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone

from src.shared.config import AppConfig
from src.shared.logger import logger, timed_stage
from src.shared.models import ScriptResult


class ProductionOrchestrator:
    """Orchestrates Stage 3: Audio + Visual + Rendering."""

    def __init__(self, config: AppConfig, pipeline_id: str, date_str: str | None = None) -> None:
        self._config = config
        self.pipeline_id = pipeline_id
        self.date_str = date_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.output_dir = os.path.join(config.general.output_dir, self.date_str)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "broll"), exist_ok=True)

    def run(self, script_result: ScriptResult) -> dict:
        """Run the full production pipeline.

        Args:
            script_result: ScriptResult from Stage 2.

        Returns:
            Dict with audio_file, subtitle_file, broll_clips, final_video paths.
        """
        narration = script_result.narration_text
        keywords = script_result.search_keywords
        api_keys = self._config.api_keys
        date_dir = os.path.join(self.output_dir)

        # Step 1: Generate audio
        audio_path = self._generate_audio(narration, api_keys, date_dir)

        # Step 2: Generate subtitles
        srt_path = self._generate_subtitles(audio_path, date_dir)

        # Step 3: Fetch B-roll
        clip_paths = self._fetch_broll(keywords, api_keys, date_dir)

        if not clip_paths:
            raise RuntimeError("No B-roll clips fetched")

        # Step 4: Render final video
        video_path = self._render(audio_path, clip_paths, srt_path, date_dir)

        audio_duration = _get_media_duration(audio_path)
        video_duration = _get_media_duration(video_path)

        return {
            "audio_file": audio_path,
            "audio_duration_seconds": audio_duration,
            "subtitle_file": srt_path,
            "broll_clips": clip_paths,
            "final_video": video_path,
            "video_resolution": "1920x1080",
            "video_duration_seconds": video_duration,
        }

    def _generate_audio(self, text: str, api_keys: dict, output_dir: str) -> str:
        """Generate narration audio (ElevenLabs primary, Edge TTS fallback)."""
        from src.stage_3_production.tts_client import generate_edge_tts, generate_elevenlabs

        audio_path = os.path.join(output_dir, "narration.mp3")

        provider = self._config.audio.provider
        try:
            if provider == "elevenlabs":
                api_key = api_keys.get("ELEVENLABS_API_KEY", "")
                if not api_key:
                    raise ValueError("Missing ELEVENLABS_API_KEY")
                return generate_elevenlabs(
                    text, api_key, self._config.audio.elevenlabs_voice_id, audio_path
                )
        except Exception as exc:
            logger.warning(f"ElevenLabs failed, falling back to Edge TTS: {exc}")

        return generate_edge_tts(
            text, self._config.audio.edge_tts_voice, audio_path
        )

    def _generate_subtitles(self, audio_path: str, output_dir: str) -> str:
        """Generate SRT from audio using Whisper."""
        from src.stage_3_production.subtitle_generator import generate_srt

        if not self._config.subtitle.enabled:
            logger.info("Subtitles disabled, skipping")
            return ""

        srt_path = os.path.join(output_dir, "subtitles.srt")
        return generate_srt(
            audio_path, srt_path, model=self._config.subtitle.whisper_model
        )

    def _fetch_broll(self, keywords: list[str], api_keys: dict, output_dir: str) -> list[str]:
        """Fetch B-roll clips from Pexels/Pixabay."""
        from src.stage_3_production.broll_fetcher import fetch_clips

        provider = self._config.visual.provider
        api_key = api_keys.get("PEXELS_API_KEY" if provider == "pexels" else "PIXABAY_API_KEY", "")

        if not api_key:
            raise ValueError(f"Missing {provider.upper()}_API_KEY")

        broll_dir = os.path.join(output_dir, "broll")
        return fetch_clips(
            keywords, provider, api_key,
            clip_count=self._config.visual.clip_count,
            output_dir=broll_dir,
        )

    def _render(
        self, audio_path: str, clip_paths: list[str], srt_path: str | None, output_dir: str
    ) -> str:
        """Render the final video."""
        from src.stage_3_production.video_renderer import render_video

        video_path = os.path.join(output_dir, "final_video.mp4")
        return render_video(
            audio_path=audio_path,
            clip_paths=clip_paths,
            srt_path=srt_path if self._config.subtitle.enabled else None,
            resolution=self._config.visual.resolution,
            output_path=video_path,
            font_size=self._config.subtitle.font_size,
            font_color=self._config.subtitle.font_color,
            outline_color=self._config.subtitle.outline_color,
        )


def _get_media_duration(file_path: str) -> float:
    """Get media file duration in seconds using FFprobe.

    Args:
        file_path: Path to audio or video file.

    Returns:
        Duration in seconds, or 0.0 if undetectable.
    """
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", file_path],
            capture_output=True, text=True, timeout=30,
        )
        return float(result.stdout.strip())
    except (subprocess.TimeoutExpired, ValueError, FileNotFoundError):
        return 0.0
