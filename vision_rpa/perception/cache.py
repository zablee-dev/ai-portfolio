"""LRU caching for templates and ROI predictions."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class CachedROI:
    """Remembered region where an element was last seen."""

    roi: dict[str, int]
    last_scale: float
    hit_count: int = 0
    last_used: float = 0.0


class TemplateCache:
    """In-memory LRU cache for loaded template images.

    Avoids repeated disk I/O during multi-scale matching.
    """

    def __init__(self, max_size: int = 64) -> None:
        self._max_size = max_size
        self._cache: dict[str, np.ndarray] = {}
        self._access_order: list[str] = []

    def get(self, path: str) -> np.ndarray | None:
        """Return the cached grayscale template or ``None``."""
        img = self._cache.get(path)
        if img is not None:
            # Move to end (most-recently used)
            if path in self._access_order:
                self._access_order.remove(path)
            self._access_order.append(path)
        return img

    def load(self, path: str) -> np.ndarray | None:
        """Load from cache or disk.  Returns grayscale ``ndarray`` or ``None``."""
        cached = self.get(path)
        if cached is not None:
            return cached

        img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None

        # Evict if over capacity
        while len(self._cache) >= self._max_size and self._access_order:
            evict = self._access_order.pop(0)
            self._cache.pop(evict, None)

        self._cache[path] = img
        self._access_order.append(path)
        return img

    def invalidate(self, path: str) -> None:
        """Remove a specific entry (e.g. after self-healing update)."""
        self._cache.pop(path, None)
        if path in self._access_order:
            self._access_order.remove(path)

    def clear(self) -> None:
        self._cache.clear()
        self._access_order.clear()

    @property
    def size(self) -> int:
        return len(self._cache)


class ROIPredictor:
    """Predicts where a UI element is likely to be based on recent history.

    After a successful detection the caller calls :meth:`update`.  On the
    next detection attempt :meth:`predict` returns the last known ROI with
    generous padding so the search region is small but reliable.
    """

    def __init__(self, padding_factor: float = 2.0, max_age: float = 30.0) -> None:
        self._entries: dict[str, CachedROI] = {}
        self._padding = padding_factor
        self._max_age = max_age

    def predict(self, key: str) -> dict[str, int] | None:
        """Return predicted ROI for *key*, or ``None`` if unknown / stale."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        if time.monotonic() - entry.last_used > self._max_age:
            del self._entries[key]
            return None
        entry.hit_count += 1
        return entry.roi

    def predict_scale(self, key: str) -> tuple[float, float] | None:
        """Return (scale_min, scale_max) centred on last known scale."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        return (max(0.3, entry.last_scale - 0.2), min(2.0, entry.last_scale + 0.2))

    def update(
        self,
        key: str,
        x: int,
        y: int,
        width: int,
        height: int,
        scale: float,
        frame_shape: tuple[int, ...],
    ) -> None:
        """Record where *key* was just found."""
        pad_w = int(width * self._padding)
        pad_h = int(height * self._padding)
        fh, fw = frame_shape[:2]
        roi = {
            "left": max(0, x - pad_w),
            "top": max(0, y - pad_h),
            "width": min(width + 2 * pad_w, fw - max(0, x - pad_w)),
            "height": min(height + 2 * pad_h, fh - max(0, y - pad_h)),
        }
        self._entries[key] = CachedROI(
            roi=roi,
            last_scale=scale,
            hit_count=0,
            last_used=time.monotonic(),
        )

    def clear(self) -> None:
        self._entries.clear()
