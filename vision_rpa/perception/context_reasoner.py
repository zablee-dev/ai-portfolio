"""Context-aware spatial reasoning for UI elements.

The reasoner understands layout relationships between detected elements
(label → input field, button → nearby text, form grouping) and provides
a spatial-consistency score used in the perception fusion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

from vision_rpa.perception.base import PerceptionResult


@dataclass(slots=True)
class FormGroup:
    """Cluster of spatially related UI elements."""

    elements: list[PerceptionResult]
    bbox: tuple[int, int, int, int]  # enclosing rectangle (x1, y1, x2, y2)

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bbox
        return (x1 + x2) // 2, (y1 + y2) // 2


class ContextReasoner:
    """Spatial reasoning over a set of perception results.

    Typical use:
        1. Perception providers detect raw elements.
        2. The reasoner enriches those detections with spatial context
           (e.g. "this label is likely associated with the input to its right").
        3. The fusion engine uses the spatial-consistency score as a weight.
    """

    # Maximum pixel distance for label→input association
    MAX_LABEL_INPUT_GAP_X: int = 400
    MAX_LABEL_INPUT_GAP_Y: int = 80
    # Maximum gap for grouping form elements
    GROUP_GAP_THRESHOLD: int = 120

    # -- public API -----------------------------------------------------------

    def find_related_input(
        self,
        label_result: PerceptionResult,
        all_results: Sequence[PerceptionResult],
    ) -> PerceptionResult | None:
        """Given a detected *label*, find the most likely input field.

        Strategy (priority order):
            1. Element directly to the **right** of the label within threshold.
            2. Element directly **below** the label within threshold.
        """
        candidates: list[tuple[float, PerceptionResult]] = []
        lx, ly = label_result.center

        for r in all_results:
            if r is label_result:
                continue
            rx, ry = r.center
            dx = rx - lx
            dy = ry - ly

            # Candidate to the right (same row)
            if 0 < dx <= self.MAX_LABEL_INPUT_GAP_X and abs(dy) <= self.MAX_LABEL_INPUT_GAP_Y:
                score = 1.0 / (1.0 + math.sqrt(dx * dx + dy * dy))
                candidates.append((score, r))

            # Candidate below (next row)
            elif 0 < dy <= self.MAX_LABEL_INPUT_GAP_Y and abs(dx) <= self.MAX_LABEL_INPUT_GAP_X // 2:
                score = 0.5 / (1.0 + math.sqrt(dx * dx + dy * dy))
                candidates.append((score, r))

        if not candidates:
            return None
        candidates.sort(key=lambda c: c[0], reverse=True)
        return candidates[0][1]

    def group_form_elements(
        self,
        results: Sequence[PerceptionResult],
    ) -> list[FormGroup]:
        """Cluster elements into logical form groups using spatial proximity.

        Uses simple single-linkage clustering — if any element in group A is
        within ``GROUP_GAP_THRESHOLD`` px of any element in group B, the two
        groups merge.
        """
        if not results:
            return []

        # Start with each element in its own group
        groups: list[list[PerceptionResult]] = [[r] for r in results]

        changed = True
        while changed:
            changed = False
            merged: list[list[PerceptionResult]] = []
            used = [False] * len(groups)
            for i, g1 in enumerate(groups):
                if used[i]:
                    continue
                current = list(g1)
                used[i] = True
                for j in range(i + 1, len(groups)):
                    if used[j]:
                        continue
                    if self._groups_close(current, groups[j]):
                        current.extend(groups[j])
                        used[j] = True
                        changed = True
                merged.append(current)
            groups = merged

        return [
            FormGroup(
                elements=grp,
                bbox=self._enclosing_bbox(grp),
            )
            for grp in groups
        ]

    def compute_spatial_consistency(
        self,
        target: PerceptionResult,
        context: Sequence[PerceptionResult],
    ) -> float:
        """How consistent is *target*'s position relative to *context* elements?

        Returns a score in ``[0, 1]`` where 1 means the target is surrounded
        by logically related elements (same form area, reasonable spacing).
        """
        if not context:
            return 0.5  # neutral when no context available

        distances = [target.distance_to(c) for c in context]
        avg_dist = sum(distances) / len(distances)
        min_dist = min(distances)

        # Nearby context elements boost the score
        proximity_score = max(0.0, 1.0 - min_dist / 500.0)

        # Being within a form group boosts the score
        groups = self.group_form_elements([target, *context])
        in_group_with_others = any(
            target in g.elements and len(g.elements) > 1 for g in groups
        )
        group_score = 1.0 if in_group_with_others else 0.3

        # Alignment score — check if things are grid-aligned
        alignment_score = self._alignment_score(target, context)

        return (proximity_score * 0.4 + group_score * 0.35 + alignment_score * 0.25)

    # -- internals ------------------------------------------------------------

    def _groups_close(self, g1: list[PerceptionResult], g2: list[PerceptionResult]) -> bool:
        for a in g1:
            for b in g2:
                if a.distance_to(b) <= self.GROUP_GAP_THRESHOLD:
                    return True
        return False

    @staticmethod
    def _enclosing_bbox(elements: list[PerceptionResult]) -> tuple[int, int, int, int]:
        x1 = min(e.x for e in elements)
        y1 = min(e.y for e in elements)
        x2 = max(e.x + e.width for e in elements)
        y2 = max(e.y + e.height for e in elements)
        return x1, y1, x2, y2

    @staticmethod
    def _alignment_score(target: PerceptionResult, context: Sequence[PerceptionResult]) -> float:
        """Check if *target* shares x or y alignment with context elements."""
        tx, ty = target.center
        aligned = 0
        for c in context:
            cx, cy = c.center
            if abs(tx - cx) < 20 or abs(ty - cy) < 20:
                aligned += 1
        return min(aligned / max(len(context), 1), 1.0)
