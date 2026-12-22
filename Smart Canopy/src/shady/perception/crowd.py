"""Local avoidance for synthetic tracks only. Coordinates are site metres."""
from math import hypot

from shady.occupancy.layout import SITE, inside

SPACING = 0.38


def clear(x, y, dx, dy, reservations):
    """Closest approach over simultaneous linear steps, including endpoints."""
    for a, b, u, v in reservations:
        rx, ry = x - a, y - b
        vx, vy = dx - u, dy - v
        speed2 = vx * vx + vy * vy
        t = max(0, min(1, -(rx * vx + ry * vy) / speed2)) if speed2 else 0
        if (rx + t * vx) ** 2 + (ry + t * vy) ** 2 < SPACING ** 2:
            return False
    return True


class Crowd:
    def __init__(self):
        self.positions = {}
        self.time = None

    def update(self, t, targets):
        dt = 0 if self.time is None else t - self.time
        self.time = t
        wanted = {k: (x, y) for k, x, y in targets}
        # Reserve each unprocessed person's starting point so yielding in
        # place is always feasible. New arrivals wait offstage for a gap.
        reserved = {k: (*self.positions[k], 0, 0) for k in wanted if k in self.positions}
        for k in list(reserved):
            x, y, _, _ = reserved.pop(k)
            tx, ty = wanted[k]
            dx, dy = tx - x, ty - y
            distance = hypot(dx, dy)
            step = min(distance, 1.65 * dt)
            if step:
                nearby = [p for p in reserved.values()
                          if abs(x - p[0]) <= SPACING + 2 * step + 1.65 * dt
                          and abs(y - p[1]) <= SPACING + 2 * step + 1.65 * dt]
                # Slow down behind a neighbour instead of oscillating
                # between lateral detours around an occupied destination.
                for fraction in (1, 0.75, 0.5, 0.25):
                    u = dx * step * fraction / distance
                    v = dy * step * fraction / distance
                    if not any(inside(SITE[z], x + u, y + v)
                               for z in ("sidewalk", "crosswalk", "ramp")):
                        continue
                    if clear(x, y, u, v, nearby):
                        reserved[k] = x, y, u, v
                        break
            reserved.setdefault(k, (x, y, 0, 0))
        for k, (x, y) in wanted.items():
            if k not in reserved and clear(x, y, 0, 0, reserved.values()):
                reserved[k] = x, y, 0, 0
        self.positions = {k: (x + u, y + v) for k, (x, y, u, v) in reserved.items()}
        return [(k, *pos) for k, pos in self.positions.items()]
