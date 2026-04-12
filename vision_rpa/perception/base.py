"""Base types and abstract provider interface for the perception layer."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class PerceptionSource(str, Enum):
    """Origin of a detection result."""

    TEMPLATE = "template"
    AI = "ai"
    OCR = "ocr"
    CONTEXT = "context"


@dataclass(slots=True)
class PerceptionResult:
    """A single detected UI element from any perception provider."""

    x: int
    y: int
    width: int
    height: int
    confidence: float
    source: PerceptionSource
    label: str
    metadata: dict[str, Any] = field(default_factory=dict)

    # --- derived properties ---------------------------------------------------

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.width // 2, self.y + self.height // 2

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        """(x1, y1, x2, y2)."""
        return self.x, self.y, self.x + self.width, self.y + self.height

    @property
    def area(self) -> int:
        return self.width * self.height

    # --- utility --------------------------------------------------------------

    def iou(self, other: PerceptionResult) -> float:
        """Intersection-over-union with *other*."""
        x1 = max(self.x, other.x)
        y1 = max(self.y, other.y)
        x2 = min(self.x + self.width, other.x + other.width)
        y2 = min(self.y + self.height, other.y + other.height)
        if x2 <= x1 or y2 <= y1:
            return 0.0
        inter = (x2 - x1) * (y2 - y1)
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    def distance_to(self, other: PerceptionResult) -> float:
        """Euclidean distance between centres."""
        import math

        return math.dist(self.center, other.center)

    def to_dict(self) -> dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "confidence": round(self.confidence, 4),
            "source": self.source.value,
            "label": self.label,
            "bbox": list(self.bbox),
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class FusionWeights:
    """Tuning knobs for the perception fusion scorer."""

    ai: float = 0.40
    template: float = 0.30
    ocr: float = 0.15
    spatial: float = 0.15


class PerceptionProvider(ABC):
    """Interface that every perception back-end must implement."""

    @abstractmethod
    def detect(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.5,
    ) -> list[PerceptionResult]:
        """Return all detections for *targets* in *frame*."""

    @abstractmethod
    def is_available(self) -> bool:
        """``True`` when the provider's runtime dependencies are satisfied."""
