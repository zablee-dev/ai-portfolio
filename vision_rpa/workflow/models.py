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

    @field_validator("on_fail")
    @classmethod
    def validate_on_fail(cls, value: str) -> str:
        if value not in {"pause", "skip"}:
            raise ValueError("on_fail must be 'pause' or 'skip'")
        return value


class WorkflowDefinition(BaseModel):
    id: str
    name: str
    description: str
    target_url: str
    output_columns: list[str]
    steps: list[WorkflowStep]
