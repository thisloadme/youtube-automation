"""Data models for pipeline stage outputs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class Article(BaseModel):
    """Single article from research source."""

    title: str
    url: str
    content: str
    source: str
    published_at: str


class ResearchResult(BaseModel):
    """Stage 1 output: selected topic + raw articles."""

    selected_topic: str
    raw_articles: list[Article]
    source_urls: list[str]


class EvaluationScores(BaseModel):
    """Quality evaluation scores for a script."""

    hook_strength: int
    curiosity_gap: int
    spoken_naturalness: int
    emotional_pacing: int
    originality: int
    ai_risk: int

    @property
    def total(self) -> int:
        """Total score (lower ai_risk is better, so we invert it)."""
        return (
            self.hook_strength
            + self.curiosity_gap
            + self.spoken_naturalness
            + self.emotional_pacing
            + self.originality
            + (10 - self.ai_risk)
        )


class ScriptResult(BaseModel):
    """Stage 2 output: script and metadata."""

    template_used: str
    angle: str
    title: str
    description: str
    seo_tags: list[str]
    hooks: list[str]
    selected_hook: str
    narration_text: str
    search_keywords: list[str]
    word_count: int
    evaluation_scores: EvaluationScores | None = None
    rewrite_count: int = 0


class PipelineRecord(BaseModel):
    """Full pipeline data model."""

    pipeline_id: str
    created_at: str
    niche: str = "global_geopolitics"
    stage_1_research: ResearchResult | None = None
    stage_2_script: ScriptResult | None = None
    stage_3_production: dict[str, Any] | None = None
    stage_4_review: dict[str, Any] | None = None
    stage_5_upload: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None
