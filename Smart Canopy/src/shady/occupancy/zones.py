"""Occupied cells grouped into zones and sidewalk-length coverage segments.

A zone is a coverage request. It is not an actuator command.
"""

from __future__ import annotations

from shady.occupancy.grid import OccupancyGrid


def _components(mask: list[list[bool]]) -> list[list[tuple[int, int]]]:
    if not mask:
        return []
    rows = len(mask)
    cols = len(mask[0])
    seen = [[False for _ in range(cols)] for _ in range(rows)]
    found: list[list[tuple[int, int]]] = []
    for row in range(rows):
        for col in range(cols):
            if not mask[row][col] or seen[row][col]:
                continue
            stack = [(row, col)]
            seen[row][col] = True
            cells: list[tuple[int, int]] = []
            while stack:
                y, x = stack.pop()
                cells.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < rows and 0 <= nx < cols and mask[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((ny, nx))
            found.append(cells)
    return found


def coverage_report(grid: OccupancyGrid) -> dict:
    mask = grid.occupied_mask()
    zones = []
    for index, cells in enumerate(_components(mask), start=1):
        bounds = [grid.cell_bounds(r, c) for r, c in cells]
        track_ids = sorted({tid for r, c in cells for tid in grid.track_ids[r][c]})
        zones.append(
            {
                "id": index,
                "x_min_m": min(item[0] for item in bounds),
                "y_min_m": min(item[1] for item in bounds),
                "x_max_m": max(item[2] for item in bounds),
                "y_max_m": max(item[3] for item in bounds),
                "cells": len(cells),
                "observations": sum(grid.observations[r][c] for r, c in cells),
                "peak_density": max(grid.density(r, c) for r, c in cells),
                "track_ids": track_ids,
            }
        )
    segments = []
    run_start: int | None = None
    for row in range(grid.n_rows):
        occupied = any(mask[row][col] for col in range(grid.n_cols))
        if occupied and run_start is None:
            run_start = row
        if not occupied and run_start is not None:
            segments.append(_segment(grid, mask, run_start, row - 1))
            run_start = None
    if run_start is not None:
        segments.append(_segment(grid, mask, run_start, grid.n_rows - 1))
    return {
        "units": "meters",
        "calibration_source": grid.plane.calibration_source,
        "frames": grid.frames,
        "off_grid_points": grid.off_grid,
        "min_density": grid.plane.min_density,
        "min_observations": grid.plane.min_observations,
        "actuator_command": None,
        "note": (
            "Zones are places where the occupancy count says canopy coverage is needed. "
            "They are not motor commands. Extension stays refused until the safety "
            "gate is given a calibrated stroke."
        ),
        "zones": zones,
        "longitudinal_segments": segments,
    }


def _segment(grid: OccupancyGrid, mask: list[list[bool]], row0: int, row1: int) -> dict:
    densities = []
    cells = 0
    for row in range(row0, row1 + 1):
        for col in range(grid.n_cols):
            if mask[row][col]:
                cells += 1
                densities.append(grid.density(row, col))
    _, y0, _, _ = grid.cell_bounds(row0, 0)
    _, _, _, y1 = grid.cell_bounds(row1, 0)
    return {
        "y_start_m": y0,
        "y_end_m": y1,
        "cells": cells,
        "peak_density": max(densities) if densities else 0.0,
    }
