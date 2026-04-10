from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable, Iterable

import cv2
import pyautogui

from vision_rpa.capture.screen_capture import ScreenCapture
from vision_rpa.platform.input import InputPlatformAdapter, build_input_adapter
from vision_rpa.vision.matcher import VisionEngine
from vision_rpa.vision.models import MatchResult


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


@dataclass(slots=True)
class ActionVerification:
    success: bool
    match: MatchResult | None = None
    strategy: str = "none"


@dataclass(slots=True)
class ActionTarget:
    anchor: MatchResult
    point: tuple[int, int]
    validation_roi: dict[str, int]


class ActionEngine:
    def __init__(
        self,
        capture: ScreenCapture,
        vision: VisionEngine,
        input_adapter: InputPlatformAdapter | None = None,
    ) -> None:
        self.capture = capture
        self.vision = vision
        self.input_adapter = input_adapter or build_input_adapter()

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
            verification = self._verify(
                virtual_target,
                before,
                verify_templates,
                threshold=threshold,
                timeout=timeout,
                roi=roi,
                fixed_roi=fixed_roi,
                expect_visual_change=not list(verify_templates),
                expect_cursor_validation=False,
                anchor_templates=[],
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
            verification = self._verify(
                virtual_target,
                before,
                verify_templates,
                threshold=threshold,
                timeout=timeout,
                roi=roi,
                fixed_roi=fixed_roi,
                expect_visual_change=True,
                expect_cursor_validation=False,
                anchor_templates=[],
            )
            if verification.success:
                return verification.match
            last_error = RuntimeError("verification_failed")
            time.sleep(min(0.3 * attempt, 1.5))
        raise last_error or RuntimeError("action_failed")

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
    ) -> MatchResult:
        anchors = list(anchor_templates)
        last_error: RuntimeError | None = None

        for attempt in range(1, retries + 1):
            anchor = self._wait_for_match(anchors, threshold, timeout, roi, fixed_roi=fixed_roi)
            if anchor is None:
                last_error = RuntimeError("target_not_found")
                time.sleep(min(0.3 * attempt, 1.5))
                continue
            if not self._validate_anchor(anchor, anchors, threshold, roi, fixed_roi=fixed_roi):
                last_error = RuntimeError("target_validation_failed")
                time.sleep(min(0.3 * attempt, 1.5))
                continue

            target = self._build_target(anchor, roi, click_offset, click_offset_ratio)
            before = self._snapshot(target.validation_roi)
            performer(target)
            verification = self._verify(
                target,
                before,
                verify_templates,
                threshold=threshold,
                timeout=timeout,
                roi=roi,
                fixed_roi=fixed_roi,
                expect_visual_change=expect_visual_change,
                expect_cursor_validation=expect_cursor_validation,
                anchor_templates=anchors,
            )
            if verification.success:
                return verification.match or anchor

            last_error = RuntimeError("verification_failed")
            time.sleep(min(0.3 * attempt, 1.5))

        raise last_error or RuntimeError("action_failed")

    def _wait_for_match(
        self,
        template_paths: Iterable[str],
        threshold: float,
        timeout: float,
        roi: dict[str, int] | None,
        *,
        fixed_roi: bool,
    ) -> MatchResult | None:
        deadline = time.monotonic() + timeout
        templates = list(template_paths)
        while time.monotonic() < deadline:
            frame = self.capture.capture_fullscreen().image
            match = self.vision.find(frame, templates, threshold=threshold, roi=roi, fixed_roi=fixed_roi)
            if match is not None:
                return match
            time.sleep(0.15)
        return None

    def _verify(
        self,
        target: ActionTarget,
        before,
        verify_templates: Iterable[str],
        *,
        threshold: float,
        timeout: float,
        roi: dict[str, int] | None,
        fixed_roi: bool,
        expect_visual_change: bool,
        expect_cursor_validation: bool,
        anchor_templates: Iterable[str],
    ) -> ActionVerification:
        templates = self._dedupe_verify_templates(verify_templates, anchor_templates)
        if templates:
            match = self._wait_for_match(templates, threshold, timeout, roi, fixed_roi=fixed_roi)
            if match is not None:
                return ActionVerification(success=True, match=match, strategy="template")
        if expect_visual_change and self._visual_state_changed(before, target.validation_roi):
            return ActionVerification(success=True, strategy="visual_change")
        if expect_cursor_validation and self._cursor_is_near(target.point):
            return ActionVerification(success=True, strategy="cursor")
        return ActionVerification(success=False)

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
        frame = self.capture.capture_fullscreen().image
        confirmation = self.vision.find(frame, list(template_paths), threshold=threshold, roi=roi, fixed_roi=fixed_roi)
        if confirmation is None:
            return False
        dx = abs(confirmation.center[0] - anchor.center[0])
        dy = abs(confirmation.center[1] - anchor.center[1])
        return dx <= drift_tolerance and dy <= drift_tolerance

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

    def _dedupe_verify_templates(
        self,
        verify_templates: Iterable[str],
        anchor_templates: Iterable[str],
    ) -> list[str]:
        anchor_set = {str(path) for path in anchor_templates}
        return [str(path) for path in verify_templates if str(path) not in anchor_set]

    def _snapshot(self, roi: dict[str, int]):
        return self.capture.capture_region(roi).image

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
