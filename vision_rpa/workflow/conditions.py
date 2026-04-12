"""Conditional branching and evaluation for workflow steps."""

from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from vision_rpa.capture.screen_capture import ScreenCapture
    from vision_rpa.data.pipeline import DataRow
    from vision_rpa.vision.matcher import VisionEngine
    from vision_rpa.workflow.models import StepCondition

logger = logging.getLogger(__name__)


class ConditionSpec(BaseModel):
    """Defines conditional branching within a workflow.

    A step with a condition will evaluate the condition after execution.
    If it evaluates to ``True``, the workflow jumps to ``on_true``;
    otherwise it jumps to ``on_false``.

    Condition types:
        - ``template_exists`` — check if a template is visible on screen
        - ``ocr_contains`` — check if specific text appears
        - ``output_equals`` — check if a row output field matches a value
        - ``field_not_empty`` — check if an input field has a value
        - ``always`` — always true (unconditional jump)

    Example YAML::

        condition:
          type: output_equals
          params:
            field: result_status
            value: success
          on_true: next_page
          on_false: retry_submit
    """

    type: str
    params: dict[str, Any] = {}
    on_true: str | None = None   # step_id to jump to
    on_false: str | None = None  # step_id to jump to


def evaluate_condition(
    condition: StepCondition,
    row: DataRow,
    capture: ScreenCapture,
    vision: VisionEngine,
) -> bool:
    """Evaluate a :class:`StepCondition` against the current state.

    Returns ``True`` if the step should execute, ``False`` if it should be skipped.
    If ``condition.negate`` is True, the result is inverted.
    """
    ctype = condition.type

    if ctype == "always":
        result = True

    elif ctype == "field_not_empty":
        field = condition.field or ""
        value = row.values.get(field, "")
        result = bool(value and str(value).strip())

    elif ctype == "output_equals":
        field = condition.field or ""
        expected = condition.value or ""
        actual = row.outputs.get(field, "")
        result = str(actual) == str(expected)

    elif ctype == "template_exists":
        template = condition.template
        if not template:
            result = False
        else:
            from pathlib import Path
            from vision_rpa.config import TEMPLATES_DIR
            frame = capture.capture_fullscreen().image
            match = vision.find(
                frame,
                [TEMPLATES_DIR / template],
                threshold=condition.threshold,
            )
            result = match is not None

    elif ctype == "ocr_contains":
        text = condition.text or ""
        if not text:
            result = False
        else:
            try:
                from vision_rpa.perception.ocr_provider import OCRProvider
                ocr = OCRProvider()
                if ocr.is_available():
                    from vision_rpa.perception.base import PerceptionResult
                    frame = capture.capture_fullscreen().image
                    results = ocr.detect(frame, keywords=[text])
                    result = len(results) > 0
                else:
                    result = False
            except ImportError:
                logger.warning("OCR not available for condition check")
                result = False

    else:
        logger.warning("Unknown condition type: %s — defaulting to True", ctype)
        result = True

    # Apply negation
    if condition.negate:
        result = not result

    logger.debug("Condition %s(%s) → %s", ctype, condition.field or condition.template or "", result)
    return result
