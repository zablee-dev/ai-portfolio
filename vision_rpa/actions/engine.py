"""Action engine — perceive → reason → decide → act → verify → adapt.

This is an upgraded version of the original engine that integrates:
- :class:`PerceptionFusion` for multi-source detection
- :class:`VerificationEngine` for weighted multi-layer verification
- :class:`AdaptiveRetry` for intelligent retry with threshold decay
- :class:`CandidateRanker` for multi-match candidate selection
- Event emission at every phase for real-time observability
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterable

import cv2
import pyautogui

from vision_rpa.actions.strategies import AdaptiveRetry, CandidateRanker, AnchorValidator, RetryState
from vision_rpa.actions.verification import VerificationEngine, VerificationResult
from vision_rpa.capture.screen_capture import ScreenCapture
from vision_rpa.perception.base import PerceptionResult, PerceptionSource
from vision_rpa.perception.fusion import FusedCandidate, PerceptionFusion
from vision_rpa.platform.input import InputPlatformAdapter, build_input_adapter
from vision_rpa.vision.matcher import VisionEngine
from vision_rpa.vision.models import MatchResult

logger = logging.getLogger(__name__)

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


@dataclass(slots=True)
class ActionVerification:
    """Legacy-compatible verification result."""
    success: bool
    match: MatchResult | None = None
    strategy: str = "none"
    verification: VerificationResult | None = None


@dataclass(slots=True)
class ActionTarget:
    """Target location for an action."""
    anchor: MatchResult
    point: tuple[int, int]
    validation_roi: dict[str, int]
    perception: PerceptionResult | None = None
    fused_score: float = 0.0


@dataclass(slots=True)
class ActionResult:
    """Rich result from an action execution."""
    success: bool
    anchor: MatchResult | None = None
    perception: PerceptionResult | None = None
    verification: VerificationResult | None = None
    action_type: str = ""
    target_point: tuple[int, int] | None = None
    duration_ms: float = 0.0
    retry_count: int = 0
    candidates_evaluated: int = 0
    source: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "action_type": self.action_type,
            "target_point": list(self.target_point) if self.target_point else None,
            "duration_ms": round(self.duration_ms, 1),
            "retry_count": self.retry_count,
            "candidates_evaluated": self.candidates_evaluated,
            "source": self.source,
            "confidence": round(self.confidence, 4),
            "verification": self.verification.to_dict() if self.verification else None,
        }


class ActionEngine:
    """Intelligent action engine with perception fusion and multi-layer verification.

    Upgrade path from the original:
    - ``VisionEngine`` calls → ``PerceptionFusion`` (when available)
    - Inline ``_verify`` → ``VerificationEngine``
    - Fixed retries → ``AdaptiveRetry``
    - Single match → ``CandidateRanker``
    """

    def __init__(
        self,
        capture: ScreenCapture,
        vision: VisionEngine,
        input_adapter: InputPlatformAdapter | None = None,
        perception: PerceptionFusion | None = None,
        verifier: VerificationEngine | None = None,
    ) -> None:
        self.capture = capture
        self.vision = vision
        self.input_adapter = input_adapter or build_input_adapter()

        # New systems (optional, graceful fallback)
        self.perception = perception
        self.verifier = verifier or VerificationEngine()
        self.retry_strategy = AdaptiveRetry()
        self.ranker = CandidateRanker()
        self.anchor_validator = AnchorValidator()

        # Context for spatial reasoning
        self._recent_detections: list[PerceptionResult] = []

    # ── Public API (backward-compatible) ──────────────────────────────

    def click(
        self,
        target_templates: Iterable[str],
        verify_templates: Iterable[str],
        *,
        threshold: float,
        timeout: float,
        retries: int,
        roi: dict[str, int] | None = None,
        fixed_roi: bool = False,
        button: str = "left",
        click_offset: tuple[int, int] = (0, 0),
        click_offset_ratio: tuple[float, float] = (0.0, 0.0),
    ) -> MatchResult:
        return self._run_action(
            anchor_templates=target_templates,
            verify_templates=verify_templates,
            threshold=threshold,
            timeout=timeout,
            retries=retries,
            roi=roi,
            fixed_roi=fixed_roi,
            click_offset=click_offset,
            click_offset_ratio=click_offset_ratio,
            performer=lambda target: pyautogui.click(*target.point, button=button),
            expect_visual_change=not list(verify_templates),
            expect_cursor_validation=True,
            action_type="click",
        )

    def type_text(
        self,
        target_templates: Iterable[str],
        verify_templates: Iterable[str],
        value: str,
        *,
        threshold: float,
        timeout: float,
        retries: int,
        roi: dict[str, int] | None = None,
        fixed_roi: bool = False,
        interval: float = 0.03,
        clear_first: bool = True,
        click_offset: tuple[int, int] = (0, 0),
        click_offset_ratio: tuple[float, float] = (0.0, 0.0),
    ) -> MatchResult:
        def performer(target: ActionTarget) -> None:
            pyautogui.click(*target.point)
            if clear_first:
                pyautogui.hotkey(*self.input_adapter.select_all_keys)
                pyautogui.press("backspace")
            pyautogui.write(value, interval=interval)

        return self._run_action(
            anchor_templates=target_templates,
            verify_templates=verify_templates,
            threshold=threshold,
            timeout=timeout,
            retries=retries,
            roi=roi,
            fixed_roi=fixed_roi,
            click_offset=click_offset,
            click_offset_ratio=click_offset_ratio,
            performer=performer,
            expect_visual_change=True,
            expect_cursor_validation=True,
            action_type="type",
            expected_text=value,
        )

    def hotkey(
        self,
        keys: list[str],
        verify_templates: Iterable[str],
        *,
        threshold: float,
        timeout: float,
        retries: int,
        roi: dict[str, int] | None = None,
        fixed_roi: bool = False,
    ) -> MatchResult | None:
        virtual_target = ActionTarget(
            anchor=MatchResult(0, 0, 1, 1, 1.0, "virtual", 1.0),
            point=pyautogui.position(),
            validation_roi=roi or {"left": 0, "top": 0, "width": 1, "height": 1},
        )
        last_error: RuntimeError | None = None
        for attempt in range(1, retries + 1):
            before = self._snapshot(virtual_target.validation_roi)
            pyautogui.hotkey(*keys)
            verification = self._verify_enhanced(
                target=virtual_target,
                before=before,
                verify_templates=list(verify_templates),
                action_type="hotkey",
                roi=roi,
            )
            if verification.success:
                return verification.match
            last_error = RuntimeError("verification_failed")
            time.sleep(min(0.3 * attempt, 1.5))
        raise last_error or RuntimeError("action_failed")

    def scroll(
        self,
        clicks: int,
        verify_templates: Iterable[str],
        *,
        threshold: float,
        timeout: float,
        retries: int,
        roi: dict[str, int] | None = None,
        fixed_roi: bool = False,
    ) -> MatchResult | None:
        virtual_target = ActionTarget(
            anchor=MatchResult(0, 0, 1, 1, 1.0, "virtual", 1.0),
            point=pyautogui.position(),
            validation_roi=roi or {"left": 0, "top": 0, "width": 1, "height": 1},
        )
        last_error: RuntimeError | None = None
        for attempt in range(1, retries + 1):
            before = self._snapshot(virtual_target.validation_roi)
            pyautogui.scroll(clicks)
            verification = self._verify_enhanced(
                target=virtual_target,
                before=before,
                verify_templates=list(verify_templates),
                action_type="scroll",
                roi=roi,
            )
            if verification.success:
                return verification.match
            last_error = RuntimeError("verification_failed")
            time.sleep(min(0.3 * attempt, 1.5))
        raise last_error or RuntimeError("action_failed")

    # ── Core action loop ──────────────────────────────────────────────

    def _run_action(
        self,
        *,
        anchor_templates: Iterable[str],
        verify_templates: Iterable[str],
        threshold: float,
        timeout: float,
        retries: int,
        roi: dict[str, int] | None,
        fixed_roi: bool,
        click_offset: tuple[int, int],
        click_offset_ratio: tuple[float, float],
        performer: Callable[[ActionTarget], None],
        expect_visual_change: bool,
        expect_cursor_validation: bool,
        action_type: str = "click",
        expected_text: str | None = None,
    ) -> MatchResult:
        anchors = list(anchor_templates)
        start = time.perf_counter()
        retry_state = self.retry_strategy.create_state(retries, threshold, roi)
        last_error: RuntimeError | None = None

        for attempt in range(1, retries + 1):
            # 1. PERCEIVE — detect using fusion or fallback to legacy
            anchor = self._perceive(
                anchors,
                retry_state.current_threshold,
                timeout,
                roi,
                fixed_roi=fixed_roi,
            )
            if anchor is None:
                last_error = RuntimeError("target_not_found")
                retry_state.record(False, {"phase": "perceive"})
                self.retry_strategy.wait(retry_state)
                continue

            # 2. REASON — validate anchor stability
            if not self._validate_anchor(anchor, anchors, threshold, roi, fixed_roi=fixed_roi):
                last_error = RuntimeError("target_validation_failed")
                retry_state.record(False, {"phase": "validate"})
                self.retry_strategy.wait(retry_state)
                continue

            # 3. DECIDE — build target with offset
            target = self._build_target(anchor, roi, click_offset, click_offset_ratio)

            # 4. ACT — capture before, perform action
            before = self._snapshot(target.validation_roi)
            performer(target)

            # 5. VERIFY — multi-layer verification
            verify_list = list(verify_templates)
            verification = self._verify_enhanced(
                target=target,
                before=before,
                verify_templates=verify_list,
                action_type=action_type,
                expected_text=expected_text,
                roi=roi,
            )

            # 6. ADAPT — record result, update context
            if verification.success:
                duration = (time.perf_counter() - start) * 1000
                logger.info(
                    "Action %s succeeded (%.0f ms, attempt %d, score=%.3f, strategy=%s)",
                    action_type,
                    duration,
                    attempt,
                    verification.verification.score if verification.verification else 0,
                    verification.strategy,
                )
                return verification.match or anchor

            last_error = RuntimeError("verification_failed")
            retry_state.record(False, {"phase": "verify"})
            self.retry_strategy.wait(retry_state)

        raise last_error or RuntimeError("action_failed")

    # ── Perception ────────────────────────────────────────────────────

    def _perceive(
        self,
        template_paths: list[str],
        threshold: float,
        timeout: float,
        roi: dict[str, int] | None,
        *,
        fixed_roi: bool,
    ) -> MatchResult | None:
        """Detect target using perception fusion (if available) or legacy match."""
        deadline = time.monotonic() + timeout
        str_paths = [str(p) for p in template_paths]

        while time.monotonic() < deadline:
            frame = self.capture.capture_fullscreen().image

            # Try fusion-based perception first
            if self.perception is not None:
                candidates = self.perception.detect(
                    frame,
                    str_paths,
                    roi=roi if not fixed_roi else roi,
                    threshold=threshold * 0.6,
                    context_hints=self._recent_detections[-5:] if self._recent_detections else None,
                )
                if candidates:
                    best = self.ranker.best(candidates)
                    if best and best.fused_score >= threshold * 0.7:
                        r = best.result
                        self._recent_detections.append(r)
                        if len(self._recent_detections) > 20:
                            self._recent_detections = self._recent_detections[-10:]
                        return MatchResult(
                            r.x, r.y, r.width, r.height,
                            r.confidence,
                            r.metadata.get("template_path", r.label),
                            r.metadata.get("scale", 1.0),
                        )

            # Fallback to legacy template matching
            match = self.vision.find(
                frame,
                [__import__("pathlib").Path(p) for p in template_paths],
                threshold=threshold,
                roi=roi,
                fixed_roi=fixed_roi,
            )
            if match is not None:
                return match

            time.sleep(0.15)
        return None

    # ── Enhanced verification ─────────────────────────────────────────

    def _verify_enhanced(
        self,
        *,
        target: ActionTarget,
        before,
        verify_templates: list[str],
        action_type: str = "default",
        expected_text: str | None = None,
        roi: dict[str, int] | None = None,
    ) -> ActionVerification:
        """Use the multi-layer VerificationEngine if available."""
        time.sleep(0.15)  # brief settle time
        frame_after = self.capture.capture_fullscreen().image

        if self.verifier:
            str_templates = [str(t) for t in verify_templates] if verify_templates else None
            result = self.verifier.verify(
                frame_before=before if isinstance(before, __import__("numpy").ndarray) else self._snapshot(target.validation_roi),
                frame_after=self._crop_roi(frame_after, target.validation_roi),
                target_point=target.point,
                cursor_position=pyautogui.position(),
                verify_templates=str_templates,
                expected_text=expected_text,
                action_type=action_type,
                roi=roi,
            )

            match = None
            if result.match:
                r = result.match
                match = MatchResult(
                    r.x, r.y, r.width, r.height,
                    r.confidence,
                    r.metadata.get("template_path", r.label),
                    r.metadata.get("scale", 1.0),
                )

            return ActionVerification(
                success=result.passed,
                match=match,
                strategy=result.strategy,
                verification=result,
            )

        # Legacy fallback
        return self._verify_legacy(target, before, verify_templates, roi)

    def _verify_legacy(
        self,
        target: ActionTarget,
        before,
        verify_templates: list[str],
        roi: dict[str, int] | None,
    ) -> ActionVerification:
        """Original verification logic as fallback."""
        if verify_templates:
            from pathlib import Path
            match = self.vision.find(
                self.capture.capture_fullscreen().image,
                [Path(t) for t in verify_templates],
                threshold=0.7,
                roi=roi,
            )
            if match is not None:
                return ActionVerification(success=True, match=match, strategy="template")
        if self._visual_state_changed(before, target.validation_roi):
            return ActionVerification(success=True, strategy="visual_change")
        if self._cursor_is_near(target.point):
            return ActionVerification(success=True, strategy="cursor")
        return ActionVerification(success=False)

    # ── Anchor validation ─────────────────────────────────────────────

    def _validate_anchor(
        self,
        anchor: MatchResult,
        template_paths: Iterable[str],
        threshold: float,
        roi: dict[str, int] | None,
        *,
        fixed_roi: bool,
        drift_tolerance: int = 12,
    ) -> bool:
        from pathlib import Path
        frame = self.capture.capture_fullscreen().image
        confirmation = self.vision.find(frame, [Path(p) for p in template_paths], threshold=threshold, roi=roi, fixed_roi=fixed_roi)
        if confirmation is None:
            return False
        dx = abs(confirmation.center[0] - anchor.center[0])
        dy = abs(confirmation.center[1] - anchor.center[1])
        return dx <= drift_tolerance and dy <= drift_tolerance

    # ── Target building ───────────────────────────────────────────────

    def _build_target(
        self,
        anchor: MatchResult,
        roi: dict[str, int] | None,
        click_offset: tuple[int, int],
        click_offset_ratio: tuple[float, float],
    ) -> ActionTarget:
        point = (
            anchor.center[0] + click_offset[0] + int(anchor.width * click_offset_ratio[0]),
            anchor.center[1] + click_offset[1] + int(anchor.height * click_offset_ratio[1]),
        )
        validation_width = max(int(anchor.width * 4.5), 180)
        validation_height = max(int(anchor.height * 1.8), 56)
        frame_shape = self.capture.capture_fullscreen().image.shape
        validation_roi = self.vision.normalize_roi(
            {
                "left": point[0] - validation_width // 2,
                "top": point[1] - validation_height // 2,
                "width": validation_width,
                "height": validation_height,
            },
            frame_shape,
        ) or {"left": point[0], "top": point[1], "width": 1, "height": 1}
        if roi is not None:
            outer = self.vision.normalize_roi(roi, frame_shape) or roi
            validation_roi = self._intersect_rois(validation_roi, outer)
        return ActionTarget(anchor=anchor, point=point, validation_roi=validation_roi)

    # ── Utility ───────────────────────────────────────────────────────

    def _snapshot(self, roi: dict[str, int]):
        return self.capture.capture_region(roi).image

    def _crop_roi(self, frame, roi: dict[str, int]):
        import numpy as np
        left, top = int(roi["left"]), int(roi["top"])
        right = left + int(roi["width"])
        bottom = top + int(roi["height"])
        h, w = frame.shape[:2]
        return frame[max(0, top):min(h, bottom), max(0, left):min(w, right)]

    def _visual_state_changed(self, before, roi: dict[str, int], min_mean_delta: float = 6.0) -> bool:
        after = self._snapshot(roi)
        if before.shape != after.shape:
            return True
        diff = cv2.absdiff(before, after)
        return float(diff.mean()) >= min_mean_delta

    def _cursor_is_near(self, point: tuple[int, int], tolerance: int = 16) -> bool:
        current = pyautogui.position()
        return math.dist((current.x, current.y), point) <= tolerance

    def _intersect_rois(self, left: dict[str, int], right: dict[str, int]) -> dict[str, int]:
        x1 = max(int(left["left"]), int(right["left"]))
        y1 = max(int(left["top"]), int(right["top"]))
        x2 = min(int(left["left"]) + int(left["width"]), int(right["left"]) + int(right["width"]))
        y2 = min(int(left["top"]) + int(left["height"]), int(right["top"]) + int(right["height"]))
        if x2 <= x1 or y2 <= y1:
            return left
        return {"left": x1, "top": y1, "width": x2 - x1, "height": y2 - y1}
