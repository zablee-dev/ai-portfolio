from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from vision_rpa.actions.engine import ActionEngine
from vision_rpa.actions.verification import VerificationEngine
from vision_rpa.browser.controller import BrowserController
from vision_rpa.capture.screen_capture import ScreenCapture
from vision_rpa.capture.stream import ScreenStreamer
from vision_rpa.config import ARTIFACTS_DIR, LOG_FILE, TEMPLATES_DIR, TRACES_DIR
from vision_rpa.core.event_bus import EventBus
from vision_rpa.core.events import Event, EventType
from vision_rpa.core.logger import setup_logging
from vision_rpa.core.tracer import TraceRecorder
from vision_rpa.data.pipeline import DataPipeline, DataRow
from vision_rpa.perception.fusion import PerceptionFusion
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
    retry_count: int = 0


class AutomationService:
    def __init__(self) -> None:
        # Setup logging
        setup_logging(log_file=LOG_FILE)

        # Core components
        self.capture = ScreenCapture()
        self.vision = VisionEngine()
        self.browser = BrowserController()
        self.event_bus = EventBus()
        self.pipeline = DataPipeline()

        # AI-enhanced perception
        self.perception = PerceptionFusion(
            vision=self.vision,
            templates_dir=str(TEMPLATES_DIR),
        )

        # Multi-layer verification
        self.verifier = VerificationEngine()

        # Action engine wired to perception + verification
        self.actions = ActionEngine(
            self.capture,
            self.vision,
            perception=self.perception,
            verifier=self.verifier,
        )

        # Trace recorder + MJPEG streamer
        self.tracer = TraceRecorder(traces_dir=str(TRACES_DIR))
        self.streamer = ScreenStreamer(self.capture)

        # Workflow engine with tracing
        self.workflow_engine = WorkflowEngine(
            self.capture, self.vision, self.actions, self.browser, self.event_bus,
            tracer=self.tracer,
        )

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
        self.metrics.retry_count = 0
        self.metrics.current_step = None
        self.metrics.system_state = WorkflowState.RUNNING
        await self._emit_metrics()

        # Start trace recording
        import uuid
        run_id = uuid.uuid4().hex[:12]
        self.tracer.start_run(run_id, {
            "workflow": workflow.name,
            "browser": browser_name,
            "total_rows": len(rows),
        })

        await self.event_bus.publish(Event(
            event_type=EventType.RUN_STARTED,
            payload={"run_id": run_id, "total_rows": len(rows), "workflow": workflow.name},
        ))

        self._task = asyncio.create_task(self._run(workflow, browser_name, run_id))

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

    async def _run(self, workflow: WorkflowDefinition, browser_name: str, run_id: str) -> None:
        try:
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

            await self.event_bus.publish(Event(
                event_type=EventType.CSV_EXPORTED,
                payload={"path": str(output_path)},
            ))
            await self.event_bus.publish(Event(
                event_type=EventType.RUN_COMPLETED,
                payload={"run_id": run_id, "completed": self.metrics.completed_automations},
            ))
        except Exception as exc:
            await self.event_bus.publish(Event(
                event_type=EventType.RUN_FAILED,
                payload={"run_id": run_id, "error": str(exc)},
            ))
        finally:
            self.tracer.end_run(
                status="completed" if self.metrics.system_state == WorkflowState.DONE else "failed",
            )

    async def _emit_metrics(self) -> None:
        await self.event_bus.publish(
            Event(
                event_type=EventType.METRICS_UPDATE,
                payload={
                    "total_inputs": self.metrics.total_inputs,
                    "completed_automations": self.metrics.completed_automations,
                    "failed_steps": self.metrics.failed_steps,
                    "current_step": self.metrics.current_step,
                    "system_state": self.metrics.system_state,
                    "retry_count": self.metrics.retry_count,
                    "success_rate": round(
                        self.metrics.completed_automations / max(self.metrics.total_inputs, 1) * 100, 1
                    ),
                },
            )
        )
