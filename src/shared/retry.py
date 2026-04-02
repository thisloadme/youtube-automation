"""Retry utility with exponential backoff."""

import time
from functools import wraps
from typing import Callable, TypeVar

from src.shared.constants import MAX_RETRIES, RETRY_BASE_DELAY, RETRY_MAX_DELAY

T = TypeVar("T")


def with_retry(max_retries: int = MAX_RETRIES, base_delay: float = RETRY_BASE_DELAY, max_delay: float = RETRY_MAX_DELAY):
    """Decorator that retries a function call with exponential backoff."""

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = base_delay
            last_exc: Exception | None = None

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    last_exc = exc
                    if attempt == max_retries - 1:
                        raise
                    time.sleep(delay)
                    delay = min(delay * 2, max_delay)

            raise last_exc  # type: ignore[misc]

        return wrapper
    return decorator
