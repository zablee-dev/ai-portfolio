from __future__ import annotations

from dataclasses import dataclass

import cv2
import mss
import numpy as np


@dataclass(slots=True)
class CaptureFrame:
    image: np.ndarray
    monitor: dict[str, int]


class ScreenCapture:
    def __init__(self) -> None:
        self._mss = mss.mss()

    def primary_monitor(self) -> dict[str, int]:
        monitor = self._mss.monitors[1]
        return {
            "left": int(monitor["left"]),
            "top": int(monitor["top"]),
            "width": int(monitor["width"]),
            "height": int(monitor["height"]),
        }

    def capture_fullscreen(self) -> CaptureFrame:
        return self.capture_region(self.primary_monitor())

    def capture_region(self, region: dict[str, int]) -> CaptureFrame:
        raw = np.array(self._mss.grab(region))
        bgr = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
        return CaptureFrame(image=bgr, monitor=region)

    def close(self) -> None:
        self._mss.close()
