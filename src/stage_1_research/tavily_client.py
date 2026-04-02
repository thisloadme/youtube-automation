"""Tavily API client for AI-focused news search."""

from __future__ import annotations

import httpx

from src.shared.retry import with_retry


@with_retry()
def search_tavily(query: str, api_key: str, max_articles: int = 10, time_window: str = "24h") -> list[dict]:
    """Search Tavily API for recent articles.

    Args:
        query: Search keywords.
        api_key: Tavily API key.
        max_articles: Maximum number of results to return.
        time_window: Time filter (e.g. '24h', '7d').

    Returns:
        List of article dicts with title, url, content, source, published_at.
    """
    url = "https://api.tavily.com/search"
    headers = {
        "Content-Type": "application/json",
    }
    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": "advanced",
        "max_results": max_articles,
        "include_content": True,
        "days": 1 if time_window == "24h" else 7,
    }

    response = httpx.post(url, json=payload, headers=headers, timeout=30.0)
    response.raise_for_status()
    data = response.json()

    results = []
    for item in data.get("results", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "content": item.get("content", ""),
            "source": item.get("source", "tavily"),
            "published_at": item.get("published_date", item.get("publishedAt", "")),
        })

    return results
