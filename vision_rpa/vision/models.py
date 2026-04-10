from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class MatchResult:
    x: int
    y: int
    width: int
    height: int
    confidence: float
    template_path: str
    scale: float

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.width // 2, self.y + self.height // 2


@dataclass(slots=True)
class TemplateBundle:
    name: str
    variants: list[Path]
