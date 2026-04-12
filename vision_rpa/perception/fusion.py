"""Perception fusion — combines template, AI, OCR, and spatial context.

The fusion engine is the main entry point for the action engine.  It runs
all available providers, merges overlapping detections, and returns a ranked
list of candidates scored by a configurable weighted formula::

    final_score = w1*ai + w2*template + w3*ocr + w4*spatial
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from vision_rpa.perception.ai_provider import AIProvider
from vision_rpa.perception.base import FusionWeights, PerceptionProvider, PerceptionResult, PerceptionSource
from vision_rpa.perception.cache import ROIPredictor, TemplateCache
from vision_rpa.perception.context_reasoner import ContextReasoner
from vision_rpa.perception.ocr_provider import OCRProvider
from vision_rpa.perception.self_healing import SelfHealingEngine
from vision_rpa.perception.template_provider import TemplateProvider
from vision_rpa.vision.matcher import VisionEngine

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class FusedCandidate:
    """A detection candidate with a fused score from multiple sources."""

    result: PerceptionResult
    fused_score: float
    contributing_sources: list[str] = field(default_factory=list)
    source_scores: dict[str, float] = field(default_factory=dict)


class PerceptionFusion:
    """Multi-source perception with weighted fusion.

    Orchestrates:
        1. **Template matching** (always available)
        2. **AI detection** (optional — via YOLO)
        3. **OCR** (optional — via EasyOCR)
        4. **Context reasoning** (spatial relationships)
        5. **Self-healing** (on template failure + AI success)

    Usage::

        fusion = PerceptionFusion(templates_dir="templates/")
        candidates = fusion.detect(frame, ["templates/demo-assets/name-label.png"])
        best = candidates[0] if candidates else None
    """

    IOU_MERGE_THRESHOLD: float = 0.3

    def __init__(
        self,
        vision: VisionEngine | None = None,
        templates_dir: str = "templates",
        weights: FusionWeights | None = None,
    ) -> None:
        self.weights = weights or FusionWeights()

        # Providers
        self.template = TemplateProvider(vision or VisionEngine())
        self.ai = AIProvider()
        self.ocr = OCRProvider()

        # Support systems
        self.reasoner = ContextReasoner()
        self.cache = TemplateCache()
        self.roi_predictor = ROIPredictor()
        self.healer = SelfHealingEngine(templates_dir)

    def detect(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.5,
        context_hints: list[PerceptionResult] | None = None,
    ) -> list[FusedCandidate]:
        """Run all providers and return ranked candidates.

        Parameters
        ----------
        frame
            BGR screenshot.
        targets
            Template file paths or element names to detect.
        roi
            Optional region-of-interest to restrict the search.
        threshold
            Minimum fused score to include in results.
        context_hints
            Previously detected elements for spatial reasoning.
        """
        # Try ROI prediction if none provided
        if roi is None and targets:
            predicted_roi = self.roi_predictor.predict(targets[0])
            if predicted_roi is not None:
                roi = predicted_roi

        # 1. Template matching
        template_results = self.template.detect(frame, targets, roi=roi, threshold=0.5)

        # 2. AI detection (if available)
        ai_results: list[PerceptionResult] = []
        if self.ai.is_available():
            ai_results = self.ai.detect(frame, targets, roi=roi, threshold=0.3)

        # 3. OCR (if available and targets suggest text)
        ocr_results: list[PerceptionResult] = []
        if self.ocr.is_available():
            # Extract text labels from target paths for OCR matching
            ocr_targets = [self._path_to_label(t) for t in targets]
            ocr_targets = [t for t in ocr_targets if t]
            if ocr_targets:
                ocr_results = self.ocr.detect(frame, ocr_targets, roi=roi, threshold=0.3)

        # 4. Self-healing: if template failed but AI found something
        if not template_results and ai_results and targets:
            best_ai = max(ai_results, key=lambda r: r.confidence)
            if best_ai.confidence > 0.6:
                healed = self.healer.heal(frame, best_ai, targets[0])
                if healed:
                    logger.info("Self-healed template for %s", targets[0])

        # 5. Merge all results
        all_results = template_results + ai_results + ocr_results
        if not all_results:
            return []

        # 6. Merge overlapping detections
        merged = self._merge_overlapping(all_results)

        # 7. Score each merged group
        context = list(context_hints or [])
        candidates: list[FusedCandidate] = []
        for group in merged:
            candidate = self._score_group(group, context)
            if candidate.fused_score >= threshold:
                candidates.append(candidate)
                # Update ROI predictor with successful detection
                if targets:
                    r = candidate.result
                    scale = r.metadata.get("scale", 1.0)
                    self.roi_predictor.update(
                        targets[0], r.x, r.y, r.width, r.height, scale, frame.shape,
                    )

        # Sort by fused score descending
        candidates.sort(key=lambda c: c.fused_score, reverse=True)
        return candidates

    def detect_best(
        self,
        frame: np.ndarray,
        targets: list[str],
        *,
        roi: dict[str, int] | None = None,
        threshold: float = 0.5,
    ) -> PerceptionResult | None:
        """Convenience: return the single best detection or ``None``."""
        candidates = self.detect(frame, targets, roi=roi, threshold=threshold)
        return candidates[0].result if candidates else None

    # -- internals ------------------------------------------------------------

    def _merge_overlapping(
        self, results: list[PerceptionResult],
    ) -> list[list[PerceptionResult]]:
        """Group overlapping detections (IoU > threshold) together."""
        used = [False] * len(results)
        groups: list[list[PerceptionResult]] = []

        for i, r1 in enumerate(results):
            if used[i]:
                continue
            group = [r1]
            used[i] = True
            for j in range(i + 1, len(results)):
                if used[j]:
                    continue
                if r1.iou(results[j]) > self.IOU_MERGE_THRESHOLD:
                    group.append(results[j])
                    used[j] = True
            groups.append(group)
        return groups

    def _score_group(
        self,
        group: list[PerceptionResult],
        context: list[PerceptionResult],
    ) -> FusedCandidate:
        """Score a group of overlapping detections using weighted fusion."""
        source_scores: dict[str, float] = {}
        contributing: list[str] = []

        # Find best score per source
        for r in group:
            src = r.source.value
            if src not in source_scores or r.confidence > source_scores[src]:
                source_scores[src] = r.confidence
                contributing.append(src)

        # Compute weighted fusion score
        score = 0.0
        score += source_scores.get("ai", 0.0) * self.weights.ai
        score += source_scores.get("template", 0.0) * self.weights.template
        score += source_scores.get("ocr", 0.0) * self.weights.ocr

        # Spatial consistency score
        best = max(group, key=lambda r: r.confidence)
        if context:
            spatial = self.reasoner.compute_spatial_consistency(best, context)
        else:
            spatial = 0.5  # neutral when no context
        score += spatial * self.weights.spatial
        source_scores["spatial"] = spatial

        # Normalize to [0, 1]
        max_possible = self.weights.ai + self.weights.template + self.weights.ocr + self.weights.spatial
        normalized = score / max_possible if max_possible > 0 else score

        # Boost if multiple sources agree
        unique_sources = set(contributing)
        if len(unique_sources) >= 2:
            normalized = min(1.0, normalized * 1.1)
        if len(unique_sources) >= 3:
            normalized = min(1.0, normalized * 1.05)

        return FusedCandidate(
            result=best,
            fused_score=round(normalized, 4),
            contributing_sources=list(unique_sources),
            source_scores=source_scores,
        )

    @staticmethod
    def _path_to_label(template_path: str) -> str:
        """Extract a readable label from a template path for OCR matching.

        ``'demo-assets/name-label.png'`` → ``'name'``
        """
        from pathlib import Path

        stem = Path(template_path).stem  # "name-label"
        # Remove common suffixes
        for suffix in ("-label", "-button", "-badge", "-ready", "-input"):
            if stem.endswith(suffix):
                return stem[: -len(suffix)]
        return stem
