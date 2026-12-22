"""Planar position and obstacle-surface errors, in the common starting frame."""

import numpy as np
from world import BOXES, LENGTH


def score(track, grid, resolution, origin):
    if len(track) < 10 or np.ptp(track[:, 1]) < 0.8 * LENGTH:
        raise ValueError("Insufficient synchronized trajectory or incomplete route")
    error = np.linalg.norm(track[:, 1:3] - track[:, 3:5], axis=1)
    cells = np.argwhere(grid >= 65)[:, ::-1]
    if not len(cells):
        raise ValueError("Empty occupied map")
    points = origin + (cells + 0.5) * resolution
    distances = []
    for x, y, w, h in BOXES:
        delta = np.abs(points - [x, y]) - [w / 2, h / 2]
        distances.append(
            np.linalg.norm(delta.clip(min=0), axis=1)
            + np.maximum(0, -delta.max(axis=1))
        )
    residual = np.min(distances, axis=0)
    return dict(
        origin="simulated",
        samples=len(track),
        occupied_cells=len(points),
        position_rmse_m=float(np.sqrt(np.mean(error**2))),
        position_p95_m=float(np.percentile(error, 95)),
        mean_surface_error_m=float(residual.mean()),
        occupied_within_10cm=float(np.mean(residual <= 0.1)),
        known_fraction=float(np.mean(grid >= 0)),
    )
