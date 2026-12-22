import unittest
from shady.perception.behavior import Behavior
from shady.occupancy.layout import validate, SITE


class BehaviorTests(unittest.TestCase):
    def test_pause_gap_pass(self):
        b = Behavior()
        for i in range(6):
            people = b.update(
                i * 0.5, [(1, 5, 7), (2, 4 + i * 0.5, 7), (3, 9, 4), (None, 6, 7)]
            )
        self.assertEqual(
            [p["state"] for p in people], ["waiting", "passing", "crossing", "unknown"]
        )
        self.assertEqual(people[0]["dwell"], 2.5)
        self.assertEqual(b.update(5, [(1, 5, 7)])[0]["state"], "candidate")
        with self.assertRaises(ValueError):
            b.update(4, [])

    def test_protected(self):
        for z in ["route", "ramp", "crosswalk"]:
            with self.assertRaises(ValueError):
                validate(dict(SITE, canopy=SITE[z]))


class CoverageTests(unittest.TestCase):
    def test_footprint(self):
        from shady.occupancy.coverage import summarize

        pts = [
            dict(x=5, y=y, state="waiting", id=i, dwell=4)
            for i, y in enumerate([8, 7, 6.3])
        ]
        self.assertIsNone(summarize([], 90)["coverage"])
        self.assertEqual(summarize(pts, 50)["uncovered"], [1, 2])
        self.assertEqual(summarize(pts, 100)["covered"], 2)
        self.assertEqual(summarize(pts, 0)["covered"], 0)


class ForestTests(unittest.TestCase):
    def test_group_split(self):
        from shady.learning.crosswalk import DATA, FEATURES
        import pandas as pd

        df = pd.read_csv(DATA / "scenarios.csv")
        self.assertEqual(len(df), 10000)
        self.assertTrue((df.groupby("scenario").split.nunique() == 1).all())
        self.assertTrue(df.target.between(0, 100).all())
        self.assertFalse({"wind", "target", "required", "need"} & set(FEATURES))


class FeedbackTests(unittest.TestCase):
    def test_isolation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from shady.learning.corrections import Corrections, FEATURES

        with TemporaryDirectory() as folder:
            s = Corrections(Path(folder) / "db", Path(folder) / "test.joblib")
            s.capture(
                "test",
                "simulated",
                dict.fromkeys(FEATURES, 0),
                1,
                None,
                0,
                "clear",
                0,
                None,
                0,
            )
            self.assertIsNone(s.retrain())
            self.assertEqual(len(s.history()), 1)


class SimulationTests(unittest.TestCase):
    def test_cycle(self):
        from shady.api.crosswalk import Input, Session
        from shady.learning.corrections import Corrections
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as d:
            store = Corrections(Path(d) / "db", Path(d) / "model")
            c = Input(
                session="a",
                lux=80000,
                humidity=50,
                temperature=30,
                rain=0,
                wind=0,
                arrivals=12,
                red=24,
            )
            session = Session(c, None)
            self.assertEqual(session.step(c, store, None)["people"], [])
            rows = [session.step(c, store, None) for _ in range(124)]
            self.assertEqual(max(r["waiting"] for r in rows), 12)
            sample = next(r for r in rows if r["waiting"] == 12)
            ids = [p["id"] for p in sample["people"]]
            self.assertTrue(all(i > 0 for i in ids))
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(sample["uncovered"]) <= set(ids))
            for person in sample["people"]:
                if person["state"] == "waiting":
                    self.assertTrue(any(abs(x-person["x"]) < 1e-8 and abs(y-person["y"]) < 1e-8
                                        for x,y in sample["heat_centres"].values()))
            self.assertTrue(
                any(p["state"] == "crossing" for r in rows for p in r["people"])
            )
            self.assertEqual(rows[-1]["waiting"], 0)
            c.manual = 100
            c.wind = 20
            for _ in range(48):
                result = session.step(c, store, None)
                self.assertNotEqual(result["decision"], "EXTEND")
            self.assertEqual(result["applied"], 0)


class IntegrationTests(unittest.TestCase):
    def test_projection_and_export(self):
        from pathlib import Path
        import tempfile, json
        from shady.perception.waiting_run import export
        from shady.occupancy.homography import load_ground_plane
        from shady.learning.forest import ROOT

        plane = load_ground_plane(
            ROOT / "config/crosswalk_plane.example.yaml", 1280, 720
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "run_meta.json").write_text(
                json.dumps(
                    dict(
                        ground_plane=plane.to_meta(),
                        data_origin="synthetic",
                        fps=2,
                        frame_count=8,
                    )
                )
            )
            (path / "detections.csv").write_text(
                "frame_index,timestamp_s,track_id,ground_x_m,ground_y_m,in_grid\n"
                + "".join(f"{i},{i / 2},7,5,7,true\n" for i in range(6))
            )
            export(path, 25)
            rows = [
                json.loads(x) for x in (path / "waiting.jsonl").read_text().splitlines()
            ]
            self.assertEqual(rows[5]["uncovered"], [7])
            self.assertEqual(rows[5]["mean_wait"], 2.5)
            self.assertIsNone(rows[-1]["coverage"])
            self.assertTrue((path / "waiting_density.png").is_file())

    def test_annotated_only(self):
        from pathlib import Path
        import tempfile
        from shady.perception.evaluate import score_detections

        with tempfile.TemporaryDirectory() as d:
            x, y = Path(d) / "pred", Path(d) / "truth"
            x.write_text(
                "frame_index,x1,y1,x2,y2,confidence\n0,0,0,5,5,0.9\n1,0,0,5,5,0.8\n"
            )
            y.write_text("frame_index,x1,y1,x2,y2\n0,,,,\n")
            result = score_detections(x, y)
            self.assertEqual(result["false_positives"], 1)
            self.assertEqual(result["unlabeled_prediction_frames"], [1])

    def test_api_feedback(self):
        from shady.api.crosswalk import app
        from fastapi.testclient import TestClient
        from shady.learning.corrections import Corrections
        import tempfile, os
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as d:
            store = Corrections(Path(d) / "db", Path(d) / "model")
            with (
                patch("shady.api.crosswalk.Corrections", return_value=store),
                patch.dict(os.environ, SHADY_RUN="", SHADY_PREVIEW=""),
                TestClient(app) as client,
            ):
                payload = dict(
                    session="a",
                    lux=87000,
                    temperature=31,
                    humidity=43,
                    rain=0,
                    wind=0,
                    red=24,
                    arrivals=10,
                )

                def step(**params):
                    return client.post("/api/step", json={**payload, **params})

                self.assertEqual(step(save=True).status_code, 422)
                self.assertEqual(step(manual=101).status_code, 422)
                self.assertEqual(step(reset=True, steps=40).json()["people"], [])
                self.assertEqual(
                    step(manual=90, blocked=True, save=True).json()["applied"], 0
                )
                self.assertEqual(step(session="b", empty=True).json()["waiting"], 0)
                self.assertEqual(
                    client.get("/api/status").json()["history"][-2]["corrected"], 90
                )
                self.assertEqual(step(manual=100, fault=True).json()["applied"], 0)
