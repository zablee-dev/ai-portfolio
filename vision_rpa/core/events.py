"""Typed event definitions for the automation platform.

Every event carries a typed ``event_type``, optional ``confidence`` and
``source`` from the perception layer, and structured ``metadata`` for
observability / replay.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventType(str, Enum):
    """Canonical event types emitted by the system."""

    # Lifecycle
    RUN_STARTED = "run_started"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"

    # Steps
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    STEP_SKIPPED = "step_skipped"

    # Perception
    DETECT_STARTED = "detect_started"
    DETECT_COMPLETED = "detect_completed"
    DETECT_FAILED = "detect_failed"

    # Actions
    ACTION_CLICK = "action_click"
    ACTION_TYPE = "action_type"
    ACTION_SCROLL = "action_scroll"
    ACTION_HOTKEY = "action_hotkey"

    # Verification
    VERIFICATION_PASSED = "verification_passed"
    VERIFICATION_FAILED = "verification_failed"

    # Self-healing
    HEALING_TRIGGERED = "healing_triggered"
    HEALING_COMPLETED = "healing_completed"

    # Metrics
    METRICS_UPDATE = "metrics_update"

    # Control
    PAUSE = "pause"
    RESUME = "resume"
    MANUAL_OVERRIDE = "manual_override"

    # State
    STATE_CHANGED = "state_changed"

    # Data
    CSV_EXPORTED = "csv_exported"

    # Legacy compatibility
    STEP_START = "step_started"
    STEP_COMPLETE = "step_completed"


@dataclass(slots=True)
class Event:
    """Structured event emitted through the event bus."""

    event_type: str  # EventType value or any custom string
    payload: dict[str, Any]
    confidence: float = 0.0
    source: str = ""
    bbox: tuple[int, int, int, int] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    ts: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d.get("bbox"):
            d["bbox"] = list(d["bbox"])
        return d
