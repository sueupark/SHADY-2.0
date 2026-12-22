"""Crosswalk-only store. The legacy feedback database is never opened here."""

from contextlib import closing
import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Lock
import joblib
import pandas as pd
from .feedback import Store
from .crosswalk import DATA, MODELS, OUT, ROOT, FEATURES, fit, metrics, SITE


class Corrections(Store):
    def __init__(
        self,
        db=ROOT / "logs/crosswalk_history.sqlite",
        path=MODELS / "forest_retrained.joblib",
        *, initial_state=None,
    ):
        self.db, self.path = db, path
        self.lock = Lock()
        self.state = initial_state if initial_state is not None else joblib.load(
            path if path.exists() else MODELS / "forest_initial.joblib"
        )
        # Motion speed is downstream of the forest, independent of geometry.
        model_site = {**self.state["site"], "rate_pct_s": SITE["rate_pct_s"]}
        if self.state["features"] != FEATURES or model_site != SITE:
            raise ValueError(
                "Crosswalk layout or feature mismatch. Train in a fresh experiment directory."
            )
        with closing(sqlite3.connect(db)) as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS events(
              id INTEGER PRIMARY KEY,timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
              scenario TEXT, source TEXT, features TEXT, people INTEGER,
              predicted REAL, corrected REAL, applied REAL, safety TEXT,
              wind REAL, coverage REAL, version INTEGER);
            CREATE TABLE IF NOT EXISTS evaluations(
              version INTEGER PRIMARY KEY,timestamp TEXT DEFAULT CURRENT_TIMESTAMP,comparison TEXT);
            """)

    def capture(
        self,
        scenario,
        source,
        x,
        pred,
        correction,
        applied,
        safety,
        wind,
        coverage,
        version,
    ):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute(
                """INSERT INTO events(scenario,source,features,people,predicted,corrected,applied,
                safety,wind,coverage,version) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    scenario,
                    source,
                    json.dumps(x),
                    x["waiting"],
                    pred,
                    correction,
                    applied,
                    safety,
                    wind,
                    coverage,
                    version,
                ),
            )

    def retrain(self):
        with self.lock, closing(sqlite3.connect(self.db)) as con:
            rows = con.execute(
                "SELECT id,features,corrected FROM events WHERE corrected IS NOT NULL ORDER BY id"
            ).fetchall()
            if not rows or rows[-1][0] <= self.state["through"]:
                return None
            labels = [[json.loads(x)[k] for k in FEATURES] + [y] for _, x, y in rows]
            df = pd.read_csv(DATA / "scenarios.csv")
            test = df[df.split == "test"]
            candidate = fit(df[df.split == "train"], labels, FEATURES)
            scores = {
                k: metrics(test.target, m.predict(test[FEATURES].values))
                for k, m in [("before", self.state["model"]), ("after", candidate)]
            }
            version = rows[-1][0]
            state = dict(
                self.state, model=candidate, comparison=scores, through=version
            )
            tmp = self.path.with_suffix(".tmp")
            joblib.dump(state, tmp, compress=3)
            with con:
                con.execute(
                    "INSERT OR REPLACE INTO evaluations(version,comparison) VALUES(?,?)",
                    (version, json.dumps(scores)),
                )
            tmp.replace(self.path)
            self.state = state
            return scores


def demo():
    import matplotlib.pyplot as plt

    with TemporaryDirectory() as folder:
        root = Path(folder)
        store = Corrections(root / "demo.db", root / "candidate.joblib")
        df = pd.read_csv(DATA / "scenarios.csv")
        subset = df[(df.split == "train") & df.need].sample(100, random_state=42)
        pred = store.state["model"].predict(subset[FEATURES].values)
        for x, p in zip(subset[FEATURES].to_dict("records"), pred):
            store.capture(
                "demo",
                "synthetic",
                x,
                float(p),
                min(100.0, float(p) + 10),
                float(p),
                "offline",
                0,
                None,
                0,
            )
        scores = store.retrain()
        assert store.retrain() is None
        joblib.dump(store.state, MODELS / "feedback_demo.joblib", compress=3)
        (OUT / "metrics/feedback.json").write_text(
            json.dumps(
                dict(origin="synthetic", corrections=100, shift_pp=10, scores=scores),
                indent=2,
            )
        )
        print(scores)
        fig, axes = plt.subplots(1, 3, figsize=(9, 3.5), layout="constrained")
        for ax, k in zip(axes, ["mae", "rmse", "r2"]):
            bars = ax.bar(
                ["Before", "After"],
                [v[k] for v in scores.values()],
                color=["#2d5768", "#129480"],
            )
            ax.bar_label(bars, fmt="%.4f")
            ax.margins(y=0.2)
            ax.set_title(k.upper())
        fig.suptitle("Synthetic feedback · Unchanged test scenarios")
        fig.savefig(OUT / "figures/feedback.png", dpi=150)


if __name__ == "__main__":
    demo()
