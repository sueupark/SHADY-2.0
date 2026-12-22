"""Synthetic comfort preferences. No motor commands or interlock inputs."""

from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data/synthetic/preferences.csv"
MODEL = ROOT / "models/extension.joblib"
REPORT = ROOT / "reports/metrics"
FEATURES = ["lux", "temperature", "humidity", "people", "occupancy"]
SEED = 42


def dataset(n=5000):
    rng = np.random.default_rng(SEED)
    lux = rng.integers(0, 120001, n)
    temp = rng.uniform(-10, 45, n)
    humidity = rng.uniform(0, 100, n)
    people = rng.integers(0, 31, n)
    # Fraction of the six lateral half-meter bands containing a pedestrian.
    occupancy = np.array([len(set(rng.integers(6, size=k))) / 6 for k in people])
    heat = np.clip((temp - 12) / 25, 0, 1)
    sun = np.sqrt(lux / 120000)
    demand = 0.12 + 0.38 * (1 - np.exp(-people / 6)) + 0.5 * occupancy
    target = demand * (55 * sun + 30 * heat + 15 * heat * humidity / 100)
    frame = pd.DataFrame(
        dict(
            lux=lux,
            temperature=temp,
            humidity=humidity,
            people=people,
            occupancy=occupancy,
            target=np.clip(target + rng.normal(0, 2, n), 0, 100),
            origin="synthetic",
            split="train",
        )
    )
    _, test = train_test_split(frame.index, test_size=0.2, random_state=SEED)
    frame.loc[test, "split"] = "test"
    return frame


def baseline(frame):
    return np.where(
        frame.people == 0,
        0,
        np.select(
            [frame.lux >= 80000, (frame.lux >= 40000) | (frame.temperature >= 30)],
            [90, 60],
            default=20,
        ),
    )


def fit(train, feedback=(), features=FEATURES):
    x = train[features].values
    y = train.target.values
    weights = np.ones(len(y))
    if feedback:
        rows = np.asarray(feedback)
        x = np.vstack((x, rows[:, :-1]))
        y = np.r_[y, rows[:, -1]]
        weights = np.r_[weights, np.full(len(rows), 10.0)]
    return RandomForestRegressor(n_estimators=64, max_depth=12, random_state=SEED).fit(
        x, y, sample_weight=weights
    )


def metrics(y, pred):
    return dict(
        mae=mean_absolute_error(y, pred),
        rmse=root_mean_squared_error(y, pred),
        r2=r2_score(y, pred),
    )


def train_initial():
    import matplotlib.pyplot as plt

    if MODEL.exists():
        raise SystemExit("Model already exists. Resume via the API to retain feedback.")
    dataset().to_csv(DATA, index=False)
    df = pd.read_csv(DATA)
    test = df[df.split == "test"]
    model = fit(df[df.split == "train"])
    scores = {}
    fig, axes = plt.subplots(1, 2, figsize=(10, 5), layout="constrained")
    for ax, (name, pred) in zip(
        axes,
        [
            ("Rules", baseline(test)),
            ("Random Forest", model.predict(test[FEATURES].values)),
        ],
    ):
        scores[name] = metrics(test.target, pred)
        ax.scatter(test.target, pred, s=8, color="#087f77", alpha=0.35)
        ax.plot([0, 100], [0, 100], "--", color="#da6639")
        ax.set(
            title=f"{name}   ·   MAE {scores[name]['mae']:.2f}",
            xlabel="Target (%)",
            ylabel="Prediction (%)",
            xlim=(0, 100),
            ylim=(0, 100),
        )
    fig.suptitle("Canopy extension   /   Synthetic held-out set")
    fig.savefig(ROOT / "reports/figures/extension.png", dpi=160)
    (REPORT / "extension.json").write_text(json.dumps(scores, indent=2))
    joblib.dump(dict(model=model, through=0, comparison=None), MODEL, compress=3)
    print(scores)


if __name__ == "__main__":
    train_initial()
