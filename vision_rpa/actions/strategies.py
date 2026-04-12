"""Adaptive retry strategies and multi-candidate ranking."""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any

from vision_rpa.perception.base import PerceptionResult
from vision_rpa.perception.fusion import FusedCandidate

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RetryState:
    """Tracks retry history for a single action."""

    attempt: int = 0
    max_attempts: int = 3
    base_delay: float = 0.3
    threshold_decay: float = 0.06
    roi_expansion: float = 1.5
    original_threshold: float = 0.82
    original_roi: dict[str, int] | None = None
    history: list[dict[str, Any]] = field(default_factory=list)

    @property
    def exhausted(self) -> bool:
        return self.attempt >= self.max_attempts

    @property
    def current_threshold(self) -> float:
        """Threshold decreases with each retry (e.g. 0.82 → 0.76 → 0.70)."""
        return max(0.4, self.original_threshold - self.attempt * self.threshold_decay)

    @property
    def delay(self) -> float:
        """Exponential backoff with jitter."""
        base = self.base_delay * (2 ** self.attempt)
        jitter = random.uniform(0, base * 0.3)
        return min(base + jitter, 3.0)

    def current_roi(self, frame_shape: tuple[int, ...]) -> dict[str, int] | None:
        """Expand ROI on each retry."""
        if self.original_roi is None or self.attempt == 0:
            return self.original_roi
        roi = dict(self.original_roi)
        expansion = self.roi_expansion ** self.attempt
        fh, fw = frame_shape[:2]
        cx = roi["left"] + roi["width"] // 2
        cy = roi["top"] + roi["height"] // 2
        new_w = int(roi["width"] * expansion)
        new_h = int(roi["height"] * expansion)
        roi["left"] = max(0, cx - new_w // 2)
        roi["top"] = max(0, cy - new_h // 2)
        roi["width"] = min(new_w, fw - roi["left"])
        roi["height"] = min(new_h, fh - roi["top"])
        return roi

    def record(self, success: bool, details: dict[str, Any] | None = None) -> None:
        self.history.append({
            "attempt": self.attempt,
            "success": success,
            "threshold": self.current_threshold,
            "delay": self.delay,
            **(details or {}),
        })
        self.attempt += 1


class AdaptiveRetry:
    """Adaptive retry strategy with threshold decay & ROI expansion.

    Instead of fixed retries, each attempt:
    - Lowers the detection threshold
    - Expands the search ROI
    - Adds exponential backoff with jitter
    - Can switch perception source (template → AI → full scan)
    """

    def create_state(
        self,
        retries: int = 3,
        threshold: float = 0.82,
        roi: dict[str, int] | None = None,
    ) -> RetryState:
        return RetryState(
            max_attempts=retries,
            original_threshold=threshold,
            original_roi=roi,
        )

    def should_retry(self, state: RetryState) -> bool:
        return not state.exhausted

    def wait(self, state: RetryState) -> None:
        delay = state.delay
        if delay > 0:
            time.sleep(delay)


class CandidateRanker:
    """Ranks multiple detection candidates for best-pick selection.

    Considers:
    - Fused confidence score (primary)
    - Number of contributing sources (more = better)
    - Spatial consistency with context
    - Historical position preference
    """

    def rank(
        self,
        candidates: list[FusedCandidate],
        *,
        preferred_position: tuple[int, int] | None = None,
        position_weight: float = 0.1,
    ) -> list[FusedCandidate]:
        """Return candidates sorted best-first."""
        if not candidates:
            return []

        scored: list[tuple[float, FusedCandidate]] = []
        for c in candidates:
            score = c.fused_score

            # Bonus for multi-source agreement
            source_bonus = len(c.contributing_sources) * 0.03
            score += source_bonus

            # Position preference (closer to last known position = better)
            if preferred_position is not None:
                import math

                dist = math.dist(c.result.center, preferred_position)
                pos_penalty = min(dist / 500.0, 0.15) * position_weight
                score -= pos_penalty

            scored.append((score, c))

        scored.sort(key=lambda t: t[0], reverse=True)
        return [c for _, c in scored]

    def best(
        self,
        candidates: list[FusedCandidate],
        **kwargs: Any,
    ) -> FusedCandidate | None:
        """Return the single best candidate or ``None``."""
        ranked = self.rank(candidates, **kwargs)
        return ranked[0] if ranked else None


class AnchorValidator:
    """Validates that a detected anchor is stable before acting.

    Re-detects the anchor after a short delay and checks drift. This
    prevents acting on transient detections (e.g. during page load).
    """

    def __init__(self, drift_tolerance: int = 12, confirmation_delay: float = 0.1) -> None:
        self.drift_tolerance = drift_tolerance
        self.confirmation_delay = confirmation_delay

    def validate(
        self,
        first: PerceptionResult,
        second: PerceptionResult | None,
    ) -> bool:
        """Check that *second* detection confirms *first*."""
        if second is None:
            return False
        dx = abs(first.center[0] - second.center[0])
        dy = abs(first.center[1] - second.center[1])
        return dx <= self.drift_tolerance and dy <= self.drift_tolerance
