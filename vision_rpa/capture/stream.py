"""MJPEG live screen stream with detection overlays."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, AsyncIterator

import cv2
import numpy as np

from vision_rpa.capture.screen_capture import ScreenCapture

logger = logging.getLogger(__name__)


class ScreenStreamer:
    """Generates MJPEG frames from screen capture with optional overlays.

    Features:
        - Configurable FPS cap
        - Bounding box overlay for active detections
        - Cursor position marker
        - Step label text
        - JPEG compression for bandwidth efficiency
    """

    def __init__(
        self,
        capture: ScreenCapture,
        fps: int = 10,
        quality: int = 55,
        scale: float = 0.5,
    ) -> None:
        self._capture = capture
        self._fps = fps
        self._quality = quality
        self._scale = scale
        self._overlays: list[dict[str, Any]] = []
        self._cursor: tuple[int, int] | None = None
        self._step_label: str = ""
        self._running = False

    # -- overlay management ---------------------------------------------------

    def set_overlays(self, detections: list[dict[str, Any]]) -> None:
        """Update bounding box overlays from perception results."""
        self._overlays = detections

    def set_cursor(self, position: tuple[int, int]) -> None:
        self._cursor = position

    def set_step_label(self, label: str) -> None:
        self._step_label = label

    def clear_overlays(self) -> None:
        self._overlays = []
        self._cursor = None
        self._step_label = ""

    # -- streaming -------------------------------------------------------------

    async def generate_frames(self) -> AsyncIterator[bytes]:
        """Yield MJPEG frames as raw bytes with multipart boundaries."""
        self._running = True
        interval = 1.0 / self._fps

        try:
            while self._running:
                start = time.monotonic()

                frame = self._capture_and_annotate()
                jpeg = self._encode_jpeg(frame)

                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                )

                elapsed = time.monotonic() - start
                sleep_time = max(0, interval - elapsed)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
        finally:
            self._running = False

    def stop(self) -> None:
        self._running = False

    # -- frame capture + annotation -------------------------------------------

    def _capture_and_annotate(self) -> np.ndarray:
        """Capture screen and draw overlays."""
        frame = self._capture.capture_fullscreen().image

        # Scale down for bandwidth
        if self._scale != 1.0:
            frame = cv2.resize(frame, None, fx=self._scale, fy=self._scale)

        scale = self._scale

        # Draw bounding boxes
        for det in self._overlays:
            x1 = int(det.get("x", 0) * scale)
            y1 = int(det.get("y", 0) * scale)
            x2 = x1 + int(det.get("width", 0) * scale)
            y2 = y1 + int(det.get("height", 0) * scale)
            source = det.get("source", "template")

            # Color by source
            color = {
                "template": (0, 255, 0),    # green
                "ai": (0, 165, 255),         # orange
                "ocr": (255, 180, 0),        # blue
            }.get(source, (255, 255, 255))

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # Label
            label = det.get("label", "")
            conf = det.get("confidence", 0)
            text = f"{label} {conf:.0%}"
            cv2.putText(frame, text, (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

        # Draw cursor
        if self._cursor:
            cx = int(self._cursor[0] * scale)
            cy = int(self._cursor[1] * scale)
            cv2.circle(frame, (cx, cy), 8, (0, 0, 255), 2)
            cv2.circle(frame, (cx, cy), 3, (0, 0, 255), -1)

        # Draw step label
        if self._step_label:
            cv2.putText(
                frame,
                f"Step: {self._step_label}",
                (10, frame.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (200, 200, 200),
                1,
            )

        return frame

    def _encode_jpeg(self, frame: np.ndarray) -> bytes:
        _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self._quality])
        return buffer.tobytes()
