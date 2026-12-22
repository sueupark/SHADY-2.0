# Safety gate

`src/shady/safety/policy.py` is the motion interlock. It imports neither OpenCV nor scikit-learn nor a motor driver. Later phases call `evaluate` and execute `decision.action` only.

| Request | Result |
| --- | --- |
| `STOP` | Allowed, from any source. |
| `HOLD` | Allowed, from any source. |
| `RETRACT` | Allowed. This is the fail-safe direction. |
| `EXTEND` | Allowed only when stroke limits are calibrated, sensors are healthy, the sweep volume is empty, and the requested length is inside the stroke. |
| `EXTEND` from `ml` | Also requires a confidence at or above `min_ml_confidence_to_extend` (default 0.7). Missing confidence is a refusal. |
| `EXTEND` from `user` | Still refused by presence, sensor health, calibration, and stroke limits. Confidence is ignored. |
| Presence in the sweep while extended | `EXTEND` is refused and replaced with `RETRACT`. |
| Presence in the sweep while fully retracted | `EXTEND` is refused and replaced with `HOLD`. |

`config/shady.example.yaml` sets `safety.calibrated: false` and `max_extension_mm: null`. Those are design flags, not a measured stroke. With that configuration the gate refuses every `EXTEND`.

The default confidence threshold and the choice to retract when the sweep is occupied are project rules so the software has a defined fail-safe. They are not a characterization of the BTS7960, the LD2410C, or the linear actuator.

The dashboard instantiates a separate **virtual** 0–100 stroke and uses simulated presence and health controls. It does not load or modify the physical calibration. AUTO passes the ML source and a simulation-only tree agreement score, clipped to [0, 1] from 1 − standard deviation of predictions / 50. This heuristic is uncalibrated. A manual correction is a training preference, never permission to move hardware.

## Compact shelter simulation

The browser changes only a virtual canopy. Wind at or above the configured example threshold, a simulated sensor fault or sweep presence requests virtual retraction even in MANUAL. This simplified behavior is not a real emergency procedure. No rain or wind sensor was added to the physical bench. Neither synthetic preference predictions nor simulated sensor inputs authorize physical movement.

The 3 × 2 m envelope and exclusion rectangles illustrate placement. They cannot validate access clearances, disabled pedestrian maneuvering, sight lines, foundations, drainage, impact resistance, electrical protection, wind loading, public installation or structural safety. These require site surveys and qualified review. Geometric coverage does not predict shadow displacement, wind-driven rainfall or actual protection. Motion percentage is virtual. Physical position between end switches remains unknown.
