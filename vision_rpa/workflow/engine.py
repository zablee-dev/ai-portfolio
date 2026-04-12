"""Workflow engine — orchestrates step execution with tracing, conditions, and failure strategies."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

import cv2

from vision_rpa.actions.engine import ActionEngine
from vision_rpa.browser.controller import BrowserController
from vision_rpa.capture.screen_capture import ScreenCapture
from vision_rpa.config import ARTIFACTS_DIR, TEMPLATES_DIR
from vision_rpa.core.event_bus import EventBus
from vision_rpa.core.events import Event, EventType
from vision_rpa.core.tracer import TraceRecorder
from vision_rpa.data.pipeline import DataRow
from vision_rpa.vision.matcher import VisionEngine
from vision_rpa.workflow.conditions import evaluate_condition
from vision_rpa.workflow.models import (
    FailureStrategy,
    StepAction,
    WorkflowDefinition,
    WorkflowState,
    WorkflowStep,
)

logger = logging.getLogger(__name__)


class WorkflowEngine:
    def __init__(
        self,
        capture: ScreenCapture,
        vision: VisionEngine,
        actions: ActionEngine,
        browser: BrowserController,
        event_bus: EventBus,
        tracer: TraceRecorder | None = None,
    ) -> None:
        self.capture = capture
        self.vision = vision
        self.actions = actions
        self.browser = browser
        self.event_bus = event_bus
        self.tracer = tracer
        self.state = WorkflowState.IDLE
        self.current_step: str | None = None
        self._fixed_roi: dict[str, int] | None = None
        self._manual_gate = asyncio.Event()
        self._manual_gate.set()

    async def execute_row(
        self, workflow: WorkflowDefinition, row: DataRow, browser_name: str
    ) -> DataRow:
        self.state = WorkflowState.RUNNING
        self._fixed_roi = None
        row.status = "running"
        await self._emit(EventType.STATE_CHANGED, {"state": self.state})

        start_time = time.monotonic()
        deadline = start_time + workflow.max_duration

        for index, step in enumerate(workflow.steps):
            # Check timeout
            if time.monotonic() > deadline:
                row.error = "workflow_timeout"
                self.state = WorkflowState.ERROR
                await self._emit(EventType.RUN_FAILED, {"row_id": row.row_id, "error": "timeout"})
                break

            await self._manual_gate.wait()
            self.current_step = step.id
            step_label = step.label or step.id
            step_start = time.perf_counter()

            # ── Condition check ───────────────────────────────────────
            if step.condition and step.condition.type != "always":
                should_run = evaluate_condition(
                    step.condition, row, self.capture, self.vision
                )
                if not should_run:
                    await self._emit(
                        EventType.STEP_SKIPPED,
                        {
                            "row_id": row.row_id,
                            "step_id": step.id,
                            "reason": "condition_not_met",
                            "condition": step.condition.type,
                        },
                    )
                    continue

            # ── Trace: capture before frame ───────────────────────────
            frame_before = None
            if self.tracer and self.tracer.active:
                frame_before = self.capture.capture_fullscreen().image
                self.tracer.save_frame(frame_before, f"row{row.row_id}_{step.id}_before")

            await self._emit(
                EventType.STEP_STARTED,
                {
                    "row_id": row.row_id,
                    "step_id": step.id,
                    "step_index": index,
                    "step_label": step_label,
                    "action": step.action.value,
                    "state": self.state,
                },
            )

            # ── Execute step ──────────────────────────────────────────
            try:
                await self._execute_step(step, row, workflow, browser_name)
                duration_ms = (time.perf_counter() - step_start) * 1000

                # Trace: capture after frame
                if self.tracer and self.tracer.active:
                    frame_after = self.capture.capture_fullscreen().image
                    self.tracer.save_frame(frame_after, f"row{row.row_id}_{step.id}_after")
                    self.tracer.record_step({
                        "step_id": step.id,
                        "row_id": row.row_id,
                        "action_type": step.action.value,
                        "success": True,
                        "duration_ms": round(duration_ms, 1),
                        "frame_before": f"frames/row{row.row_id}_{step.id}_before.png",
                        "frame_after": f"frames/row{row.row_id}_{step.id}_after.png",
                    })

                await self._emit(
                    EventType.STEP_COMPLETED,
                    {
                        "row_id": row.row_id,
                        "step_id": step.id,
                        "duration_ms": round(duration_ms, 1),
                    },
                )

            except Exception as exc:
                duration_ms = (time.perf_counter() - step_start) * 1000
                error_str = str(exc)

                # Trace error state
                if self.tracer and self.tracer.active:
                    frame_after = self.capture.capture_fullscreen().image
                    self.tracer.save_frame(frame_after, f"row{row.row_id}_{step.id}_error")
                    self.tracer.record_step({
                        "step_id": step.id,
                        "row_id": row.row_id,
                        "action_type": step.action.value,
                        "success": False,
                        "error": error_str,
                        "duration_ms": round(duration_ms, 1),
                        "frame_before": f"frames/row{row.row_id}_{step.id}_before.png",
                        "frame_after": f"frames/row{row.row_id}_{step.id}_error.png",
                    })

                # ── Failure strategy ──────────────────────────────────
                strategy = FailureStrategy(step.on_fail)

                if strategy == FailureStrategy.SKIP:
                    await self._emit(
                        EventType.STEP_SKIPPED,
                        {"row_id": row.row_id, "step_id": step.id, "error": error_str},
                    )
                    continue

                if strategy == FailureStrategy.ABORT or step.critical:
                    row.error = error_str
                    row.status = "failed"
                    self.state = WorkflowState.ERROR
                    await self._emit(
                        EventType.STEP_FAILED,
                        {
                            "row_id": row.row_id,
                            "step_id": step.id,
                            "error": error_str,
                            "strategy": "abort",
                        },
                    )
                    return row

                # Default: pause and wait for manual override
                screenshot = self._capture_error_image(row.row_id, step.id)
                row.error = error_str
                self.state = WorkflowState.ERROR
                await self._emit(
                    EventType.STEP_FAILED,
                    {
                        "row_id": row.row_id,
                        "step_id": step.id,
                        "error_type": type(exc).__name__,
                        "error": error_str,
                        "screenshot": str(screenshot),
                        "strategy": "pause",
                    },
                )
                self.state = WorkflowState.WAIT_MANUAL
                await self._emit(EventType.STATE_CHANGED, {"state": self.state})
                self._manual_gate.clear()
                await self._manual_gate.wait()
                self.state = WorkflowState.RESUME
                await self._emit(EventType.STATE_CHANGED, {"state": self.state})
                continue

        if row.status != "failed":
            row.status = "completed"
        self.state = WorkflowState.DONE
        await self._emit(EventType.STATE_CHANGED, {"state": self.state})
        return row

    def confirm_manual_override(self) -> None:
        self._manual_gate.set()

    def pause(self) -> None:
        self._manual_gate.clear()
        self.state = WorkflowState.WAIT_MANUAL

    async def _execute_step(
        self,
        step: WorkflowStep,
        row: DataRow,
        workflow: WorkflowDefinition,
        browser_name: str,
    ) -> None:
        template_paths = self._resolve_templates(step.template)
        verify_paths = self._resolve_templates(step.verify_template or step.template)
        step_roi = self._resolve_step_roi(step)
        fixed_roi = self._use_fixed_roi(step)

        if step.action == StepAction.LAUNCH_BROWSER:
            self.browser.launch(browser_name, workflow.target_url)
            return

        if step.action == StepAction.FOCUS_BROWSER:
            deadline = time.monotonic() + step.timeout
            while time.monotonic() < deadline:
                if self.browser.focus(browser_name):
                    return
                time.sleep(0.3)
            raise RuntimeError("browser_window_not_found")

        if step.action == StepAction.HOTKEY:
            keys = list(step.params.get("keys", []))
            self.actions.hotkey(
                keys,
                verify_paths,
                threshold=step.threshold,
                timeout=step.timeout,
                retries=step.retry_count,
                roi=step_roi,
                fixed_roi=fixed_roi,
            )
            return

        if step.action == StepAction.CLICK:
            self.actions.click(
                template_paths,
                verify_paths,
                threshold=step.threshold,
                timeout=step.timeout,
                retries=step.retry_count,
                roi=step_roi,
                fixed_roi=fixed_roi,
                click_offset=(
                    int(step.params.get("offset_x", 0)),
                    int(step.params.get("offset_y", 0)),
                ),
                click_offset_ratio=(
                    float(step.params.get("offset_ratio_x", 0.0)),
                    float(step.params.get("offset_ratio_y", 0.0)),
                ),
            )
            return

        if step.action == StepAction.TYPE:
            if step.input_value is None:
                raise RuntimeError("missing_input_value_mapping")
            value = row.values.get(step.input_value, "")
            offset_x = int(step.params.get("offset_x", 0))
            offset_y = int(step.params.get("offset_y", 0))
            ratio_x = float(step.params.get("offset_ratio_x", 0.0))
            ratio_y = float(step.params.get("offset_ratio_y", 0.0))
            self.actions.type_text(
                template_paths,
                verify_paths,
                value,
                threshold=step.threshold,
                timeout=step.timeout,
                retries=step.retry_count,
                roi=step_roi,
                fixed_roi=fixed_roi,
                click_offset=(offset_x, offset_y),
                click_offset_ratio=(ratio_x, ratio_y),
            )
            return

        if step.action == StepAction.SCROLL:
            clicks = int(step.params.get("clicks", -300))
            self.actions.scroll(
                clicks,
                verify_paths,
                threshold=step.threshold,
                timeout=step.timeout,
                retries=step.retry_count,
                roi=step_roi,
                fixed_roi=fixed_roi,
            )
            return

        if step.action == StepAction.WAIT_FOR:
            match = self._wait_for_templates(
                verify_paths, step.threshold, step.timeout, step_roi, fixed_roi=fixed_roi
            )
            if match is None:
                raise RuntimeError("wait_condition_not_met")
            if bool(step.params.get("capture_fixed_roi")):
                frame_shape = self.capture.capture_fullscreen().image.shape
                padding = step.params.get("roi_padding", {})
                if not isinstance(padding, dict):
                    raise RuntimeError("invalid_roi_padding")
                self._fixed_roi = self.vision.build_fixed_roi(
                    match, frame_shape, padding=padding
                )
            return

        if step.action == StepAction.EXTRACT_TEXT:
            output_key = str(step.params.get("output_key", "status_result"))
            status_map = step.params.get("status_map", {})
            if not isinstance(status_map, dict):
                raise RuntimeError("invalid_status_map")
            frame = self.capture.capture_fullscreen().image
            detected = None
            for template_name, value in status_map.items():
                match = self.vision.find(
                    frame,
                    [TEMPLATES_DIR / str(template_name)],
                    threshold=step.threshold,
                    roi=step_roi,
                    fixed_roi=fixed_roi,
                )
                if match is not None:
                    detected = str(value)
                    break
            if detected is None:
                raise RuntimeError("extract_visual_state_not_found")
            row.outputs[output_key] = detected
            return

        raise RuntimeError(f"unsupported_action:{step.action}")

    def _wait_for_templates(
        self,
        template_paths: list[Path],
        threshold: float,
        timeout: float,
        roi: dict[str, int] | None,
        *,
        fixed_roi: bool,
    ):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.capture.capture_fullscreen().image
            match = self.vision.find(
                frame, template_paths, threshold=threshold, roi=roi, fixed_roi=fixed_roi
            )
            if match is not None:
                return match
            time.sleep(0.15)
        return None

    def _capture_error_image(self, row_id: int, step_id: str) -> Path:
        frame = self.capture.capture_fullscreen().image
        output = ARTIFACTS_DIR / f"row_{row_id}_{step_id}_error.png"
        cv2.imwrite(str(output), frame)
        return output

    def _resolve_templates(self, templates: list[str]) -> list[Path]:
        return [TEMPLATES_DIR / template for template in templates]

    def _resolve_step_roi(self, step: WorkflowStep) -> dict[str, int] | None:
        return step.roi or self._fixed_roi

    def _use_fixed_roi(self, step: WorkflowStep) -> bool:
        return self._fixed_roi is not None and step.roi is None

    async def _emit(self, event_type: str | EventType, payload: dict) -> None:
        et = event_type.value if isinstance(event_type, EventType) else event_type
        await self.event_bus.publish(Event(event_type=et, payload=payload))
