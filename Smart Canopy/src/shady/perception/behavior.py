"""Time-based classification shared by simulated and recorded trajectories."""

from collections import deque
from math import hypot, isfinite
from shady.occupancy.layout import SITE, RULES, inside


class Behavior:
    def __init__(self, site=SITE, rules=RULES):
        self.site, self.rules = site, rules
        self.history = {}
        self.since = {}
        self.last = -1

    def update(self, t, points):
        if not isfinite(t) or t < 0 or t < self.last:
            raise ValueError("Non-monotonic observation time")
        self.last = t
        s, r = self.site, self.rules
        for k in list(self.history):
            if t - self.history[k][-1][0] > r["loss_s"]:
                del self.history[k]
                self.since.pop(k, None)
        result = []
        for k, x, y in points:
            if not isfinite(x) or not isfinite(y):
                continue
            zone = next(
                (
                    z
                    for z in ("ramp", "crosswalk", "waiting", "route", "sidewalk")
                    if inside(s[z], x, y)
                ),
                "outside",
            )
            state = "unknown"
            vx = vy = 0.0
            speed = None
            dwell = 0.0
            if k is not None:
                q = self.history.setdefault(k, deque())
                q.append((t, x, y))
                while len(q) > 2 and t - q[1][0] >= r["window_s"]:
                    q.popleft()
                t0, x0, y0 = q[0]
                if t > t0:
                    vx, vy = (x - x0) / (t - t0), (y - y0) / (t - t0)
                    speed = hypot(x - x0, y - y0) / (t - t0)
                # Hysteresis keeps the timer across small position errors only.
                near = (
                    inside(s["waiting"], x, y, r["tolerance_m"]) and zone == "sidewalk"
                )
                if (
                    speed is not None
                    and speed > r["speed_mps"]
                    or not (zone == "waiting" or near and k in self.since)
                ):
                    self.since.pop(k, None)
                if zone == "crosswalk":
                    state = "crossing"
                elif zone == "waiting" and (speed is None or speed <= r["speed_mps"]):
                    dwell = t - self.since.setdefault(k, t)
                    state = "waiting" if dwell >= r["dwell_s"] else "candidate"
                elif speed is not None:
                    a, b, w, h = s["waiting"]
                    distance = lambda u, v: hypot(
                        max(a - u, 0, u - a - w), max(b - v, 0, v - b - h)
                    )
                    state = (
                        "approaching"
                        if zone != "route" and distance(x0, y0) - distance(x, y) > 0.05
                        else "passing"
                    )
            result.append(
                dict(
                    id=k,
                    x=x,
                    y=y,
                    zone=zone,
                    state=state,
                    speed=speed, vx=vx, vy=vy,
                    dwell=round(dwell, 3),
                )
            )
        return result
