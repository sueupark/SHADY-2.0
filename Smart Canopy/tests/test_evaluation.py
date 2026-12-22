import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shady.perception.evaluate import box_iou, score_detections


class EvaluationTests(unittest.TestCase):
    def test_iou_of_identical_and_disjoint_boxes(self) -> None:
        self.assertAlmostEqual(box_iou((0, 0, 10, 10), (0, 0, 10, 10)), 1.0)
        self.assertAlmostEqual(box_iou((0, 0, 10, 10), (10, 10, 20, 20)), 0.0)

    def test_perfect_match_and_a_miss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            preds = root / "pred.csv"
            labels = root / "labels.csv"
            with preds.open("w", newline="") as handle:
                writer = csv.DictWriter(
                    handle, fieldnames=["frame_index", "x1", "y1", "x2", "y2", "confidence"]
                )
                writer.writeheader()
                writer.writerow(
                    {"frame_index": 0, "x1": 0, "y1": 0, "x2": 10, "y2": 10, "confidence": 0.9}
                )
            with labels.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["frame_index", "x1", "y1", "x2", "y2"])
                writer.writeheader()
                writer.writerow({"frame_index": 0, "x1": 0, "y1": 0, "x2": 10, "y2": 10})
                writer.writerow({"frame_index": 0, "x1": 30, "y1": 30, "x2": 40, "y2": 40})
            score = score_detections(preds, labels, 0.5)
        self.assertEqual(score["true_positives"], 1)
        self.assertEqual(score["false_positives"], 0)
        self.assertEqual(score["false_negatives"], 1)
        self.assertAlmostEqual(score["precision"], 1.0)
        self.assertAlmostEqual(score["recall"], 0.5)


if __name__ == "__main__":
    unittest.main()
