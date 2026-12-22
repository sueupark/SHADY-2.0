import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shady.data_origin import DataOrigin


class DataOriginTests(unittest.TestCase):
    def test_parse_known_labels(self) -> None:
        self.assertIs(DataOrigin.parse("real"), DataOrigin.REAL)
        self.assertIs(DataOrigin.parse(" Simulated "), DataOrigin.SIMULATED)
        self.assertIs(DataOrigin.parse("synthetic"), DataOrigin.SYNTHETIC)

    def test_parse_rejects_unknown(self) -> None:
        with self.assertRaises(ValueError):
            DataOrigin.parse("augmented")


if __name__ == "__main__":
    unittest.main()
