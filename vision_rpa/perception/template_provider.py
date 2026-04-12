"""Template-matching perception provider — adapts the existing VisionEngine."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np

from vision_rpa.perception.base import PerceptionProvider, PerceptionResult, PerceptionSource
from vision_rpa.vision.matcher import VisionEngine
from vision_rpa.vision.models import MatchResult


class TemplateProvider(PerceptionProvider):
    """Wraps :class:`VisionEngine` behind the unified :class:`PerceptionProvider` interface.

    This is always available because it depends only on OpenCV which is a
    mandatory requirement.
    """

    def __init__(self, vision: VisionEngine | None = None) -> None:
        self._vision = vision or VisionEngine()

    # -- PerceptionProvider interface -----------------------------------------

    def detect(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.82,
    ) -> list[PerceptionResult]:
        """Find all *targets* (template file paths) in *frame*.

        We invoke the underlying engine once per target so that we can return
        multiple independent hits rather than only the single best match.
        """
        results: list[PerceptionResult] = []
        for target in targets:
            match = self._vision.find(
                frame,
                [Path(target)],
                threshold=threshold,
                roi=roi,
            )
            if match is not None:
                results.append(self._to_perception_result(match))
        return results

    def is_available(self) -> bool:
        return True

    # -- single-best convenience (used by fusion fallback) --------------------

    def find_best(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.82,
        fixed_roi: bool = False,
    ) -> PerceptionResult | None:
        """Return the single best match across all *targets*, or ``None``."""
        match = self._vision.find(
            frame,
            [Path(t) for t in targets],
            threshold=threshold,
            roi=roi,
            fixed_roi=fixed_roi,
        )
        return self._to_perception_result(match) if match else None

    # -- internals ------------------------------------------------------------

    @property
    def engine(self) -> VisionEngine:
        """Direct access to the underlying engine (needed by cache / ROI builder)."""
        return self._vision

    @staticmethod
    def _to_perception_result(match: MatchResult) -> PerceptionResult:
        return PerceptionResult(
            x=match.x,
            y=match.y,
            width=match.width,
            height=match.height,
            confidence=match.confidence,
            source=PerceptionSource.TEMPLATE,
            label=Path(match.template_path).stem,
            metadata={
                "template_path": match.template_path,
                "scale": match.scale,
            },
        )
