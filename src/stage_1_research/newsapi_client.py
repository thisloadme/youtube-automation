"""NewsAPI client for fallback news search."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from src.shared.retry import with_retry


@with_retry()
def search_newsapi(query: str, api_key: str, max_articles: int = 10, time_window: str = "24h") -> list[dict]:
    """Search NewsAPI for recent articles.

    Args:
        query: Search keywords.
        api_key: NewsAPI key.
        max_articles: Maximum number of results to return.
        time_window: Time filter ('24h' or '7d').

    Returns:
        List of article dicts with title, url, content, source, published_at.
    """
    now = datetime.now(timezone.utc)
    if time_window == "24h":
        from_date = now - timedelta(days=1)
    elif time_window == "7d":
        from_date = now - timedelta(days=7)
    else:
        from_date = now - timedelta(days=1)

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "apiKey": api_key,
        "pageSize": max_articles,
        "sortBy": "publishedAt",
        "language": "en",
        "from": from_date.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    response = httpx.get(url, params=params, timeout=30.0)
    response.raise_for_status()
    data = response.json()

    results = []
    for item in data.get("articles", []):
        if item.get("content"):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "source": item.get("source", {}).get("name", "newsapi"),
                "published_at": item.get("publishedAt", ""),
            })

    return results
