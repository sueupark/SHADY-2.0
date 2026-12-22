"""Image-to-ground homography.

`calibration_source: defined` means the point pairs are a project assumption.
`calibration_source: measured` means the user supplied a measured correspondence.
The math is the same. The label is what later reports have to quote.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml


@dataclass(frozen=True)
class GroundPlane:
    matrix: np.ndarray
    calibration_source: str
    cell_m: float
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    min_density: float
    min_observations: int
    reference_width: int
    reference_height: int
    scale_x: float
    scale_y: float
    image_points: tuple[tuple[float, float], ...]
    world_points: tuple[tuple[float, float], ...]

    def project(self, u: float, v: float) -> tuple[float, float] | None:
        point = np.array([[[u, v]]], dtype=np.float32)
        import cv2

        projected = cv2.perspectiveTransform(point, self.matrix).reshape(2)
        x, y = float(projected[0]), float(projected[1])
        if not np.isfinite(x) or not np.isfinite(y):
            return None
        return x, y

    def to_meta(self) -> dict:
        note = (
            "Point pairs were measured for this camera."
            if self.calibration_source == "measured"
            else "Point pairs are a defined assumption, not a measured calibration. "
            "Scaled image points are still that assumption."
        )
        return {
            "calibration_source": self.calibration_source,
            "reference_width": self.reference_width,
            "reference_height": self.reference_height,
            "scale_x": self.scale_x,
            "scale_y": self.scale_y,
            "image_points": [list(p) for p in self.image_points],
            "world_points": [list(p) for p in self.world_points],
            "cell_m": self.cell_m,
            "x_min": self.x_min,
            "x_max": self.x_max,
            "y_min": self.y_min,
            "y_max": self.y_max,
            "min_density": self.min_density,
            "min_observations": self.min_observations,
            "note": note,
        }


def _pairs(value, name: str) -> list[tuple[float, float]]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{name} must contain 4 points")
    points = []
    for item in value:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError(f"{name} points must be [x, y]")
        points.append((float(item[0]), float(item[1])))
    return points


def ground_plane_from_mapping(
    image_points: list[tuple[float, float]],
    world_points: list[tuple[float, float]],
    *,
    calibration_source: str,
    cell_m: float,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    min_density: float,
    min_observations: int,
    reference_width: int,
    reference_height: int,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> GroundPlane:
    if calibration_source not in {"defined", "measured"}:
        raise ValueError("calibration_source must be defined or measured")
    if len(image_points) != 4 or len(world_points) != 4:
        raise ValueError("homography requires 4 image points and 4 world points")
    if cell_m <= 0:
        raise ValueError("cell_m must be > 0")
    if x_max <= x_min or y_max <= y_min:
        raise ValueError("grid max must be greater than grid min")
    if not 0.0 <= min_density <= 1.0:
        raise ValueError("min_density must be in [0, 1]")
    if min_observations < 1:
        raise ValueError("min_observations must be >= 1")
    src = np.array(image_points, dtype=np.float32)
    dst = np.array(world_points, dtype=np.float32)
    import cv2

    matrix, _ = cv2.findHomography(src, dst)
    if matrix is None:
        raise ValueError("cv2.findHomography failed for these point pairs")
    return GroundPlane(
        matrix=matrix,
        calibration_source=calibration_source,
        cell_m=cell_m,
        x_min=x_min,
        x_max=x_max,
        y_min=y_min,
        y_max=y_max,
        min_density=min_density,
        min_observations=min_observations,
        reference_width=reference_width,
        reference_height=reference_height,
        scale_x=scale_x,
        scale_y=scale_y,
        image_points=tuple(image_points),
        world_points=tuple(world_points),
    )


def load_ground_plane(path: Path, frame_width: int, frame_height: int) -> GroundPlane:
    raw = yaml.safe_load(path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must be a mapping")
    reference_width = int(raw.get("reference_width", frame_width))
    reference_height = int(raw.get("reference_height", frame_height))
    if reference_width <= 0 or reference_height <= 0:
        raise ValueError("reference frame size must be positive")
    scale_x = frame_width / reference_width
    scale_y = frame_height / reference_height
    image_points = [
        (u * scale_x, v * scale_y) for u, v in _pairs(raw.get("image_points"), "image_points")
    ]
    world_points = _pairs(raw.get("world_points"), "world_points")
    grid = raw.get("grid") or {}
    coverage = raw.get("coverage") or {}
    return ground_plane_from_mapping(
        image_points,
        world_points,
        calibration_source=str(raw.get("calibration_source", "defined")),
        cell_m=float(grid.get("cell_m", 0.5)),
        x_min=float(grid.get("x_min", 0.0)),
        x_max=float(grid.get("x_max", 3.0)),
        y_min=float(grid.get("y_min", 0.0)),
        y_max=float(grid.get("y_max", 12.0)),
        min_density=float(coverage.get("min_density", 0.15)),
        min_observations=int(coverage.get("min_observations", 5)),
        reference_width=reference_width,
        reference_height=reference_height,
        scale_x=scale_x,
        scale_y=scale_y,
    )
