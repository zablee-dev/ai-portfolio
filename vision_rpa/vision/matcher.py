from __future__ import annotations

from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

from vision_rpa.vision.models import MatchResult


class VisionEngine:
    def __init__(
        self,
        scale_min: float = 0.5,
        scale_max: float = 1.5,
        scale_step: float = 0.1,
        fallback_scale_min: float = 0.4,
        fallback_scale_max: float = 1.8,
        method: int = cv2.TM_CCOEFF_NORMED,
    ) -> None:
        self.scale_min = scale_min
        self.scale_max = scale_max
        self.scale_step = scale_step
        self.fallback_scale_min = fallback_scale_min
        self.fallback_scale_max = fallback_scale_max
        self.method = method

    def find(
        self,
        frame: np.ndarray,
        template_paths: Iterable[Path | str],
        threshold: float = 0.82,
        roi: dict[str, int] | None = None,
        *,
        fixed_roi: bool = False,
    ) -> MatchResult | None:
        normalized_roi = self.normalize_roi(roi, frame.shape) if roi is not None else None
        attempts: list[tuple[np.ndarray, tuple[int, int], float, float]]

        if normalized_roi is None:
            attempts = [(frame, (0, 0), self.scale_min, self.scale_max)]
        else:
            roi_frame, offset = self._crop(frame, normalized_roi)
            attempts = [(roi_frame, offset, self.scale_min, self.scale_max)]
            if fixed_roi:
                attempts.append((roi_frame, offset, self.fallback_scale_min, self.fallback_scale_max))
            else:
                attempts.append((frame, (0, 0), self.fallback_scale_min, self.fallback_scale_max))

        best: MatchResult | None = None
        for search_frame, offset, scale_min, scale_max in attempts:
            result = self._search(search_frame, template_paths, scale_min, scale_max, self.scale_step)
            if result is None:
                continue
            candidate = self._offset_result(result, offset)
            if best is None or candidate.confidence > best.confidence:
                best = candidate
            if candidate.confidence >= threshold:
                return candidate
        return best if best and best.confidence >= threshold else None

    def exists(
        self,
        frame: np.ndarray,
        template_paths: Iterable[Path | str],
        threshold: float = 0.82,
        roi: dict[str, int] | None = None,
        *,
        fixed_roi: bool = False,
    ) -> bool:
        return self.find(frame, template_paths, threshold=threshold, roi=roi, fixed_roi=fixed_roi) is not None

    def build_fixed_roi(
        self,
        match: MatchResult,
        frame_shape: tuple[int, ...],
        padding: dict[str, float | int] | None = None,
    ) -> dict[str, int]:
        padding = padding or {}
        expand_left = int(padding.get("expand_left", match.width * 0.6))
        expand_top = int(padding.get("expand_top", match.height * 3.0))
        expand_right = int(padding.get("expand_right", match.width * 7.0))
        expand_bottom = int(padding.get("expand_bottom", match.height * 7.0))

        roi = {
            "left": match.x - expand_left,
            "top": match.y - expand_top,
            "width": match.width + expand_left + expand_right,
            "height": match.height + expand_top + expand_bottom,
        }
        return self.normalize_roi(roi, frame_shape) or roi

    def normalize_roi(self, roi: dict[str, int] | None, frame_shape: tuple[int, ...]) -> dict[str, int] | None:
        if roi is None:
            return None
        frame_height, frame_width = frame_shape[:2]
        left = min(max(int(roi["left"]), 0), frame_width - 1)
        top = min(max(int(roi["top"]), 0), frame_height - 1)
        right = min(max(left + int(roi["width"]), left + 1), frame_width)
        bottom = min(max(top + int(roi["height"]), top + 1), frame_height)
        return {
            "left": left,
            "top": top,
            "width": right - left,
            "height": bottom - top,
        }

    def _search(
        self,
        frame: np.ndarray,
        template_paths: Iterable[Path | str],
        scale_min: float,
        scale_max: float,
        scale_step: float,
    ) -> MatchResult | None:
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        best: MatchResult | None = None
        for template_path in template_paths:
            template = cv2.imread(str(template_path), cv2.IMREAD_GRAYSCALE)
            if template is None:
                continue

            for scale in self._iter_scales(scale_min, scale_max, scale_step):
                scaled = cv2.resize(template, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
                th, tw = scaled.shape[:2]
                fh, fw = gray_frame.shape[:2]
                if th < 4 or tw < 4 or th > fh or tw > fw:
                    continue

                confidence, location = self._match(gray_frame, scaled)
                if best is None or confidence > best.confidence:
                    best = MatchResult(
                        x=int(location[0]),
                        y=int(location[1]),
                        width=int(tw),
                        height=int(th),
                        confidence=float(confidence),
                        template_path=str(template_path),
                        scale=float(scale),
                    )
        return best

    def _match(self, gray_frame: np.ndarray, gray_template: np.ndarray) -> tuple[float, tuple[int, int]]:
        result = cv2.matchTemplate(gray_frame, gray_template, self.method)
        _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(result)
        return float(max_val), (int(max_loc[0]), int(max_loc[1]))

    def _iter_scales(self, scale_min: float, scale_max: float, scale_step: float) -> np.ndarray:
        return np.arange(scale_min, scale_max + 1e-9, scale_step)

    def _crop(self, frame: np.ndarray, roi: dict[str, int]) -> tuple[np.ndarray, tuple[int, int]]:
        left = int(roi["left"])
        top = int(roi["top"])
        right = left + int(roi["width"])
        bottom = top + int(roi["height"])
        return frame[top:bottom, left:right], (left, top)

    def _offset_result(self, result: MatchResult, offset: tuple[int, int]) -> MatchResult:
        return MatchResult(
            x=result.x + offset[0],
            y=result.y + offset[1],
            width=result.width,
            height=result.height,
            confidence=result.confidence,
            template_path=result.template_path,
            scale=result.scale,
        )
