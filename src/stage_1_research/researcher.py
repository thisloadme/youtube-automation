"""Stage 1 topic research orchestrator.

Coordinates research provider (Tavily API or NewsAPI) and LLM-based topic ranking.
"""

from __future__ import annotations

from src.shared.config import AppConfig
from src.shared.config import ResearchConfig
from src.shared.logger import logger
from src.shared.models import Article, ResearchResult


class ResearchProvider:
    """Orchestrates Stage 1: Topic Research."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

        self.tavily_key = config.api_keys.get("TAVILY_API_KEY", "")
        self.newsapi_key = config.api_keys.get("NEWSAPI_KEY", "")
        self.provider = config.research.provider
        self.max_articles = config.research.max_articles
        self.time_window = config.research.time_window
        self.sub_niches = config.general.sub_niches

    def search(self, query: str) -> list[dict]:
        """Execute search via configured provider.

        Args:
            query: Search keywords.

        Returns:
            List of article dicts with title, url, content, source, published_at.
        """
        if self.provider == "tavily":
            from src.stage_1_research.tavily_client import search_tavily
            return search_tavily(query, self.tavily_key, self.max_articles, self.time_window)
        else:
            from src.stage_1_research.newsapi_client import search_newsapi
            return search_newsapi(query, self.newsapi_key, self.max_articles, self.time_window)

    def run(self, llm_call_fn) -> ResearchResult:
        """Run the full research pipeline: search -> rank -> select.

        Args:
            llm_call_fn: Callable to invoke LLM ranking (prompt, system) -> JSON string.

        Returns:
            ResearchResult with selected topic and raw articles.
        """
        logger.info(f"Starting research: provider={self.provider}, window={self.time_window}")

        # Query: recent geopolitics articles
        articles = self._fetch_articles(self.sub_niches)

        if not articles:
            raise RuntimeError("No articles fetched from research provider")

        # LLM rank and select
        from src.stage_1_research.topic_ranker import rank_topics

        result = rank_topics(articles, llm_call_fn)
        selected_topic = result.get("selected_topic", "")

        logger.info(f"Research complete: selected topic = '{selected_topic[:80]}...'", extra={"stage": "research"})

        return ResearchResult(
            selected_topic=selected_topic,
            raw_articles=[Article(**a) for a in articles if a.get("content")],
            source_urls=[a.get("url", "") for a in articles]
        )

    def _fetch_articles(self, sub_niches: list[str]) -> list[dict]:
        """Fetch articles per sub-niche and merge results.

        Args:
            sub_niches: List of sub-niche keywords.

        Returns:
            List of article dicts.
        """
        all_articles: list[dict] = []
        queries = [niche.replace("-", " ") + " geopolitics latest" for niche in sub_niches]

        # Fetch per sub-niche to get diverse coverage
        for query in queries:
            try:
                results = self.search(query)
                all_articles.extend(results)
                if len(all_articles) >= self.max_articles:
                    break
            except Exception as exc:
                logger.warning(f"Search failed for query '{query}': {exc}")
                continue

        # Fallback to alternate provider if primary returned nothing
        if not all_articles:
            fallback = "newsapi" if self.provider == "tavily" else "tavily"
            logger.warning(f"{self.provider} returned no results, trying {fallback}")
            original_provider = self.provider
            self.provider = fallback
            for query in queries:
                try:
                    results = self.search(query)
                    all_articles.extend(results)
                    if len(all_articles) >= self.max_articles:
                        break
                except Exception as exc:
                    logger.warning(f"Fallback search failed for '{query}': {exc}")
                    continue
            self.provider = original_provider

        return all_articles[:self.max_articles]
