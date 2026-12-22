"""Sidewalk grid filled by projected foot points."""

from __future__ import annotations

from dataclasses import dataclass, field

from shady.occupancy.homography import GroundPlane


@dataclass
class OccupancyGrid:
    plane: GroundPlane
    frames: int = 0
    observations: list[list[int]] = field(init=False)
    track_ids: list[list[set[int]]] = field(init=False)
    off_grid: int = 0

    def __post_init__(self) -> None:
        self.n_cols = _span_count(self.plane.x_min, self.plane.x_max, self.plane.cell_m)
        self.n_rows = _span_count(self.plane.y_min, self.plane.y_max, self.plane.cell_m)
        self.observations = [[0 for _ in range(self.n_cols)] for _ in range(self.n_rows)]
        self.track_ids = [[set() for _ in range(self.n_cols)] for _ in range(self.n_rows)]

    def add_frame(self, points: list[tuple[float, float, int | None]]) -> None:
        """Record one frame. Each point is (ground_x_m, ground_y_m, track_id)."""

        self.frames += 1
        seen = set()
        for x, y, track_id in points:
            cell = self.cell_at(x, y)
            if cell is None:
                self.off_grid += 1
                continue
            row, col = cell
            if cell not in seen:
                self.observations[row][col] += 1
                seen.add(cell)
            if track_id is not None:
                self.track_ids[row][col].add(track_id)

    def cell_at(self, x: float, y: float) -> tuple[int, int] | None:
        if x < self.plane.x_min or y < self.plane.y_min:
            return None
        if x > self.plane.x_max or y > self.plane.y_max:
            return None
        col = int((x - self.plane.x_min) / self.plane.cell_m)
        row = int((y - self.plane.y_min) / self.plane.cell_m)
        if x == self.plane.x_max:
            col = self.n_cols - 1
        if y == self.plane.y_max:
            row = self.n_rows - 1
        if row < 0 or col < 0 or row >= self.n_rows or col >= self.n_cols:
            return None
        return row, col

    def density(self, row: int, col: int) -> float:
        if self.frames <= 0:
            return 0.0
        return self.observations[row][col] / self.frames

    def occupied_mask(self) -> list[list[bool]]:
        mask = []
        for row in range(self.n_rows):
            mask.append(
                [
                    self.observations[row][col] >= self.plane.min_observations
                    and self.density(row, col) >= self.plane.min_density
                    for col in range(self.n_cols)
                ]
            )
        return mask

    def cell_bounds(self, row: int, col: int) -> tuple[float, float, float, float]:
        x0 = self.plane.x_min + col * self.plane.cell_m
        y0 = self.plane.y_min + row * self.plane.cell_m
        x1 = min(self.plane.x_max, x0 + self.plane.cell_m)
        y1 = min(self.plane.y_max, y0 + self.plane.cell_m)
        return x0, y0, x1, y1


def _span_count(start: float, stop: float, step: float) -> int:
    count = int(round((stop - start) / step))
    if abs((start + count * step) - stop) > 1e-6:
        count = int((stop - start) / step)
        if start + count * step < stop - 1e-9:
            count += 1
    return max(1, count)
