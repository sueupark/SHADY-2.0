"""Detections produced by a tracker, before ground-plane projection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RawDetection:
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float
    track_id: int | None
    class_id: int = 0
    class_name: str = "person"

    @property
    def foot_point(self) -> tuple[float, float]:
        """Bottom-center of the box, used as the ground-contact estimate."""

        return ((self.x1 + self.x2) * 0.5, self.y2)
