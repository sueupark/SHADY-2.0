import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shady.safety import (
    Action,
    CommandSource,
    SafetyContext,
    SafetyLimits,
    evaluate,
)


def _limits(**kwargs) -> SafetyLimits:
    base = dict(calibrated=True, max_extension_mm=800.0, min_ml_confidence_to_extend=0.7)
    base.update(kwargs)
    return SafetyLimits(**base)


def _ctx(**kwargs) -> SafetyContext:
    base = dict(
        presence_in_sweep=False,
        sensors_ok=True,
        current_extension_mm=100.0,
        requested_extension_mm=400.0,
        ml_confidence=0.9,
    )
    base.update(kwargs)
    return SafetyContext(**base)


class SafetyPolicyTests(unittest.TestCase):
    def test_stop_hold_and_retract_are_always_allowed(self) -> None:
        limits = SafetyLimits(calibrated=False)
        ctx = _ctx(sensors_ok=False, presence_in_sweep=True)
        for action in (Action.STOP, Action.HOLD, Action.RETRACT):
            decision = evaluate(CommandSource.ML, action, limits, ctx)
            self.assertTrue(decision.allowed)
            self.assertIs(decision.action, action)

    def test_uncalibrated_limits_refuse_extend(self) -> None:
        decision = evaluate(
            CommandSource.USER,
            Action.EXTEND,
            SafetyLimits(calibrated=False),
            _ctx(),
        )
        self.assertFalse(decision.allowed)
        self.assertIs(decision.action, Action.HOLD)
        self.assertIn("stroke limits are not calibrated", decision.reasons)

    def test_user_extend_cannot_bypass_presence(self) -> None:
        decision = evaluate(
            CommandSource.USER,
            Action.EXTEND,
            _limits(),
            _ctx(presence_in_sweep=True, current_extension_mm=250.0),
        )
        self.assertFalse(decision.allowed)
        self.assertIs(decision.action, Action.RETRACT)

    def test_presence_while_retracted_holds(self) -> None:
        decision = evaluate(
            CommandSource.ML,
            Action.EXTEND,
            _limits(),
            _ctx(presence_in_sweep=True, current_extension_mm=0.0),
        )
        self.assertFalse(decision.allowed)
        self.assertIs(decision.action, Action.HOLD)

    def test_ml_missing_or_low_confidence_refuses_extend(self) -> None:
        missing = evaluate(
            CommandSource.ML,
            Action.EXTEND,
            _limits(),
            _ctx(ml_confidence=None),
        )
        low = evaluate(
            CommandSource.ML,
            Action.EXTEND,
            _limits(),
            _ctx(ml_confidence=0.69),
        )
        self.assertFalse(missing.allowed)
        self.assertFalse(low.allowed)
        self.assertIs(missing.action, Action.HOLD)
        self.assertIs(low.action, Action.HOLD)

    def test_user_extend_ignores_ml_confidence(self) -> None:
        decision = evaluate(
            CommandSource.USER,
            Action.EXTEND,
            _limits(),
            _ctx(ml_confidence=None),
        )
        self.assertTrue(decision.allowed)
        self.assertIs(decision.action, Action.EXTEND)

    def test_unhealthy_sensors_refuse_extend(self) -> None:
        decision = evaluate(
            CommandSource.SIMULATOR,
            Action.EXTEND,
            _limits(),
            _ctx(sensors_ok=False),
        )
        self.assertFalse(decision.allowed)
        self.assertIs(decision.action, Action.HOLD)

    def test_requested_length_outside_stroke_refuses_extend(self) -> None:
        decision = evaluate(
            CommandSource.USER,
            Action.EXTEND,
            _limits(),
            _ctx(requested_extension_mm=801.0),
        )
        self.assertFalse(decision.allowed)
        self.assertIn("requested extension is outside calibrated limits", decision.reasons)

    def test_ml_extend_allowed_when_interlocks_pass(self) -> None:
        decision = evaluate(CommandSource.ML, Action.EXTEND, _limits(), _ctx())
        self.assertTrue(decision.allowed)
        self.assertIs(decision.action, Action.EXTEND)


if __name__ == "__main__":
    unittest.main()
