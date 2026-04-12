"""Step-level trace recording for replay and debugging.

Each automation run is recorded as a series of :class:`StepTrace` entries
stored on disk under ``traces/{run_id}/``.  The replay frontend reads these
traces to render step-by-step playback with frames, detections, decisions,
and verification scores.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class StepTrace:
    """Everything captured about one step execution."""

    step_id: str
    row_id: int
    timestamp: str
    duration_ms: float

    # Frames (paths to saved JPEG files)
    frame_before: str = ""
    frame_after: str = ""

    # Perception results
    detections: list[dict[str, Any]] = field(default_factory=list)
    candidate_count: int = 0
    best_candidate: dict[str, Any] | None = None

    # Decision
    decision: dict[str, Any] = field(default_factory=dict)

    # Action
    action_type: str = ""
    action_target: tuple[int, int] | None = None
    action_value: str | None = None

    # Verification
    verification: dict[str, Any] = field(default_factory=dict)

    # Outcome
    success: bool = False
    error: str | None = None
    retry_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d


class TraceRecorder:
    """Records step-level traces to disk for offline replay.

    Storage layout::

        traces/
          {run_id}/
            manifest.json       ← run metadata + ordered step list
            frames/
              {step_id}_before.jpg
              {step_id}_after.jpg
    """

    def __init__(self, traces_dir: str | Path = "traces") -> None:
        self._traces_dir = Path(traces_dir)
        self._traces_dir.mkdir(parents=True, exist_ok=True)
        self._run_id: str | None = None
        self._run_dir: Path | None = None
        self._frames_dir: Path | None = None
        self._steps: list[dict[str, Any]] = []
        self._run_start: float = 0.0

    # -- lifecycle -------------------------------------------------------------

    def start_run(self, run_id: str, metadata: dict[str, Any] | None = None) -> None:
        """Begin recording a new automation run."""
        self._run_id = run_id
        self._run_dir = self._traces_dir / run_id
        self._frames_dir = self._run_dir / "frames"
        self._frames_dir.mkdir(parents=True, exist_ok=True)
        self._steps = []
        self._run_start = time.time()

        # Write initial manifest
        manifest = {
            "run_id": run_id,
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "status": "running",
            "metadata": metadata or {},
            "steps": [],
        }
        self._write_manifest(manifest)
        logger.info("Trace recording started: %s", run_id)

    def record_step(self, trace: StepTrace) -> None:
        """Record one step trace."""
        if self._run_dir is None:
            return
        self._steps.append(trace.to_dict())
        # Update manifest with latest steps
        self._update_manifest()

    def save_frame(self, step_id: str, tag: str, frame: np.ndarray) -> str:
        """Save a frame image and return its relative path."""
        if self._frames_dir is None:
            return ""
        filename = f"{step_id}_{tag}.jpg"
        path = self._frames_dir / filename
        cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return f"frames/{filename}"

    def end_run(self, status: str = "completed") -> None:
        """Finalise the run recording."""
        if self._run_dir is None:
            return
        self._update_manifest(status=status)
        logger.info("Trace recording completed: %s (%s)", self._run_id, status)
        self._run_id = None
        self._run_dir = None

    # -- read API (for replay endpoints) ---------------------------------------

    def list_runs(self) -> list[dict[str, Any]]:
        """List all recorded runs."""
        runs = []
        for d in sorted(self._traces_dir.iterdir()):
            if not d.is_dir():
                continue
            manifest = d / "manifest.json"
            if manifest.exists():
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    runs.append({
                        "run_id": data.get("run_id", d.name),
                        "started_at": data.get("started_at"),
                        "status": data.get("status"),
                        "step_count": len(data.get("steps", [])),
                    })
                except Exception:
                    pass
        return runs

    def load_run(self, run_id: str) -> dict[str, Any] | None:
        """Load the full manifest for *run_id*."""
        path = self._traces_dir / run_id / "manifest.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def get_frame_path(self, run_id: str, filename: str) -> Path | None:
        """Return the absolute path to a trace frame image."""
        path = self._traces_dir / run_id / "frames" / filename
        return path if path.exists() else None

    # -- internals -------------------------------------------------------------

    def _write_manifest(self, data: dict[str, Any]) -> None:
        if self._run_dir is None:
            return
        path = self._run_dir / "manifest.json"
        path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    def _update_manifest(self, status: str | None = None) -> None:
        if self._run_dir is None:
            return
        manifest_path = self._run_dir / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            manifest = {"run_id": self._run_id}

        manifest["steps"] = self._steps
        manifest["step_count"] = len(self._steps)
        if status:
            manifest["status"] = status
            manifest["ended_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            manifest["duration_s"] = round(time.time() - self._run_start, 1)

        self._write_manifest(manifest)
