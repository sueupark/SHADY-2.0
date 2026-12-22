"""Simulation-only demand selection, independent interlocks and rate limit."""

from collections import deque
from math import ceil, exp

from pydantic import BaseModel, ConfigDict, Field

from shady.occupancy.layout import SITE, inside, read
from shady.safety import Action, CommandSource, SafetyContext, SafetyLimits, evaluate


def move(current, pred, agreement, manual, wind, blocked, healthy, dt):
    target = pred if manual is None else manual
    reason = "Clear"
    if blocked:
        target, reason = 0, "Sweep occupied"
    elif wind >= SITE["wind_lock_mps"]:
        target, reason = 0, "Wind lock"
    elif not healthy:
        target, reason = 0, "Sensor fault"
    action = (
        Action.EXTEND
        if target > current
        else Action.RETRACT
        if target < current
        else Action.HOLD
    )
    gate = evaluate(
        CommandSource.ML if manual is None else CommandSource.USER,
        action,
        SafetyLimits(True, 100),
        SafetyContext(blocked, healthy, current, target, agreement),
    )
    if not gate.allowed:
        return current, "Low tree agreement"
    delta = SITE["rate_pct_s"] * dt
    return current + max(-delta, min(delta, target - current)), reason


class Tuning(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    vacancy_s: float = Field(default=30, ge=0, le=300)
    hold_s: float = Field(ge=0, le=3600)
    idle_s: float = Field(ge=0, le=7200)
    deadband: float = Field(ge=0, le=100)
    reverse_margin: float = Field(ge=0, le=50)
    smoothing_s: float = Field(gt=0, le=300)
    confirm_s: float = Field(ge=0, le=60)
    rain_s: float = Field(ge=0, le=300)
    memory_cycles: int = Field(ge=1, le=20)
    movement_penalty: float = Field(ge=0, le=5)


DEFAULTS = Tuning(**read("energy"))


def required_depths(people):
    a, b, w, d = SITE["canopy"]
    return [
        100 * (b + d - p["y"]) / d
        for p in people
        if p["state"] == "waiting" and inside(SITE["canopy"], p["x"], p["y"])
    ]


def optimize(preference, depths, current, penalty):
    # Loss combines forecast error, fraction of reachable waiters missed,
    # a fixed cost to start, and distance-dependent wear.
    def loss(x):
        miss = sum(x < z for z in depths) / max(1, len(depths))
        return (
            ((x - preference) / 100) ** 2
            + 0.65 * miss
            + penalty * ((0.15 if x != current else 0) + abs(x - current) / 100)
        )

    return min([current, *range(0, 101, 5)], key=loss)


def clearance(current, goal, people, obstacles, dt):
    """Conservative projected sweep, including occupancy under a closing sheet."""
    x, y, width, depth = SITE["canopy"]
    closing = goal < current
    direction = "closing" if closing else "opening"
    near = y + depth * (1 - max(goal, current) / 100)
    far = y + depth if closing else y + depth * (1 - current / 100)

    def intersects(a, b, c, d, margin):
        return (min(a, c) <= x + width + margin and max(a, c) >= x - margin
                and min(b, d) <= far + margin and max(b, d) >= near - margin)

    if any(intersects(*box, 0.15) for box in obstacles):
        return f"Object in {direction} path"
    for p in people:
        # Only synthetic stationary waiters have modelled overhead clearance.
        # Missing height (including replay) never implies clearance.
        if (not closing and p["state"] == "waiting"
                and p.get("speed") == 0 and p.get("overhead_clear") is True
                and not p.get("vx") and not p.get("vy")):
            continue
        a, b = p["x"], p["y"]
        horizon = dt + 0.75
        if intersects(a, b, a + horizon * p.get("vx", 0),
                      b + horizon * p.get("vy", 0), 0.30):
            return f"Pedestrian in {direction} path"
    return None


class Controller:
    """Single-session directional state machine. No hardware transport."""

    def __init__(self, strategy="Adaptive"):
        if strategy not in ("Adaptive", "Reactive", "Fixed"):
            raise ValueError(strategy)
        self.strategy = strategy
        self.manual_active = False
        self.clear_delay = 0.0
        self.goal = 0.0
        self.smooth = 0.0
        self.confirmed = 0.0
        self.vacant = 0.0
        self.idle = 0.0
        self.rain = 0.0
        self.hold_age = float("inf")
        self.history = deque(maxlen=20)
        self.peak = 0.0
        self.cycle = None
        self.direction = 0
        self.last_direction = 0
        self.travel = 0.0
        self.movements = 0
        self.motion_start = None
        self.motion_reason = None
        self.forecast = 0.0
        self.anticipating = False
        self.reason = "Awaiting sustained demand"

    def observe(self, dt, cycle, walk, remaining, pred, depths, waiting, rain, tuning):
        if self.cycle is not None and cycle != self.cycle:
            self.history.append(self.peak)
            self.peak = 0.0
        self.cycle = cycle
        demand = pred if waiting and pred > 5 else 0.0
        self.idle = 0 if demand else self.idle + dt
        self.confirmed = self.confirmed + dt if demand else 0.0
        self.rain = self.rain + dt if rain > 0 else 0.0
        self.smooth += (1 - exp(-dt / tuning.smoothing_s)) * (demand - self.smooth)
        if self.confirmed >= tuning.confirm_s and demand:
            self.peak = max(self.peak, self.smooth, max(depths, default=0.0))
        previous = list(self.history)[-tuning.memory_cycles :]
        self.forecast = sum(previous) / max(1, len(previous))
        # Signal timing only weights accumulated evidence. A signal by itself
        # never issues a command or resets idle time.
        self.anticipating = bool(
            walk
            and remaining <= 6
            and sum(p > 0 for p in previous) >= 2
            and self.forecast > 0
        )
        self.hold_age += dt

    def choose(self, current, pred, depths, rain, tuning, weather):
        wet = rain > 0 and self.rain >= tuning.rain_s
        demand = self.confirmed >= tuning.confirm_s and pred > 5 and self.idle == 0
        # A single confirmed waiter in a deeper row sets a coverage floor,
        # even during a stroke. Keep the motion cost for optional extra shade.
        needed = min(100, 5 * ceil((max(depths, default=0) - 1e-7) / 5))
        if demand and needed > current and needed > self.goal:
            preference = max(self.smooth, self.forecast * (1 if self.anticipating else 0.85))
            extra = optimize(preference, depths, current, tuning.movement_penalty)
            target = needed if rain else max(needed, extra)
            return target, "Cover farthest waiting row"
        if abs(self.goal - current) > 1e-7:
            return self.goal, self.reason
        holding = current > 0 and self.hold_age < tuning.hold_s
        if rain > 0 and current > 0 and depths and max(depths) <= current + 1e-7:
            return current, "Waiting area covered · rain hold"
        if holding:
            return current, "Minimum hold active"
        if not demand:
            if wet and current > 0:
                return current, "Persistent rain · keep shelter"
            if current > 0 and self.idle >= tuning.idle_s:
                return 0.0, "Inactivity timeout reached"
            if current > 0:
                return current, "Waiting for sustained demand or timeout"
            return current, "Awaiting sustained demand"
        preference = max(
            self.smooth, self.forecast * (1 if self.anticipating else 0.85)
        )
        if rain > 0 and depths:
            preference = min(preference, max(depths))
        proposed = optimize(preference, depths, current, tuning.movement_penalty)
        diff = proposed - current
        if diff < 0 and (wet or self.idle < tuning.idle_s):
            return (
                current,
                "Persistent rain · keep shelter"
                if wet
                else "Recent demand · avoid retraction",
            )
        threshold = tuning.deadband + (
            tuning.reverse_margin if diff * self.direction < 0 else 0
        )
        if not diff or abs(diff) < threshold:
            return current, "Within deadband or movement cost"
        return (
            proposed,
            "Sustained rain and waiting demand"
            if wet
            else "Sustained pedestrian demand",
        )

    def advance(
        self,
        current,
        pred,
        agreement,
        people,
        weather,
        cycle,
        walk,
        remaining,
        dt,
        tuning=DEFAULTS,
    ):
        # Plan for the marker radius plus clearance at the moving edge.
        # Coverage metrics still use the actual footprint and foot points.
        margin = 100 * 0.20 / SITE["canopy"][3]
        depths = [min(100, z + margin) for z in required_depths(people)]
        n = sum(p["state"] == "waiting" for p in people)
        if dt:
            self.vacant = 0 if n else self.vacant + dt
            self.observe(
                dt,
                cycle,
                walk,
                remaining,
                pred if agreement >= 0.7 else 0.0,
                depths,
                n,
                weather.rain,
                tuning,
            )
            # The classifier already timed a real stop. Do not make a
            # confirmed waiter serve a second identical confirmation period.
            if self.idle == 0:
                dwell = max((p.get("dwell", 0) for p in people
                             if p["state"] == "waiting"), default=0)
                self.confirmed = max(self.confirmed, dwell)
        safety = (
            "Sweep occupied"
            if weather.blocked
            else "Wind lock"
            if weather.wind >= SITE["wind_lock_mps"]
            else "Sensor fault"
            if weather.fault
            else "Clear"
        )
        manual = weather.manual
        leaving_manual = self.manual_active and manual is None
        if dt:
            if leaving_manual:
                self.goal = current
            self.manual_active = manual is not None
        if safety != "Clear":
            goal, why = 0.0, safety + " · safety override"
        elif manual is not None:
            goal, why = manual, "Manual request"
        elif self.strategy == "Fixed":
            goal, why = 100.0, "Fixed full deployment"
        elif self.strategy == "Reactive":
            goal, why = pred, "Immediate model response"
        elif not n:
            # Empty is explicit operator intent. Natural gaps get a bounded
            # queue grace period, long enough for WALK and the next arrivals.
            grace = max(tuning.vacancy_s, getattr(weather, "walk_s", 0) + 8) if tuning.vacancy_s else 0
            if (getattr(weather, "empty", False) and not getattr(weather, "replay", False)
                    or self.vacant >= grace or current == 0 or leaving_manual
                    or self.goal == 0):
                goal, why = 0.0, "No waiting pedestrians"
            else:
                goal, why = current, f"Between queues · close in {int(grace - self.vacant + 0.99)} s"
        else:
            goal, why = self.choose(
                current,
                pred,
                depths,
                weather.rain,
                tuning,
                weather.rain > 0 or weather.lux >= 30000,
            )
        pending = None
        hazard = None
        if weather.blocked or weather.fault:
            hazard = "Sweep occupied" if weather.blocked else "Sensor fault"
        elif goal != current:
            obstacles = getattr(weather, "obstacles", ())
            hazard = clearance(current, goal, people, obstacles, dt)
            if (hazard == "Pedestrian in opening path" and self.strategy == "Adaptive"
                    and manual is None and dt > 0):
                # A far row may be busy while the first section is clear.
                # Approve only one rate-limited step. Recheck its entire sweep
                # with the same margin and trajectory projection every tick.
                stage = min(goal, current + SITE["rate_pct_s"] * dt)
                if not clearance(current, stage, people, obstacles, dt):
                    pending = (goal, why)
                    goal, why, hazard = stage, "Opening clear section", None
        if hazard:
            self.clear_delay = 0.75
        elif dt:
            self.clear_delay = max(0, self.clear_delay - dt)
        # Final stop gate also covers Empty, wind, manual and mid-stroke changes.
        if hazard or (self.clear_delay and goal != current):
            if safety == "Clear" and manual is None and pending is None:
                pending = (goal, why)
            applied = goal = current
            safety = why = hazard or "Checking clearance"
        else:
            override = manual is not None or self.strategy == "Fixed"
            applied, gate = move(
                current, goal, agreement, goal if override else None,
                weather.wind, weather.blocked, not weather.fault, dt,
            )
            if gate == "Low tree agreement":
                pending = None
                goal = current
                safety = why = gate
        delta = applied - current
        direction = 1 if delta > 0 else -1 if delta < 0 else 0
        if dt:
            if direction:
                self.hold_age = 0
                self.direction = direction
                if direction != self.last_direction:
                    self.movements += 1
                    self.motion_start = current
                    self.motion_reason = why
            self.last_direction = direction
            self.travel += abs(delta)
            self.goal, self.reason = pending or (goal, why)
        return dict(
            applied=applied,
            approved=goal,
            safety=safety,
            reason=why if dt else "Simulation paused · " + why,
            decision={1: "EXTEND", 0: "HOLD", -1: "RETRACT"}[direction],
            hold_left=max(0, tuning.hold_s - self.hold_age) if applied and n and goal >= applied else 0,
            idle_s=self.idle,
            smoothed=self.smooth,
            forecast=self.forecast,
            cycles=len(self.history),
            travel=self.travel,
            movements=self.movements,
            motion_start=self.motion_start,
            motion_reason=self.motion_reason,
        )
