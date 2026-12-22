"""Labels that keep real, simulated, and synthetic records distinct."""

from enum import Enum


class DataOrigin(Enum):
    """Provenance of a sample, log row, or figure.

    REAL: captured from a physical sensor, camera, or actuator.
    SIMULATED: produced by a physics or robotics simulator (Gazebo, a kinematic
    model, and similar). The generating program is known.
    SYNTHETIC: generated procedurally or augmented (drawn boxes, noise,
    copied frames). It did not come from a sensor or a physics simulator.
    """

    REAL = "real"
    SIMULATED = "simulated"
    SYNTHETIC = "synthetic"

    @classmethod
    def parse(cls, value: str) -> "DataOrigin":
        try:
            return cls(value.strip().lower())
        except ValueError as exc:
            allowed = ", ".join(item.value for item in cls)
            raise ValueError(f"data origin must be one of: {allowed}") from exc
