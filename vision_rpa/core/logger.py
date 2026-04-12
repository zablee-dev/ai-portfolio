"""Structured JSON logging with correlation IDs and performance timing."""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generator


class JSONFormatter(logging.Formatter):
    """Emit log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "ts": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Attach extra context if present
        for key in ("run_id", "step_id", "row_id", "correlation_id", "duration_ms"):
            value = getattr(record, key, None)
            if value is not None:
                log_entry[key] = value

        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, default=str)


def setup_logging(
    log_file: str | Path | None = None,
    level: int = logging.INFO,
) -> None:
    """Configure the root logger with JSON formatting.

    - Console: coloured human-readable (non-JSON) for dev friendliness.
    - File: structured JSON for machine consumption.
    """
    root = logging.getLogger()
    root.setLevel(level)

    # Remove existing handlers (avoid duplicates on re-init)
    root.handlers.clear()

    # Console handler — human-readable
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(logging.Formatter(
        "\033[90m%(asctime)s\033[0m %(levelname)-5s \033[36m%(name)s\033[0m  %(message)s",
        datefmt="%H:%M:%S",
    ))
    root.addHandler(console)

    # File handler — JSON
    if log_file is not None:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(str(path), encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(JSONFormatter())
        root.addHandler(file_handler)


@dataclass
class RunContext:
    """Carries correlation IDs through a single automation run."""

    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    step_id: str | None = None
    row_id: int | None = None

    def as_extra(self) -> dict[str, Any]:
        extra: dict[str, Any] = {"run_id": self.run_id, "correlation_id": self.run_id}
        if self.step_id:
            extra["step_id"] = self.step_id
        if self.row_id is not None:
            extra["row_id"] = self.row_id
        return extra

    def get_logger(self, name: str) -> logging.LoggerAdapter:
        return logging.LoggerAdapter(logging.getLogger(name), self.as_extra())


@contextmanager
def timed(logger_: logging.Logger | logging.LoggerAdapter, message: str, **extra: Any) -> Generator[dict[str, Any], None, None]:
    """Context manager that logs *message* with duration on exit.

    Usage::

        with timed(logger, "template matching"):
            result = engine.find(...)
    """
    context: dict[str, Any] = {}
    start = time.perf_counter()
    try:
        yield context
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        context["duration_ms"] = duration_ms
        logger_.info("%s (%.1f ms)", message, duration_ms, extra={"duration_ms": duration_ms, **extra})
