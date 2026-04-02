"""Subtitle generator: uses Whisper to create SRT files from audio."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from src.shared.logger import logger


def generate_srt(
    audio_path: str,
    output_path: str = "subtitles.srt",
    model: str = "base",
) -> str:
    """Generate SRT subtitle file from audio using Whisper.

    Args:
        audio_path: Path to the input audio file.
        output_path: Path to save the output SRT file.
        model: Whisper model size (tiny, base, small, medium, large).

    Returns:
        Absolute path to the generated SRT file.
    """
    import whisper

    model_obj = whisper.load_model(model)
    result = model_obj.transcribe(audio_path)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        for i, segment in enumerate(result.get("segments", []), 1):
            start = _format_timestamp(segment["start"])
            end = _format_timestamp(segment["end"])
            text = segment["text"].strip()
            f.write(f"{i}\n{start} --> {end}\n{text}\n\n")

    logger.info(f"SRT file generated: {output_path} ({len(result.get('segments', []))} segments)")
    return os.path.abspath(output_path)


def burn_subtitles(
    video_path: str,
    srt_path: str,
    output_path: str = "final_video.mp4",
    font_size: int = 24,
    font_color: str = "#FFFFFF",
    outline_color: str = "#000000",
) -> str:
    """Burn subtitles into video using FFmpeg.

    Args:
        video_path: Path to the input video (with B-roll).
        srt_path: Path to the SRT file.
        output_path: Path for the final output video.
        font_size: Subtitle font size.
        font_color: Subtitle text color (hex).
        outline_color: Subtitle outline color (hex).

    Returns:
        Absolute path to the output video with burned-in subtitles.
    """
    # Escape special characters for FFmpeg subtitle filter
    srt_escaped = (
        srt_path
        .replace("\\", "/")
        .replace(":", r"\\:")
        .replace("'", r"\\'")
    )
    subtitle_filter = (
        f"subtitles='{srt_escaped}':"
        f"force_style='FontSize={font_size},"
        f"PrimaryColour={_hex_to_ass(font_color)},"
        f"OutlineColour={_hex_to_ass(outline_color)},BorderStyle=3,Outline=2,Shadow=1'"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", subtitle_filter,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "192k",
        output_path,
    ]

    logger.info(f"Burning subtitles: {' '.join(cmd[:6])}...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error(f"FFmpeg subtitle burn failed: {result.stderr}")
        raise RuntimeError(f"Subtitle burn failed: {result.stderr}")

    logger.info(f"Final video with subtitles saved: {output_path}")
    return os.path.abspath(output_path)


def _format_timestamp(seconds: float) -> str:
    """Format seconds to SRT timestamp format: HH:MM:SS,mmm."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _hex_to_ass(hex_color: str) -> str:
    """Convert hex color to ASS subtitle color format (AABBGGRR)."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return "&H00FFFFFF"
    r = hex_color[0:2]
    g = hex_color[2:4]
    b = hex_color[4:6]
    return f"&H00{b}{g}{r}"
