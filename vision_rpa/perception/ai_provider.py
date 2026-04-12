"""AI object-detection perception provider (YOLO / Ultralytics).

This provider is **optional** — if ``ultralytics`` is not installed the
provider reports ``is_available() == False`` and the fusion layer silently
skips it.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

from vision_rpa.perception.base import PerceptionProvider, PerceptionResult, PerceptionSource

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy import so the rest of the system keeps working without ultralytics
# ---------------------------------------------------------------------------
_YOLO_AVAILABLE = False
_YOLO_CLS: Any = None

try:
    from ultralytics import YOLO as _YOLO  # type: ignore[import-untyped]

    _YOLO_CLS = _YOLO
    _YOLO_AVAILABLE = True
except ImportError:
    pass


# Default UI-element class names when using a generic COCO-trained model.
# A custom fine-tuned model would map indices to UI element names instead.
_DEFAULT_LABEL_MAP: dict[int, str] = {
    0: "button",
    1: "input",
    2: "label",
    3: "checkbox",
    4: "dropdown",
    5: "link",
    6: "icon",
    7: "image",
    8: "text",
}


class AIProvider(PerceptionProvider):
    """YOLO-based UI-element detector.

    Parameters
    ----------
    model_path
        Path to a ``.pt`` weights file.  When ``None`` the provider uses
        ``yolov8n.pt`` (auto-downloaded by Ultralytics on first run).
    confidence_threshold
        Minimum detection confidence.
    label_map
        Optional mapping from class index → human label.  Falls back to
        the COCO label when absent.
    """

    def __init__(
        self,
        model_path: str | Path | None = None,
        confidence_threshold: float = 0.35,
        label_map: dict[int, str] | None = None,
    ) -> None:
        self._model: Any = None
        self._model_path = str(model_path) if model_path else "yolov8n.pt"
        self._confidence = confidence_threshold
        self._label_map = label_map or _DEFAULT_LABEL_MAP
        self._loaded = False

    # -- PerceptionProvider interface -----------------------------------------

    def detect(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.35,
    ) -> list[PerceptionResult]:
        if not self.is_available():
            return []

        self._ensure_loaded()
        if self._model is None:
            return []

        # Crop to ROI if provided
        offset_x, offset_y = 0, 0
        detect_frame = frame
        if roi is not None:
            left = int(roi["left"])
            top = int(roi["top"])
            right = left + int(roi["width"])
            bottom = top + int(roi["height"])
            detect_frame = frame[top:bottom, left:right]
            offset_x, offset_y = left, top

        try:
            predictions = self._model(detect_frame, conf=threshold, verbose=False)
        except Exception:
            logger.exception("YOLO inference failed")
            return []

        results: list[PerceptionResult] = []
        for pred in predictions:
            boxes = pred.boxes
            if boxes is None:
                continue
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                cls_id = int(box.cls[0])

                # Resolve the label
                label = self._label_map.get(cls_id)
                if label is None and hasattr(self._model, "names"):
                    label = self._model.names.get(cls_id, f"class_{cls_id}")
                if label is None:
                    label = f"class_{cls_id}"

                results.append(
                    PerceptionResult(
                        x=int(x1) + offset_x,
                        y=int(y1) + offset_y,
                        width=int(x2 - x1),
                        height=int(y2 - y1),
                        confidence=conf,
                        source=PerceptionSource.AI,
                        label=label,
                        metadata={"class_id": cls_id, "model": self._model_path},
                    )
                )
        return results

    def is_available(self) -> bool:
        return _YOLO_AVAILABLE

    # -- internals ------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        try:
            self._model = _YOLO_CLS(self._model_path)
            logger.info("YOLO model loaded: %s", self._model_path)
        except Exception:
            logger.warning("Failed to load YOLO model '%s' — AI provider disabled", self._model_path)
            self._model = None
