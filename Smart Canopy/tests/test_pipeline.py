import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shady.occupancy.homography import ground_plane_from_mapping
from shady.perception.pipeline import FramePacket, process_frames
from shady.perception.types import RawDetection


class _FixedTracker:
    def track(self, frame):
        return [RawDetection(0.91, 40, 20, 60, 50, track_id=4)]


class PipelineTests(unittest.TestCase):
    def test_fake_tracker_writes_video_csv_and_heatmap(self) -> None:
        plane = ground_plane_from_mapping(
            [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)],
            [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)],
            calibration_source="defined",
            cell_m=1.0,
            x_min=0.0,
            x_max=10.0,
            y_min=0.0,
            y_max=10.0,
            min_density=0.5,
            min_observations=3,
            reference_width=100,
            reference_height=100,
        )
        frames = [
            FramePacket(np.zeros((100, 100, 3), dtype=np.uint8), timestamp_s=i / 10)
            for i in range(4)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            meta = process_frames(
                iter(frames),
                _FixedTracker(),
                plane,
                out,
                origin="synthetic",
                fps=10.0,
                source="unit-test",
                show=False,
                max_frames=None,
                weights_meta=None,
            )
            self.assertEqual(meta["frame_count"], 4)
            self.assertEqual(meta["data_origin"], "synthetic")
            self.assertIsNone(meta["detection_metrics"])
            self.assertTrue((out / "annotated.mp4").stat().st_size > 0)
            self.assertTrue((out / "occupancy_density.png").stat().st_size > 0)
            with (out / "detections.csv").open(newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[0]["track_id"], "4")
            self.assertEqual(rows[0]["origin"], "synthetic")
            self.assertAlmostEqual(float(rows[0]["confidence"]), 0.91, places=2)
            zones = json.loads((out / "canopy_zones.json").read_text())
            self.assertEqual(len(zones["zones"]), 1)
            self.assertIsNone(zones["actuator_command"])


if __name__ == "__main__":
    unittest.main()
