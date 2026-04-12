from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class WorkflowState(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    ERROR = "ERROR"
    WAIT_MANUAL = "WAIT_MANUAL"
    RESUME = "RESUME"
    DONE = "DONE"


class StepAction(str, Enum):
    LAUNCH_BROWSER = "launch_browser"
    FOCUS_BROWSER = "focus_browser"
    HOTKEY = "hotkey"
    CLICK = "click"
    TYPE = "type"
    SCROLL = "scroll"
    EXTRACT_TEXT = "extract_text"
    WAIT_FOR = "wait_for"


class FailureStrategy(str, Enum):
    """What to do when a step fails after all retries."""
    PAUSE = "pause"              # Pause and wait for human override
    SKIP = "skip"                # Skip this step, continue
    RETRY_ADAPTIVE = "retry_adaptive"  # Use adaptive retry (threshold decay + ROI expansion)
    ABORT = "abort"              # Abort entire row


class StepCondition(BaseModel):
    """Optional condition that must be true for a step to execute.

    The step is skipped if the condition evaluates to False.
    """
    type: str = "always"        # always, template_exists, ocr_contains, field_not_empty, output_equals
    template: str | None = None
    text: str | None = None
    field: str | None = None
    value: str | None = None
    threshold: float = 0.7
    negate: bool = False         # If True, invert the condition


class WorkflowStep(BaseModel):
    id: str
    template: list[str] = Field(default_factory=list)
    action: StepAction
    input_value: str | None = None
    timeout: float = 10.0
    retry_count: int = 3
    on_fail: str = "pause"
    verify_template: list[str] = Field(default_factory=list)
    roi: dict[str, int] | None = None
    threshold: float = 0.82
    params: dict[str, Any] = Field(default_factory=dict)

    # New fields (backward-compatible defaults)
    condition: StepCondition | None = None
    failure_strategy: FailureStrategy = FailureStrategy.PAUSE
    label: str | None = None          # Human-readable label for dashboard
    expected_text: str | None = None  # For OCR verification of typed text
    critical: bool = False            # If True, abort row on failure

    @field_validator("on_fail")
    @classmethod
    def validate_on_fail(cls, value: str) -> str:
        if value not in {"pause", "skip", "abort", "retry_adaptive"}:
            raise ValueError("on_fail must be 'pause', 'skip', 'abort', or 'retry_adaptive'")
        return value


class WorkflowDefinition(BaseModel):
    id: str
    name: str
    description: str
    target_url: str
    output_columns: list[str]
    steps: list[WorkflowStep]
    version: str = "1.0"          # Workflow version for compatibility
    max_duration: float = 300.0   # Max total duration in seconds
