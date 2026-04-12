"""Self-healing engine — automatically updates templates when matching fails.

When template matching fails and the AI provider finds the element, the
self-healer captures a fresh template from the current screen and stores it
alongside the original with version tracking.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from vision_rpa.perception.base import PerceptionResult, PerceptionSource

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class HealingRecord:
    """Metadata for one self-healing event."""

    template_name: str
    old_path: str
    new_path: str
    timestamp: float
    ai_confidence: float
    reason: str


class SelfHealingEngine:
    """Manages automatic template updates when detection fails.

    Storage layout per template::

        templates/{name}/
          v1.png        — original
          v2.png        — first heal
          meta.json     — version tracking

    The meta.json tracks::

        {
          "name": "submit-button",
          "versions": ["v1.png", "v2.png"],
          "active": "v2.png",
          "heal_count": 1,
          "last_healed": "2026-04-11T15:00:00"
        }
    """

    def __init__(self, templates_dir: str | Path) -> None:
        self._templates_dir = Path(templates_dir)
        self._templates_dir.mkdir(parents=True, exist_ok=True)
        self._history: list[HealingRecord] = []

    def heal(
        self,
        frame: np.ndarray,
        ai_result: PerceptionResult,
        template_path: str,
        *,
        padding: int = 10,
    ) -> str | None:
        """Capture a new template from *frame* at *ai_result*'s location.

        Returns the path to the new template, or ``None`` on failure.
        """
        original = Path(template_path)
        name = original.stem

        # Create versioned directory
        heal_dir = self._templates_dir / name
        heal_dir.mkdir(parents=True, exist_ok=True)

        # Load or create metadata
        meta_path = heal_dir / "meta.json"
        meta = self._load_meta(meta_path, name, str(original))

        # Crop the new template from the frame
        x1 = max(0, ai_result.x - padding)
        y1 = max(0, ai_result.y - padding)
        x2 = min(frame.shape[1], ai_result.x + ai_result.width + padding)
        y2 = min(frame.shape[0], ai_result.y + ai_result.height + padding)
        crop = frame[y1:y2, x1:x2]

        if crop.size == 0:
            logger.warning("Self-heal crop is empty for '%s'", name)
            return None

        # Determine version number
        version = len(meta["versions"]) + 1
        new_filename = f"v{version}.png"
        new_path = heal_dir / new_filename

        cv2.imwrite(str(new_path), crop)
        logger.info("Self-healing: created %s for '%s' (AI conf=%.3f)", new_path, name, ai_result.confidence)

        # Update metadata
        meta["versions"].append(new_filename)
        meta["active"] = new_filename
        meta["heal_count"] = meta.get("heal_count", 0) + 1
        meta["last_healed"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._save_meta(meta_path, meta)

        # Also copy to original location for backwards compatibility
        try:
            cv2.imwrite(str(original), crop)
        except Exception:
            logger.debug("Could not overwrite original template at %s", original)

        self._history.append(
            HealingRecord(
                template_name=name,
                old_path=str(original),
                new_path=str(new_path),
                timestamp=time.time(),
                ai_confidence=ai_result.confidence,
                reason="template_match_failed_ai_fallback",
            )
        )
        return str(new_path)

    def get_all_variants(self, template_path: str) -> list[str]:
        """Return all version paths for a template (for multi-variant matching)."""
        original = Path(template_path)
        name = original.stem
        heal_dir = self._templates_dir / name

        if not heal_dir.is_dir():
            return [template_path]

        meta_path = heal_dir / "meta.json"
        if not meta_path.exists():
            return [template_path]

        meta = self._load_meta(meta_path, name, template_path)
        return [str(heal_dir / v) for v in meta.get("versions", [])] + [template_path]

    @property
    def history(self) -> list[HealingRecord]:
        return list(self._history)

    @property
    def total_heals(self) -> int:
        return len(self._history)

    # -- internals ------------------------------------------------------------

    @staticmethod
    def _load_meta(path: Path, name: str, original_path: str) -> dict[str, Any]:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "name": name,
            "versions": [],
            "active": None,
            "heal_count": 0,
            "original": original_path,
        }

    @staticmethod
    def _save_meta(path: Path, meta: dict[str, Any]) -> None:
        path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
