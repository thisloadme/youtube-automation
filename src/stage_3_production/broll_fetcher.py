"""B-Roll fetcher: retrieves royalty-free video clips from Pexels and Pixabay APIs."""

from __future__ import annotations

import os

import httpx

from src.shared.retry import with_retry
from src.shared.logger import logger


@with_retry()
def search_pexels(query: str, api_key: str, per_page: int = 15) -> list[dict]:
    """Search Pexels API for video clips.

    Args:
        query: Search keywords.
        api_key: Pexels API key.
        per_page: Number of results to return.

    Returns:
        List of clip dicts with url, download_url, duration, width, height.
    """
    headers = {"Authorization": api_key}
    response = httpx.get(
        "https://api.pexels.com/videos/search",
        params={"query": query, "per_page": per_page, "orientation": "landscape"},
        headers=headers,
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()

    results = []
    for item in data.get("videos", []):
        video_files = item.get("video_files", [])
        best = _pick_best_hd(video_files)
        if best:
            results.append({
                "url": item.get("url", ""),
                "download_url": best.get("link", ""),
                "duration": item.get("duration", 10),
                "width": item.get("width", 1920),
                "height": item.get("height", 1080),
            })
    return results


def _pick_best_hd(video_files: list[dict]) -> dict | None:
    """Pick the best quality HD video file from multiple options.

    Args:
        video_files: List of video file dicts from Pexels.

    Returns:
        Best video file dict, or None if no HD option found.
    """
    hd_candidates = [f for f in video_files if f.get("width", 0) >= 1280]
    if hd_candidates:
        return max(hd_candidates, key=lambda f: f.get("width", 0))
    return video_files[0] if video_files else None


@with_retry()
def search_pixabay(query: str, api_key: str, per_page: int = 15) -> list[dict]:
    """Search Pixabay API for video clips.

    Args:
        query: Search keywords.
        api_key: Pixabay API key.
        per_page: Number of results to return.

    Returns:
        List of clip dicts with url, download_url, duration, width, height.
    """
    response = httpx.get(
        "https://pixabay.com/api/videos/",
        params={"key": api_key, "q": query, "per_page": per_page, "min_width": 1280},
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()

    results = []
    for item in data.get("hits", []):
        results.append({
            "url": item.get("page_url", ""),
            "download_url": item.get("videos", {}).get("large", {}).get("url", ""),
            "duration": item.get("duration", 10),
            "width": item.get("videos", {}).get("large", {}).get("width", 1920),
            "height": item.get("videos", {}).get("large", {}).get("height", 1080),
        })
    return results


@with_retry(max_retries=2)
def download_clip(download_url: str, output_path: str) -> str:
    """Download a single video clip.

    Args:
        download_url: URL to download from.
        output_path: Path to save the file.

    Returns:
        Absolute path to the downloaded clip.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    response = httpx.get(download_url, follow_redirects=True, timeout=60.0)
    response.raise_for_status()

    with open(output_path, "wb") as f:
        f.write(response.content)

    logger.info(f"Clip downloaded: {output_path}")
    return os.path.abspath(output_path)


def fetch_clips(
    keywords: list[str],
    provider: str,
    api_key: str,
    clip_count: int = 15,
    output_dir: str = "output/broll",
) -> list[str]:
    """Fetch and download B-roll clips based on keywords.

    Args:
        keywords: List of search keywords.
        provider: 'pexels' or 'pixabay'.
        api_key: Provider API key.
        clip_count: Target number of clips.
        output_dir: Directory to save clips.

    Returns:
        List of downloaded clip file paths.
    """
    search_fn = search_pexels if provider == "pexels" else search_pixabay

    downloaded: list[str] = []
    for i, keyword in enumerate(keywords[:clip_count]):
        try:
            results = search_fn(keyword, api_key, per_page=3)
            if results:
                clip_path = os.path.join(output_dir, f"clip_{i+1}.mp4")
                download_clip(results[0]["download_url"], clip_path)
                downloaded.append(clip_path)
            if len(downloaded) >= clip_count:
                break
        except Exception as exc:
            logger.warning(f"Failed to fetch clip for keyword '{keyword}': {exc}")

    logger.info(f"Downloaded {len(downloaded)} clips")
    return downloaded
