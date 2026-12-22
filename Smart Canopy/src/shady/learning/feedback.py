"""Single-writer model store. Retraining is independent of safety decisions."""

from contextlib import closing
import json
import sqlite3
from threading import Lock

import joblib
import pandas as pd

from .forest import ROOT, MODEL, DATA, FEATURES, fit, metrics


class Store:
    def __init__(self, db=ROOT / "logs/history.sqlite", path=MODEL):
        self.db, self.path = db, path
        self.state = joblib.load(path)
        self.lock = Lock()
        with closing(sqlite3.connect(db)) as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS events(
                    id INTEGER PRIMARY KEY, timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    lux REAL, temperature REAL, humidity REAL, people INTEGER,
                    occupancy REAL, predicted REAL, corrected REAL, applied REAL,
                    source TEXT, version INTEGER);
                CREATE TABLE IF NOT EXISTS evaluations(
                    version INTEGER PRIMARY KEY, timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    comparison TEXT);
            """)

    def record(self, features, predicted, corrected, applied, source, version):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute(
                """INSERT INTO events(lux,temperature,humidity,people,occupancy,
                        predicted,corrected,applied,source,version) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (*features, predicted, corrected, applied, source, version),
            )

    def history(self):
        with closing(sqlite3.connect(self.db)) as con:
            con.row_factory = sqlite3.Row
            return [
                dict(r)
                for r in con.execute("SELECT * FROM events ORDER BY id DESC LIMIT 90")
            ][::-1]

    def retrain(self):
        with self.lock, closing(sqlite3.connect(self.db)) as con:
            rows = con.execute("""SELECT id,lux,temperature,humidity,people,occupancy,
                               corrected FROM events WHERE corrected IS NOT NULL ORDER BY id""").fetchall()
            if not rows or rows[-1][0] <= self.state["through"]:
                return None
            df = pd.read_csv(DATA)
            test = df[df.split == "test"]
            candidate = fit(df[df.split == "train"], [row[1:] for row in rows])
            scores = {
                name: metrics(test.target, m.predict(test[FEATURES].values))
                for name, m in [("before", self.state["model"]), ("after", candidate)]
            }
            version = rows[-1][0]
            new = dict(model=candidate, through=version, comparison=scores)
            tmp = self.path.with_suffix(".tmp")
            joblib.dump(new, tmp, compress=3)
            with con:
                con.execute(
                    "INSERT OR REPLACE INTO evaluations(version,comparison) VALUES(?,?)",
                    (version, json.dumps(scores)),
                )
            tmp.replace(self.path)
            self.state = new
            return scores
