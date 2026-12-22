"""Shared site geometry. Top-left origin, meters, positive y toward the rear."""

from pathlib import Path
import os
import math
import yaml

CONFIG = Path(__file__).resolve().parents[3] / "config"


def read(name):
    return yaml.safe_load(
        Path(
            os.getenv("SHADY_" + name.upper(), CONFIG / (name + ".example.yaml"))
        ).read_text()
    )


def inside(r, x, y, pad=0):
    a, b, w, h = r
    return a - pad <= x <= a + w + pad and b - pad <= y <= b + h + pad


def overlaps(r, s):
    a, b, w, h = r
    u, v, l, d = s
    return a < u + l and u < a + w and b < v + d and v < b + h


def validate(layout):
    for key in ["cell", "red_s", "walk_s", "wind_lock_mps", "rate_pct_s"]:
        if not 0 < layout[key] < math.inf:
            raise ValueError(key)
    for name in (
        "scene",
        "road",
        "side_road",
        "sidewalk",
        "waiting",
        "canopy",
        "crosswalk",
        "ramp",
        "route",
    ):
        x, y, w, h = layout[name]
        parent = (
            "sidewalk" if name in ("waiting", "route", "ramp", "canopy") else "scene"
        )
        if not (
            all(map(math.isfinite, (x, y, w, h)))
            and min(w, h) > 0
            and inside(layout[parent], x, y)
            and inside(layout[parent], x + w, y + h)
        ):
            raise ValueError("Invalid bounds: " + name)
    for name in ("waiting", "canopy"):
        for other in ("route", "ramp", "crosswalk", "road", "side_road"):
            if overlaps(layout[name], layout[other]):
                raise ValueError(name + " overlaps " + other)
    if not overlaps(layout["canopy"], layout["waiting"]):
        raise ValueError("Canopy misses waiting area")
    if any(inside(layout[k], *layout["signal"]) for k in ("route", "ramp", "canopy")):
        raise ValueError("Signal conflict")
    return layout


SITE = validate(read("intersection"))
RULES = read("behavior")
if not all(0 < v < math.inf for v in RULES.values()):
    raise ValueError("Invalid behavior thresholds")
