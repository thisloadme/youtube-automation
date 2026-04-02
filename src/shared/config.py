"""Configuration loader and validator."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, field_validator

load_dotenv()


class GeneralConfig(BaseModel):
    niche: str = "global_geopolitics"
    sub_niches: list[str] = ["us-china", "middle-east", "nato-russia", "brics", "trade-war", "elections"]
    language: str = "en"
    daily_video_count: int = 1
    output_dir: str = "./output"
    archive_retention_days: int = 30


class ResearchConfig(BaseModel):
    provider: str = "tavily"
    tavily_api_key: str = ""
    newsapi_key: str = ""
    time_window: str = "24h"
    max_articles: int = 10

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        if v not in ("tavily", "newsapi"):
            raise ValueError(f"Invalid research provider: {v}")
        return v


class ScriptConfig(BaseModel):
    provider: str = "anthropic"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    ollama_model: str = "qwen2.5:14b"
    ollama_base_url: str = "http://localhost:11434"
    default_template: str = "breaking_news"
    min_quality_score: int = 40
    max_rewrite_attempts: int = 3
    word_count_target: int = 1400
    target_duration_minutes: int = 9

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        if v not in ("anthropic", "ollama"):
            raise ValueError(f"Invalid script provider: {v}")
        return v

    @field_validator("default_template")
    @classmethod
    def validate_template(cls, v: str) -> str:
        valid = ("breaking_news", "contrarian", "story_driven")
        if v not in valid:
            raise ValueError(f"Invalid template: {v}. Must be one of {valid}")
        return v


class AudioConfig(BaseModel):
    provider: str = "elevenlabs"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "pNInz6obpgDQGcFmaJgB"
    edge_tts_voice: str = "en-US-GuyNeural"
    audio_bitrate: str = "128k"


class VisualConfig(BaseModel):
    provider: str = "pexels"
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    clip_count: int = 15
    min_clip_duration: int = 5
    resolution: str = "1920x1080"


class SubtitleConfig(BaseModel):
    enabled: bool = True
    whisper_model: str = "base"
    burn_in: bool = True
    font_size: int = 24
    font_color: str = "#FFFFFF"
    outline_color: str = "#000000"


class ReviewConfig(BaseModel):
    enabled: bool = True
    notify_on_ready: bool = True
    review_dir: str = "./review_queue"


class UploadConfig(BaseModel):
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_token_file: str = "./secrets/youtube_token.json"
    default_visibility: str = "public"
    category_id: str = "25"


class NotificationConfig(BaseModel):
    enabled: bool = True
    provider: str = "telegram"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""


class AppConfig(BaseModel):
    general: GeneralConfig = GeneralConfig()
    research: ResearchConfig = ResearchConfig()
    script: ScriptConfig = ScriptConfig()
    audio: AudioConfig = AudioConfig()
    visual: VisualConfig = VisualConfig()
    subtitle: SubtitleConfig = SubtitleConfig()
    review: ReviewConfig = ReviewConfig()
    upload: UploadConfig = UploadConfig()
    notification: NotificationConfig = NotificationConfig()

    @property
    def api_keys(self) -> dict[str, str]:
        """Return a mapping of all API keys from environment or config."""
        return {
            "TAVILY_API_KEY": self.research.tavily_api_key or os.environ.get("TAVILY_API_KEY", ""),
            "NEWSAPI_KEY": self.research.newsapi_key or os.environ.get("NEWSAPI_KEY", ""),
            "ANTHROPIC_API_KEY": self.script.anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY", ""),
            "ELEVENLABS_API_KEY": self.audio.elevenlabs_api_key or os.environ.get("ELEVENLABS_API_KEY", ""),
            "PEXELS_API_KEY": self.visual.pexels_api_key or os.environ.get("PEXELS_API_KEY", ""),
            "PIXABAY_API_KEY": self.visual.pixabay_api_key or os.environ.get("PIXABAY_API_KEY", ""),
            "YOUTUBE_CLIENT_ID": os.environ.get("YOUTUBE_CLIENT_ID", self.upload.youtube_client_id),
            "YOUTUBE_CLIENT_SECRET": os.environ.get("YOUTUBE_CLIENT_SECRET", self.upload.youtube_client_secret),
            "TELEGRAM_BOT_TOKEN": self.notification.telegram_bot_token or os.environ.get("TELEGRAM_BOT_TOKEN", ""),
            "TELEGRAM_CHAT_ID": self.notification.telegram_chat_id or os.environ.get("TELEGRAM_CHAT_ID", ""),
        }


def _resolve_env_vars(value: str) -> str:
    """Resolve ${ENV_VAR} patterns from environment."""
    if value.startswith("${") and value.endswith("}"):
        env_name = value[2:-1]
        return os.environ.get(env_name, "")
    return value


def load_config(path: str | None = None) -> AppConfig:
    """Load configuration from YAML file with env var resolution."""
    config_path = Path(path) if path else Path(__file__).parent.parent.parent / "config.yaml"

    if not config_path.exists():
        return AppConfig()

    with open(config_path) as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    def _resolve(data: dict) -> dict:
        result = {}
        for key, value in data.items():
            if isinstance(value, dict):
                result[key] = _resolve(value)
            elif isinstance(value, str):
                result[key] = _resolve_env_vars(value)
            else:
                result[key] = value
        return result

    resolved = _resolve(raw)
    return AppConfig(
        general=GeneralConfig(**resolved.get("general", {})),
        research=ResearchConfig(**resolved.get("research", {})),
        script=ScriptConfig(**resolved.get("script", {})),
        audio=AudioConfig(**resolved.get("audio", {})),
        visual=VisualConfig(**resolved.get("visual", {})),
        subtitle=SubtitleConfig(**resolved.get("subtitle", {})),
        review=ReviewConfig(**resolved.get("review", {})),
        upload=UploadConfig(**resolved.get("upload", {})),
        notification=NotificationConfig(**resolved.get("notification", {})),
    )
