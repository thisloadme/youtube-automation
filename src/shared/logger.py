"""Structured JSON logger for pipeline stages."""

import json
import logging
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator


class StructuredFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.module,
            "message": record.getMessage(),
        }
        if hasattr(record, "stage"):
            log_data["stage"] = record.stage
        if hasattr(record, "duration_seconds"):
            log_data["duration_seconds"] = record.duration_seconds
        if record.exc_info and record.exc_info[0]:
            log_data["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_data)


logger = logging.getLogger("yt_automate")
handler = logging.StreamHandler()
handler.setFormatter(StructuredFormatter())
logger.addHandler(handler)
logger.setLevel(logging.INFO)


@contextmanager
def timed_stage(stage_name: str) -> Generator[None, None, None]:
    """Context manager that logs stage duration."""
    start = time.monotonic()
    logger.info("Starting stage: %s", stage_name, extra={"stage": stage_name})
    try:
        yield
    except Exception as exc:
        duration = time.monotonic() - start
        logger.error(
            "Stage %s failed after %.1fs: %s",
            stage_name, duration, exc,
            extra={"stage": stage_name, "duration_seconds": round(duration, 1)},
        )
        raise
    duration = time.monotonic() - start
    logger.info(
        "Stage %s completed in %.1fs",
        stage_name, duration,
        extra={"stage": stage_name, "duration_seconds": round(duration, 1)},
    )
