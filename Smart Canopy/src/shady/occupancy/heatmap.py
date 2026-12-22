"""Write the density figure used in a lab report."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from shady.occupancy.grid import OccupancyGrid


def write_heatmap(grid: OccupancyGrid, path: Path, data_origin: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    density = np.array(
        [[grid.density(r, c) for c in range(grid.n_cols)] for r in range(grid.n_rows)],
        dtype=float,
    )
    occupied = np.array(grid.occupied_mask(), dtype=float)
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.8), constrained_layout=True)
    extent = [grid.plane.x_min, grid.plane.x_max, grid.plane.y_min, grid.plane.y_max]
    image = axes[0].imshow(density, origin="lower", extent=extent, aspect="auto", cmap="YlOrRd")
    axes[0].set_title("Pedestrian density")
    axes[0].set_xlabel("across sidewalk (m)")
    axes[0].set_ylabel("along sidewalk (m)")
    fig.colorbar(image, ax=axes[0], fraction=0.046, pad=0.04).set_label("observations / frame")
    axes[1].imshow(occupied, origin="lower", extent=extent, aspect="auto", cmap="Blues", vmin=0, vmax=1)
    axes[1].set_title("Cells over the coverage threshold")
    axes[1].set_xlabel("across sidewalk (m)")
    axes[1].set_ylabel("along sidewalk (m)")
    fig.suptitle(
        f"SHADY 2.0 occupancy  |  origin={data_origin}  |  "
        f"calibration={grid.plane.calibration_source}"
    )
    fig.savefig(path, dpi=140)
    plt.close(fig)
