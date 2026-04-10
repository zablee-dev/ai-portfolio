from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from vision_rpa.actions.engine import ActionEngine
from vision_rpa.browser.controller import BrowserController
from vision_rpa.capture.screen_capture import ScreenCapture
from vision_rpa.config import ARTIFACTS_DIR
from vision_rpa.core.event_bus import EventBus
from vision_rpa.core.events import Event
from vision_rpa.data.pipeline import DataPipeline, DataRow
from vision_rpa.vision.matcher import VisionEngine
from vision_rpa.workflow.engine import WorkflowEngine
from vision_rpa.workflow.loader import load_workflow
from vision_rpa.workflow.models import WorkflowDefinition, WorkflowState


@dataclass(slots=True)
class RuntimeMetrics:
    total_inputs: int = 0
    completed_automations: int = 0
    failed_steps: int = 0
    current_step: str | None = None
    system_state: str = WorkflowState.IDLE


class AutomationService:
    def __init__(self) -> None:
        self.capture = ScreenCapture()
        self.vision = VisionEngine()
        self.actions = ActionEngine(self.capture, self.vision)
        self.browser = BrowserController()
        self.event_bus = EventBus()
        self.pipeline = DataPipeline()
        self.workflow_engine = WorkflowEngine(self.capture, self.vision, self.actions, self.browser, self.event_bus)
        self.metrics = RuntimeMetrics()
        self.rows: list[DataRow] = []
        self._task: asyncio.Task[None] | None = None

    async def start(self, workflow_path: Path, rows: list[DataRow], browser_name: str) -> None:
        if self._task and not self._task.done():
            raise RuntimeError("automation_already_running")
        if not rows:
            raise RuntimeError("no_input_rows_loaded")
        workflow = load_workflow(workflow_path)
        self.rows = rows
        self.metrics.total_inputs = len(rows)
        self.metrics.completed_automations = 0
        self.metrics.failed_steps = 0
        self.metrics.current_step = None
        self.metrics.system_state = WorkflowState.RUNNING
        await self._emit_metrics()
        self._task = asyncio.create_task(self._run(workflow, browser_name))

    async def pause(self) -> None:
        self.workflow_engine.pause()
        self.metrics.system_state = WorkflowState.WAIT_MANUAL
        await self._emit_metrics()

    async def resume(self) -> None:
        self.workflow_engine.confirm_manual_override()
        self.metrics.system_state = WorkflowState.RESUME
        await self._emit_metrics()

    def available_browsers(self) -> list[str]:
        return self.browser.available_browsers()

    async def _run(self, workflow: WorkflowDefinition, browser_name: str) -> None:
        for row in self.rows:
            result = await self.workflow_engine.execute_row(workflow, row, browser_name)
            self.metrics.current_step = self.workflow_engine.current_step
            self.metrics.system_state = self.workflow_engine.state
            if result.status == "completed":
                self.metrics.completed_automations += 1
            if result.error:
                self.metrics.failed_steps += 1
            await self._emit_metrics()

        output_path = ARTIFACTS_DIR / "automation_output.csv"
        self.pipeline.export_csv(output_path, self.rows)
        self.metrics.system_state = WorkflowState.DONE
        await self._emit_metrics()
        await self.event_bus.publish(Event("csv_exported", {"path": str(output_path)}))

    async def _emit_metrics(self) -> None:
        await self.event_bus.publish(
            Event(
                "metrics",
                {
                    "total_inputs": self.metrics.total_inputs,
                    "completed_automations": self.metrics.completed_automations,
                    "failed_steps": self.metrics.failed_steps,
                    "current_step": self.metrics.current_step,
                    "system_state": self.metrics.system_state,
                },
            )
        )
