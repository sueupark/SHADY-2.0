"""Waiting-only geometry. Deployment is a percentage, not a position reading."""

from math import ceil
from .layout import SITE, inside


def footprint(pct, site=SITE):
    if not 0 <= pct <= 100:
        raise ValueError("Invalid deployment")
    x, y, w, d = site["canopy"]
    return x, y + d * (1 - pct / 100), w, d * pct / 100


def cell_index(x, y, nx, ny, site=SITE):
    a, b, _, _ = site["waiting"]
    cell = site["cell"]
    return min(ny - 1, int((y - b) / cell)) * nx + min(nx - 1, int((x - a) / cell))


def summarize(people, pct, site=SITE):
    a, b, w, h = site["waiting"]
    cell = site["cell"]
    nx, ny = ceil(w / cell), ceil(h / cell)
    pts = [
        p
        for p in people
        if p["state"] == "waiting" and inside(site["waiting"], p["x"], p["y"])
    ]
    cells = set()
    uncovered = []
    xs = []
    depths = []
    waits = []
    for p in pts:
        x, y = p["x"], p["y"]
        cells.add(cell_index(x, y, nx, ny, site))
        xs.append((x - a) / w)
        depths.append((b + h - y) / h)
        waits.append(p["dwell"])
        if not pct or not inside(footprint(pct, site), x, y):
            uncovered.append(p["id"])
    n = len(pts)
    return dict(
        waiting=n,
        occupancy=len(cells) / (nx * ny),
        cells=sorted(cells),
        cols=nx,
        rows=ny,
        spread=max(xs, default=0) - min(xs, default=0),
        depth=sum(depths) / max(n, 1),
        mean_wait=sum(waits) / max(n, 1),
        max_wait=max(waits, default=0),
        uncovered=uncovered,
        covered=n - len(uncovered),
        coverage=100 * (n - len(uncovered)) / n if n else None,
    )
