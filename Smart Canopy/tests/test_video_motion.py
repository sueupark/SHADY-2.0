import unittest

from shady.api.vision import Motion
from shady.perception.types import RawDetection


class VideoMotionTest(unittest.TestCase):
    def test_dwell_and_restart(self):
        motion = Motion()
        person = RawDetection(.9, 10, 10, 50, 110, 1)
        other = RawDetection(.9, 10, 10, 50, 110, 2)
        self.assertEqual(motion.classify(person, 0), "Tracking")
        self.assertEqual(motion.classify(person, 1), "Moving")
        self.assertEqual(motion.classify(person, 2), "Waiting")
        self.assertEqual(motion.classify(other, 2), "Tracking")
        moved = RawDetection(.9, 40, 10, 80, 110, 1)
        self.assertEqual(motion.classify(moved, 2.2), "Moving")
        self.assertEqual(motion.classify(moved, 4), "Tracking")

    def test_missing_id(self):
        person = RawDetection(.9, 10, 10, 50, 110, None)
        self.assertEqual(Motion().classify(person, 0), "Detecting")
