import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from fastapi.testclient import TestClient
import joblib
import numpy as np

from shady.api.main import app, replay
from shady.learning.forest import ROOT, dataset, fit, FEATURES
from shady.learning.feedback import Store
from shady.occupancy.grid import OccupancyGrid
from shady.occupancy.homography import load_ground_plane

sys.path.insert(0, str(ROOT / "experiments/slam"))
from world import world
from score import score


class Lab(unittest.TestCase):
    def test_slam_geometry(self):
        sdf = ElementTree.fromstring(world())
        self.assertEqual(len(sdf.findall(".//sensor")), 1)
        x = np.arange(11)
        track = np.stack([x, x, x * 0, x + 0.2, x * 0], axis=1)
        scores = score(track, np.array([[100]]), 0.1, [-0.05, 1.45])
        self.assertAlmostEqual(scores["position_rmse_m"], 0.2)
        self.assertAlmostEqual(scores["mean_surface_error_m"], 0)

    def test_grid(self):
        grid = OccupancyGrid(
            load_ground_plane(ROOT / "config/ground_plane.example.yaml", 1280, 720)
        )
        grid.add_frame([(1, 2, 1), (1, 2, 2)])
        self.assertEqual(grid.density(4, 2), 1)
        self.assertEqual(grid.track_ids[4][2], {1, 2})

    def test_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "run_meta.json").write_text(
                json.dumps(
                    dict(
                        ground_plane=dict(
                            x_min=0,
                            x_max=3,
                            y_min=0,
                            y_max=12,
                            calibration_source="defined",
                        ),
                        frame_count=2,
                        data_origin="synthetic",
                        fps=24,
                    )
                )
            )
            (path / "detections.csv").write_text(
                "frame_index,in_grid,ground_x_m,ground_y_m\n0,true,1,2\n1,false,,\n"
            )
            self.assertEqual(replay(path)["frames"], [[[1, 2]], []])

    def test_flow(self):
        with TemporaryDirectory() as tmp:
            df = dataset(200)
            path = Path(tmp) / "model.joblib"
            joblib.dump(
                dict(model=fit(df[df.split == "train"]), through=0, comparison=None),
                path,
            )
            store = Store(Path(tmp) / "db", path)
            with (
                patch("shady.api.main.Store", return_value=store),
                patch.dict("os.environ", SHADY_RUN=""),
                TestClient(app) as client,
            ):
                base = dict(
                    lux=90000,
                    temperature=32,
                    humidity=50,
                    points=[[1, 2], [1.1, 3]],
                    current=0,
                )

                def post(**args):
                    return client.post("/api/step", json={**base, **args})

                auto = post().json()
                self.assertAlmostEqual(auto["occupancy"], 1 / 6)
                self.assertGreater(auto["prediction"], post(lux=0).json()["prediction"])
                self.assertEqual(post(manual=101).status_code, 422)
                self.assertEqual(post(save=True).status_code, 422)
                self.assertEqual(post(manual=80, sensors_ok=False).json()["applied"], 0)
                self.assertEqual(post(current=30, blocked=True).json()["applied"], 0)
                self.assertEqual(post(manual=77, save=True).json()["applied"], 77)
                (event,) = client.get("/api/status").json()["history"]
                self.assertEqual(event["corrected"], 77)
                self.assertEqual(event["predicted"], auto["prediction"])
                self.assertEqual(event["people"], 2)
                self.assertTrue(event["timestamp"])
                csv = Path(tmp) / "data.csv"
                df.to_csv(csv, index=False)
                with patch("shady.learning.feedback.DATA", csv):
                    self.assertIn("after", store.retrain())
                    self.assertIsNone(store.retrain())
                self.assertEqual(Store(store.db, path).state["through"], 1)
