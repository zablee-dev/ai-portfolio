"""Streaming response helpers for the dashboard API."""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import StreamingResponse

from vision_rpa.capture.stream import ScreenStreamer


def create_stream_response(streamer: ScreenStreamer) -> StreamingResponse:
    """Create a FastAPI ``StreamingResponse`` for MJPEG live screen view."""
    return StreamingResponse(
        streamer.generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
