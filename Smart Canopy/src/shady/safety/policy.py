"""Pure safety decisions for canopy motion.

This module never imports a model, a camera stack, or a motor driver.
Callers in later phases must pass the model's request through `evaluate`
and execute only the action in the returned decision.

Design rules, not hardware measurements:

- STOP is always allowed.
- HOLD is always allowed.
- RETRACT is always allowed. Toward the retracted end is the fail-safe direction.
- EXTEND requires calibrated stroke limits, healthy sensors, an empty sweep
  volume, and a requested length inside those limits.
- A learned policy cannot bypass those checks. Low or missing confidence
  refuses EXTEND. A person can request EXTEND, and that request is still
  refused when an interlock fails.
- Presence inside the sweep volume refuses EXTEND and replaces it with
  RETRACT when the canopy is already out, or HOLD when it is fully retracted.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple


class Action(Enum):
    STOP = "stop"
    HOLD = "hold"
    RETRACT = "retract"
    EXTEND = "extend"


class CommandSource(Enum):
    USER = "user"
    ML = "ml"
    SIMULATOR = "simulator"


@dataclass(frozen=True)
class SafetyLimits:
    """Stroke limits. `calibrated` stays false until a measured stroke exists."""

    calibrated: bool
    max_extension_mm: Optional[float] = None
    min_extension_mm: float = 0.0
    min_ml_confidence_to_extend: float = 0.7

    def __post_init__(self) -> None:
        if self.min_extension_mm < 0:
            raise ValueError("min_extension_mm must be >= 0")
        if self.max_extension_mm is not None and self.max_extension_mm < self.min_extension_mm:
            raise ValueError("max_extension_mm must be >= min_extension_mm")
        if not 0.0 <= self.min_ml_confidence_to_extend <= 1.0:
            raise ValueError("min_ml_confidence_to_extend must be in [0, 1]")


@dataclass(frozen=True)
class SafetyContext:
    """Sensor facts the gate is allowed to trust. Models do not fill these fields."""

    presence_in_sweep: bool
    sensors_ok: bool
    current_extension_mm: float
    requested_extension_mm: float
    ml_confidence: Optional[float] = None


@dataclass(frozen=True)
class SafetyDecision:
    allowed: bool
    action: Action
    reasons: Tuple[str, ...]


def evaluate(
    source: CommandSource,
    requested: Action,
    limits: SafetyLimits,
    context: SafetyContext,
) -> SafetyDecision:
    """Return the action a later controller is allowed to execute."""

    if requested is Action.STOP:
        return SafetyDecision(True, Action.STOP, ("stop is unconditional",))
    if requested is Action.HOLD:
        return SafetyDecision(True, Action.HOLD, ("hold is unconditional",))
    if requested is Action.RETRACT:
        return SafetyDecision(True, Action.RETRACT, ("retract is the fail-safe direction",))
    if requested is not Action.EXTEND:
        raise ValueError(f"unsupported action: {requested}")

    reasons = []
    if not limits.calibrated or limits.max_extension_mm is None:
        reasons.append("stroke limits are not calibrated")
    if not context.sensors_ok:
        reasons.append("sensors are not healthy")
    if context.presence_in_sweep:
        reasons.append("presence detected inside the sweep volume")
    if limits.calibrated and limits.max_extension_mm is not None:
        if not limits.min_extension_mm <= context.requested_extension_mm <= limits.max_extension_mm:
            reasons.append("requested extension is outside calibrated limits")
    if source is CommandSource.ML:
        if context.ml_confidence is None:
            reasons.append("ml confidence is missing")
        elif context.ml_confidence < limits.min_ml_confidence_to_extend:
            reasons.append("ml confidence is below the extend threshold")

    if context.presence_in_sweep:
        if context.current_extension_mm > limits.min_extension_mm:
            action = Action.RETRACT
        else:
            action = Action.HOLD
        return SafetyDecision(False, action, tuple(reasons))

    if reasons:
        return SafetyDecision(False, Action.HOLD, tuple(reasons))

    return SafetyDecision(True, Action.EXTEND, ("extend permitted by interlocks",))
