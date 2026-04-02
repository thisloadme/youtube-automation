"""Named constants for the YouTube Automation System."""

# AI blacklisted phrases
AI_BLACKLISTED_PHRASES = [
    "In today's rapidly evolving world",
    "In the ever-changing landscape of",
    "Today we're going to talk about",
    "In recent times",
    "On the other hand",
    "Furthermore",
    "It's important to note that",
    "It's worth mentioning",
    "Interestingly enough",
    "Let's dive in",
    "Without further ado",
    "At the end of the day",
    "It goes without saying",
    "In this video, we'll explore",
]

# Evaluation dimensions and thresholds
EVALUATION_DIMENSIONS = {
    "hook_strength": {"min": 7, "weight": 1.0},
    "curiosity_gap": {"min": 6, "weight": 1.0},
    "spoken_naturalness": {"min": 7, "weight": 1.0},
    "emotional_pacing": {"min": 6, "weight": 1.0},
    "originality": {"min": 6, "weight": 1.0},
    "ai_risk": {"max": 3, "weight": 1.0},
}

MIN_TOTAL_QUALITY_SCORE = 40
MAX_REWRITE_ATTEMPTS = 3

# Script template word count targets
TEMPLATE_WORD_COUNTS = {
    "breaking_news": (1200, 1400),
    "contrarian": (1300, 1500),
    "story_driven": (1400, 1600),
}

# YouTube upload category
CATEGORY_ID_NEWS = "25"

# Default visibility
DEFAULT_VISIBILITY = "public"

# API retry settings
MAX_RETRIES = 3
RETRY_BASE_DELAY = 2.0
RETRY_MAX_DELAY = 30.0

# Pipeline status values
STATUS_PENDING_REVIEW = "pending_review"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_PUBLISHED = "published"
