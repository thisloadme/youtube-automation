"""Video renderer: combines B-roll clips, audio narration, and burned subtitles.

Uses FFmpeg to produce the final 1080p H.264 MP4.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from src.stage_3_production.subtitle_generator import _hex_to_ass
from src.shared.logger import logger


def _get_clip_duration(clip_path: str) -> float:
    """Get duration of a single clip in seconds using ffprobe.

    Args:
        clip_path: Path to the video file.

    Returns:
        Duration in seconds, or 0.0 if undetectable.
    """
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", clip_path],
            capture_output=True, text=True, timeout=30,
        )
        return float(result.stdout.strip())
    except (subprocess.TimeoutExpired, ValueError, FileNotFoundError):
        return 0.0


def _trim_clips_to_duration(
    clip_paths: list[str],
    target_duration: float,
    output_dir: str,
) -> list[str]:
    """Trim and distribute clips to match the target audio duration.

    Each clip is trimmed proportionally so the total matches target_duration.
    Clips are looped if there aren't enough to fill the duration.

    Args:
        clip_paths: List of original clip file paths.
        target_duration: Target total duration in seconds.
        output_dir: Directory for trimmed clip files.

    Returns:
        List of trimmed clip file paths.
    """
    trimmed: list[str] = []
    if not clip_paths:
        return trimmed

    total_clip_duration = sum(_get_clip_duration(c) for c in clip_paths)
    if total_clip_duration == 0:
        return clip_paths

    # Calculate duration per clip proportionally
    remaining = target_duration
    clip_idx = 0

    while remaining > 0.5:
        clip_path = clip_paths[clip_idx % len(clip_paths)]
        clip_duration = _get_clip_duration(clip_path)
        if clip_duration <= 0:
            clip_idx += 1
            continue

        clip_target = min(clip_duration, remaining)

        # Only trim if clip is longer than needed
        if clip_target < clip_duration - 0.5:
            out_path = os.path.join(output_dir, f"trimmed_{len(trimmed)+1}.mp4")
            cmd = [
                "ffmpeg", "-y",
                "-i", clip_path,
                "-t", str(clip_target),
                "-c:v", "libx264", "-preset", "ultrafast",
                "-c:a", "aac", "-pix_fmt", "yuv420p",
                out_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                logger.warning(f"Failed to trim clip {clip_path}: {result.stderr}")
                trimmed.append(clip_path)
            else:
                trimmed.append(out_path)
        else:
            trimmed.append(clip_path)

        remaining -= clip_target
        clip_idx += 1

    return trimmed


def concatenate_clips(clip_paths: list[str], output_path: str = "broll_concat.mp4") -> str:
    """Concatenate B-roll clips into a single video file.

    All clips are first normalized to the same resolution and codec.

    Args:
        clip_paths: List of paths to B-roll clip files.
        output_path: Path for the concatenated output.

    Returns:
        Absolute path to the concatenated video.
    """
    # Normalize all clips to same format first
    normalized_paths = []
    norm_dir = os.path.dirname(output_path) or tempfile.gettempdir()
    os.makedirs(norm_dir, exist_ok=True)

    for i, clip in enumerate(clip_paths):
        norm_path = os.path.join(norm_dir, f"norm_{i+1}.mp4")
        cmd = [
            "ffmpeg", "-y",
            "-i", clip,
            "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080",
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-ar", "44100", "-ac", "2",
            "-pix_fmt", "yuv420p",
            "-r", "30",
            norm_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            normalized_paths.append(norm_path)
        else:
            logger.warning(f"Failed to normalize clip {clip}: {result.stderr[:200]}")

    if not normalized_paths:
        raise RuntimeError("No clips could be normalized for concatenation")

    concat_file = output_path + ".txt"
    with open(concat_file, "w") as f:
        for clip in normalized_paths:
            f.write(f"file '{os.path.abspath(clip)}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_file,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        output_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        logger.error(f"FFmpeg concat failed: {result.stderr}")
        raise RuntimeError(f"Clip concatenation failed: {result.stderr}")

    # Clean up intermediates
    os.unlink(concat_file)
    for norm_path in normalized_paths:
        if norm_path != output_path and Path(norm_path).exists():
            Path(norm_path).unlink()

    logger.info(f"Concatenated {len(clip_paths)} clips into {output_path}")
    return os.path.abspath(output_path)


def render_video(
    audio_path: str,
    clip_paths: list[str],
    srt_path: str | None = None,
    output_path: str = "final_video.mp4",
    font_size: int = 24,
    font_color: str = "#FFFFFF",
    outline_color: str = "#000000",
) -> str:
    """Render the final video: clips + audio + optional burned subtitles.

    Args:
        audio_path: Path to the narration audio file.
        clip_paths: List of B-roll clip paths.
        srt_path: Path to the SRT file (optional).
        output_path: Path for the final output.
        font_size: Subtitle font size.
        font_color: Subtitle text color.
        outline_color: Subtitle outline color.

    Returns:
        Absolute path to the final rendered video.
    """
    # Get audio duration for clip distribution
    audio_duration = _get_clip_duration(audio_path)

    # Trim and distribute clips to match audio duration
    trim_dir = os.path.join(os.path.dirname(output_path) or tempfile.gettempdir(), "trimmed")
    os.makedirs(trim_dir, exist_ok=True)
    trimmed_clips = _trim_clips_to_duration(clip_paths, audio_duration, trim_dir) if audio_duration > 0 else clip_paths

    # Concatenate normalized clips
    concat_path = concatenate_clips(trimmed_clips)

    # Build FFmpeg command
    vf_parts = [
        "scale=1920:1080:force_original_aspect_ratio=increase",
        "crop=1920:1080",
    ]

    if srt_path:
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
            f"OutlineColour={_hex_to_ass(outline_color)},"
            f"BorderStyle=3,Outline=2,Shadow=1'"
        )
        vf_parts.append(subtitle_filter)

    vf = ",".join(vf_parts)

    cmd = [
        "ffmpeg", "-y",
        "-i", concat_path,
        "-i", audio_path,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-vf", vf,
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-pix_fmt", "yuv420p",
        output_path,
    ]

    logger.info(f"Rendering video: {os.path.basename(concat_path)} + {os.path.basename(audio_path)}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

    # Clean up intermediate files
    if Path(concat_path).exists():
        Path(concat_path).unlink()

    if result.returncode != 0:
        logger.error(f"FFmpeg render failed: {result.stderr}")
        raise RuntimeError(f"Video rendering failed: {result.stderr}")

    final_size = os.path.getsize(output_path) / (1024 * 1024)
    logger.info(f"Final video rendered: {output_path} ({final_size:.1f} MB)")
    return os.path.abspath(output_path)
