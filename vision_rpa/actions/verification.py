"""Multi-layer verification engine.

Replaces the inline ``_verify`` logic in the action engine with a proper
weighted scoring system that combines template matching, OCR validation,
visual-change detection, cursor accuracy, and state-transition analysis.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

from vision_rpa.perception.base import PerceptionResult
from vision_rpa.perception.ocr_provider import OCRProvider
from vision_rpa.perception.template_provider import TemplateProvider

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class VerificationWeights:
    """Per-action-type weight configuration."""

    template: float = 0.25
    ocr: float = 0.15
    visual_change: float = 0.25
    cursor: float = 0.15
    state_transition: float = 0.20


# Pre-defined weight profiles for different action types
ACTION_WEIGHTS: dict[str, VerificationWeights] = {
    "click": VerificationWeights(template=0.30, ocr=0.10, visual_change=0.25, cursor=0.15, state_transition=0.20),
    "type": VerificationWeights(template=0.15, ocr=0.35, visual_change=0.20, cursor=0.10, state_transition=0.20),
    "submit": VerificationWeights(template=0.20, ocr=0.15, visual_change=0.30, cursor=0.05, state_transition=0.30),
    "scroll": VerificationWeights(template=0.10, ocr=0.05, visual_change=0.50, cursor=0.05, state_transition=0.30),
    "default": VerificationWeights(),
}


@dataclass(slots=True)
class StateTransition:
    """Detected change between two frames."""

    transition_type: str  # "page_load" | "modal" | "text_update" | "element_appear" | "no_change"
    confidence: float
    delta_magnitude: float
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class VerificationResult:
    """Detailed result from the verification engine."""

    passed: bool
    score: float
    strategy: str
    scores: dict[str, float] = field(default_factory=dict)
    match: PerceptionResult | None = None
    state_transition: StateTransition | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "score": round(self.score, 4),
            "strategy": self.strategy,
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "state_transition": self.state_transition.transition_type if self.state_transition else None,
        }


class VerificationEngine:
    """Multi-layer verification system.

    Scoring formula::

        verification_score =
            w1 * template_match_score     (did expected element appear?)
            w2 * ocr_validation_score     (does screen text match expected?)
            w3 * visual_change_score      (did the screen change meaningfully?)
            w4 * cursor_accuracy_score    (is cursor at target position?)
            w5 * state_transition_score   (did UI state change as expected?)
    """

    # Thresholds
    PASS_THRESHOLD: float = 0.45
    VISUAL_CHANGE_MIN_DELTA: float = 4.0
    CURSOR_TOLERANCE: int = 20

    def __init__(
        self,
        template_provider: TemplateProvider | None = None,
        ocr_provider: OCRProvider | None = None,
    ) -> None:
        self._template = template_provider
        self._ocr = ocr_provider

    def verify(
        self,
        *,
        frame_before: np.ndarray,
        frame_after: np.ndarray,
        target_point: tuple[int, int] | None = None,
        cursor_position: tuple[int, int] | None = None,
        verify_templates: list[str] | None = None,
        expected_text: str | None = None,
        expected_transition: str | None = None,
        roi: dict[str, int] | None = None,
        action_type: str = "default",
    ) -> VerificationResult:
        """Run all verification layers and compute weighted score."""

        weights = ACTION_WEIGHTS.get(action_type, ACTION_WEIGHTS["default"])
        scores: dict[str, float] = {}
        match: PerceptionResult | None = None

        # 1. Template match verification
        template_score = 0.0
        if verify_templates and self._template:
            result = self._template.find_best(
                frame_after, verify_templates, roi=roi, threshold=0.5,
            )
            if result is not None:
                template_score = result.confidence
                match = result
        scores["template"] = template_score

        # 2. OCR validation
        ocr_score = 0.0
        if expected_text and self._ocr and self._ocr.is_available():
            found, conf = self._ocr.contains_text(frame_after, expected_text, roi=roi)
            ocr_score = conf if found else 0.0
        scores["ocr"] = ocr_score

        # 3. Visual change detection
        visual_score = self._compute_visual_change(frame_before, frame_after, roi)
        scores["visual_change"] = visual_score

        # 4. Cursor accuracy
        cursor_score = 0.0
        if target_point and cursor_position:
            dist = math.dist(target_point, cursor_position)
            cursor_score = max(0.0, 1.0 - dist / (self.CURSOR_TOLERANCE * 3))
        scores["cursor"] = cursor_score

        # 5. State transition detection
        transition = self._detect_state_transition(frame_before, frame_after, expected_transition)
        state_score = transition.confidence if transition.transition_type != "no_change" else 0.0
        scores["state_transition"] = state_score

        # Weighted fusion
        total = (
            scores["template"] * weights.template
            + scores["ocr"] * weights.ocr
            + scores["visual_change"] * weights.visual_change
            + scores["cursor"] * weights.cursor
            + scores["state_transition"] * weights.state_transition
        )

        # Determine strategy used
        strategy_parts = [k for k, v in scores.items() if v > 0.3]
        strategy = "+".join(strategy_parts) if strategy_parts else "none"

        passed = total >= self.PASS_THRESHOLD

        return VerificationResult(
            passed=passed,
            score=total,
            strategy=strategy,
            scores=scores,
            match=match,
            state_transition=transition,
        )

    # -- visual change --------------------------------------------------------

    def _compute_visual_change(
        self,
        before: np.ndarray,
        after: np.ndarray,
        roi: dict[str, int] | None = None,
    ) -> float:
        """Compute normalized visual difference score (0–1)."""
        b = self._crop_roi(before, roi) if roi else before
        a = self._crop_roi(after, roi) if roi else after

        if b.shape != a.shape:
            return 1.0  # different sizes = definitely changed

        diff = cv2.absdiff(b, a)
        mean_delta = float(diff.mean())

        if mean_delta < self.VISUAL_CHANGE_MIN_DELTA:
            return 0.0

        # Normalize: typical range 4–50 → 0–1
        return min(1.0, mean_delta / 40.0)

    # -- state transition detection -------------------------------------------

    def _detect_state_transition(
        self,
        before: np.ndarray,
        after: np.ndarray,
        expected: str | None = None,
    ) -> StateTransition:
        """Detect what kind of UI state change occurred."""
        diff = cv2.absdiff(before, after)
        mean_delta = float(diff.mean())

        # Large global change → page load or modal
        if mean_delta > 30.0:
            return StateTransition(
                transition_type="page_load",
                confidence=min(1.0, mean_delta / 50.0),
                delta_magnitude=mean_delta,
                details={"expected": expected},
            )

        # Medium change → element appeared or text updated
        if mean_delta > 8.0:
            # Check if change is localized (modal) vs spread out
            gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY) if len(diff.shape) == 3 else diff
            _, thresh = cv2.threshold(gray_diff, 20, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                largest = max(contours, key=cv2.contourArea)
                area_ratio = cv2.contourArea(largest) / (before.shape[0] * before.shape[1])

                if area_ratio > 0.15:
                    return StateTransition(
                        transition_type="modal",
                        confidence=min(1.0, area_ratio * 3),
                        delta_magnitude=mean_delta,
                        details={"contour_area_ratio": area_ratio},
                    )

            return StateTransition(
                transition_type="text_update",
                confidence=min(1.0, mean_delta / 20.0),
                delta_magnitude=mean_delta,
            )

        # Small change → element appear/disappear
        if mean_delta > self.VISUAL_CHANGE_MIN_DELTA:
            return StateTransition(
                transition_type="element_appear",
                confidence=mean_delta / 10.0,
                delta_magnitude=mean_delta,
            )

        return StateTransition(
            transition_type="no_change",
            confidence=0.0,
            delta_magnitude=mean_delta,
        )

    # -- utility --------------------------------------------------------------

    @staticmethod
    def _crop_roi(frame: np.ndarray, roi: dict[str, int]) -> np.ndarray:
        left = int(roi["left"])
        top = int(roi["top"])
        right = left + int(roi["width"])
        bottom = top + int(roi["height"])
        return frame[top:bottom, left:right]
