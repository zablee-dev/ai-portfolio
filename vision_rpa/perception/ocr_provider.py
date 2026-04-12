"""OCR-based perception provider using EasyOCR.

Optional dependency — falls back gracefully when ``easyocr`` is not installed.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from vision_rpa.perception.base import PerceptionProvider, PerceptionResult, PerceptionSource

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy import
# ---------------------------------------------------------------------------
_EASYOCR_AVAILABLE = False
_easyocr_mod: Any = None

try:
    import easyocr as _easyocr_mod  # type: ignore[import-untyped]

    _EASYOCR_AVAILABLE = True
except ImportError:
    pass


class OCRProvider(PerceptionProvider):
    """EasyOCR-based text extractor.

    Returns :class:`PerceptionResult` items where *label* is the recognised
    text string and *metadata* includes the raw OCR detail.

    Parameters
    ----------
    languages
        Language codes understood by EasyOCR, e.g. ``["en"]``.
    """

    def __init__(self, languages: list[str] | None = None) -> None:
        self._languages = languages or ["en"]
        self._reader: Any = None
        self._loaded = False

    # -- PerceptionProvider interface -----------------------------------------

    def detect(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.3,
    ) -> list[PerceptionResult]:
        if not self.is_available():
            return []

        self._ensure_loaded()
        if self._reader is None:
            return []

        # Crop to ROI
        offset_x, offset_y = 0, 0
        ocr_frame = frame
        if roi is not None:
            left = int(roi["left"])
            top = int(roi["top"])
            right = left + int(roi["width"])
            bottom = top + int(roi["height"])
            ocr_frame = frame[top:bottom, left:right]
            offset_x, offset_y = left, top

        try:
            raw = self._reader.readtext(ocr_frame)
        except Exception:
            logger.exception("OCR inference failed")
            return []

        # Filter results by target keywords if provided, otherwise return all
        target_lower = [t.lower() for t in targets] if targets else []

        results: list[PerceptionResult] = []
        for bbox_points, text, conf in raw:
            if conf < threshold:
                continue

            # bbox_points is [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
            xs = [int(p[0]) for p in bbox_points]
            ys = [int(p[1]) for p in bbox_points]
            x = min(xs) + offset_x
            y = min(ys) + offset_y
            w = max(xs) - min(xs)
            h = max(ys) - min(ys)

            # If targets specified, only include matching text
            text_lower = text.lower().strip()
            if target_lower and not any(t in text_lower for t in target_lower):
                continue

            results.append(
                PerceptionResult(
                    x=x,
                    y=y,
                    width=max(w, 1),
                    height=max(h, 1),
                    confidence=float(conf),
                    source=PerceptionSource.OCR,
                    label=text.strip(),
                    metadata={"raw_text": text, "ocr_confidence": float(conf)},
                )
            )
        return results

    def is_available(self) -> bool:
        return _EASYOCR_AVAILABLE

    # -- convenience (used by verification) -----------------------------------

    def extract_text(
        self,
        frame: np.ndarray,
        roi: dict[str, int] | None = None,
        threshold: float = 0.3,
    ) -> list[PerceptionResult]:
        """Extract all text from *frame* without keyword filtering."""
        return self.detect(frame, [], roi=roi, threshold=threshold)

    def contains_text(
        self,
        frame: np.ndarray,
        expected: str,
        roi: dict[str, int] | None = None,
        threshold: float = 0.3,
    ) -> tuple[bool, float]:
        """Check whether *expected* text appears in *frame*.

        Returns ``(found, best_confidence)``.
        """
        results = self.detect(frame, [expected], roi=roi, threshold=threshold)
        if not results:
            return False, 0.0
        best = max(results, key=lambda r: r.confidence)
        return True, best.confidence

    # -- internals ------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        try:
            self._reader = _easyocr_mod.Reader(self._languages, gpu=False)
            logger.info("EasyOCR reader loaded for: %s", self._languages)
        except Exception:
            logger.warning("Failed to initialise EasyOCR — OCR provider disabled")
            self._reader = None
