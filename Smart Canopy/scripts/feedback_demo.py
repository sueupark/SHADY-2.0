"""Isolated synthetic override experiment, never writes the dashboard database."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import pandas as pd
from shady.learning.forest import DATA, FEATURES, REPORT, fit
from shady.learning.feedback import Store


def demo():
    df = pd.read_csv(DATA)
    train = df[df.split == "train"]
    model = fit(train)
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.joblib"
        joblib.dump(dict(model=model, through=0, comparison=None), path)
        store = Store(Path(tmp) / "demo.sqlite", path)
        rows = train.sample(100, random_state=28)[FEATURES].values
        for x, pred in zip(rows, model.predict(rows)):
            correction = min(100.0, pred + 10)
            store.record(
                x.tolist(), float(pred), correction, correction, "synthetic", 0
            )
        result = dict(
            origin="synthetic",
            corrections=100,
            shift_pp=10,
            held_out="original synthetic test split",
            scores=store.retrain(),
        )
        assert store.retrain() is None
        assert Store(store.db, path).state["through"] == 100
        (REPORT / "feedback_demo.json").write_text(json.dumps(result, indent=2))
        print(result)


if __name__ == "__main__":
    demo()
