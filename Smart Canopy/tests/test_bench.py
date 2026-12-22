import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from fastapi.testclient import TestClient
import joblib
from shady.hardware.bridge import Sample, Settings, create, decide, signature
from shady.learning.forest import MODEL

KEY = "a" * 64
GOOD = Settings(
    key=KEY,
    wiring_verified=True,
    limits_verified=True,
    stroke_mm=100.0,
    jog_bound_mm=4.0,
    people=12,
    occupied_bands=5,
)
REPORT = dict(
    nonce="f" * 32,
    lux=100000.0,
    temperature=33.0,
    humidity=50.0,
    healthy=True,
    presence=False,
    home=True,
    end=False,
    permitted=True,
    request="auto",
)


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = joblib.load(MODEL)["model"]

    def test_interlocks(self):
        def command(cfg=GOOD, **kwargs):
            return decide(cfg, Sample(**{**REPORT, **kwargs}), self.model)[0]

        self.assertEqual(command(), "extend")
        self.assertEqual(command(request="extend"), "extend")
        self.assertEqual(command(request="retract", home=False), "retract")
        self.assertEqual(command(request="retract"), "stop")
        self.assertEqual(command(home=False), "stop")
        self.assertEqual(command(lux=0, temperature=0), "stop")
        for mode in ("auto", "extend", "retract"):
            for fault in [
                dict(healthy=False),
                dict(presence=True),
                dict(permitted=False),
                dict(end=True, home=True),
            ]:
                self.assertEqual(command(request=mode, **fault), "stop")
            for field, value in [
                ("wiring_verified", False),
                ("limits_verified", False),
                ("jog_bound_mm", 100.0),
                ("stroke_mm", None),
            ]:
                self.assertEqual(
                    command(
                        GOOD.model_copy(update={field: value}),
                        request=mode,
                        home=mode != "retract",
                    ),
                    "stop",
                )
        self.assertEqual(command(Settings(key=KEY)), "stop")

    def test_bad_prediction_and_disagreement(self):
        for votes in [[float("nan")], [100, 10]]:
            trees = [SimpleNamespace(predict=lambda x, v=v: [v]) for v in votes]
            self.assertEqual(
                decide(GOOD, Sample(**REPORT), SimpleNamespace(estimators_=trees))[0],
                "stop",
            )

    def test_http(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "test.sqlite"
            with TestClient(create(GOOD, self.model, db)) as client:

                def send(body, key=KEY):
                    sig = signature(key, "sample:" + body)
                    return client.post(
                        "/v1/poll", content=body, headers={"X-Signature": sig}
                    )

                body = json.dumps(REPORT)
                self.assertEqual(send(body, "wrong").status_code, 401)
                for bad in [
                    dict(lux=-1),
                    dict(temperature=200),
                    dict(request="run"),
                    dict(home="false"),
                    dict(extra=1),
                ]:
                    self.assertEqual(
                        send(json.dumps({**REPORT, **bad})).status_code, 422
                    )
                response = send(body)
                self.assertEqual(response.status_code, 200)
                expected = signature(
                    KEY, "reply:" + signature(KEY, "sample:" + body) + ":extend"
                )
                self.assertEqual(response.text, "extend:" + expected)
                self.assertEqual(send(body).status_code, 409)
                with sqlite3.connect(db) as con:
                    self.assertEqual(
                        con.execute("SELECT issued FROM readings").fetchall(),
                        [("extend",)],
                    )
