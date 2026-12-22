"""Reproducible preference experiment. Synthetic demand, never motor position."""

import json
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from .forest import ROOT, fit, metrics
from shady.occupancy.coverage import summarize, SITE

DATA = ROOT / "data/synthetic/crosswalk"
MODELS = ROOT / "models/crosswalk"
OUT = ROOT / "reports/crosswalk"
FEATURES = [
    "lux",
    "temperature",
    "humidity",
    "rain",
    "waiting",
    "occupancy",
    "spread",
    "depth",
    "mean_wait",
    "max_wait",
]
SEED = 2026


def dataset():
    rng = np.random.default_rng(SEED)
    a, b, w, h = SITE["waiting"]
    x, y, width, d = SITE["canopy"]
    rows = []
    for scene in range(2000):
        rain = rng.choice([0.0, rng.uniform(0.1, 25)], p=[0.65, 0.35])
        lux = rng.uniform(0, 45000 if rain else 120000)
        temp = rng.uniform(-5, 43)
        humidity = rng.uniform(65 if rain else 10, 100)
        cluster = rng.uniform(0.08, 0.6)
        center = rng.uniform(0.15, 0.85, 2)
        n = int(rng.integers(1, 17)) if rng.random() > 0.2 else 0
        positions = np.clip(rng.normal(center, cluster, (n, 2)), 0, 1)
        for tick in range(5):
            pts = [
                dict(
                    id=i,
                    state="waiting",
                    x=a + w * u,
                    y=b + h * v,
                    dwell=float(2 + tick * 5 + rng.uniform(0, 6)),
                )
                for i, (u, v) in enumerate(positions)
            ]
            stats = summarize(pts, 100)
            # Oracle uses actual reachable depths. Per-person coordinates stay out of the predictors.
            required = [
                (y + d - p["y"]) / d * 100
                for p in pts
                if p["id"] not in stats["uncovered"]
            ]
            sun = np.clip((lux - 18000) / 62000, 0, 1)
            heat = np.clip((temp - 18) / 20, 0, 1)
            discomfort = max(
                min(1, rain / 4), sun * (0.65 + 0.25 * heat + 0.1 * humidity / 100)
            )
            need = bool(required and discomfort >= 0.12)
            target = 0
            if need:
                urgency = min(
                    1,
                    discomfort + 0.12 * min(n / 8, 1) + 0.17 * stats["mean_wait"] / 30,
                )
                target = float(
                    np.clip(
                        (np.quantile(required, 0.9) + 7) * (0.55 + 0.45 * urgency)
                        + rng.normal(0, 2),
                        0,
                        100,
                    )
                )
            row = dict(
                origin="synthetic",
                scenario=scene,
                tick=tick,
                lux=lux,
                temperature=temp,
                humidity=humidity,
                rain=rain,
                target=target,
                need=need,
                required=json.dumps(required),
            )
            row.update({k: stats[k] for k in FEATURES[4:]})
            rows.append(row)
    df = pd.DataFrame(rows)
    _, test = next(
        GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(
            df, groups=df.scenario
        )
    )
    df["split"] = "train"
    df.loc[test, "split"] = "test"
    return df


def rules(df):
    return np.where(
        df.waiting == 0,
        0,
        np.select(
            [df.rain >= 1, df.lux >= 65000, (df.lux >= 30000) | (df.rain > 0)],
            [100, 90, 55],
            default=0,
        ),
    )


def operational(test, pred):
    need = test.need.to_numpy(bool)
    n = test.waiting.to_numpy()
    covered = np.array(
        [
            sum(x > 0 and r <= x for r in json.loads(s))
            for x, s in zip(pred, test.required)
        ]
    )
    return dict(
        **metrics(test.target, pred),
        coverage_pct=100 * covered[need].sum() / max(1, n[need].sum()),
        unnecessary_pct=100 * float(np.mean(pred[~need] > 5)),
        mean_deployment=float(np.mean(pred)),
        uncovered_person_seconds=int((n[need] - covered[need]).sum() * 5),
        mean_change_pp=float(np.abs(np.diff(np.asarray(pred).reshape(-1, 5))).mean()),
        weather_mae={
            k: float(np.abs(test.target.values[m] - pred[m]).mean())
            for k, m in [("rain", test.rain.values > 0), ("dry", test.rain.values == 0)]
        },
    )


def train():
    import matplotlib.pyplot as plt

    for p in [DATA, MODELS, OUT / "metrics", OUT / "figures"]:
        p.mkdir(parents=True, exist_ok=True)
    df = dataset()
    df.to_csv(DATA / "scenarios.csv", index=False)
    df = pd.read_csv(DATA / "scenarios.csv")
    train = df[df.split == "train"]
    test = df[df.split == "test"]
    assert not set(train.scenario) & set(test.scenario)
    model = fit(train, features=FEATURES)
    joblib.dump(
        dict(model=model, features=FEATURES, site=SITE, through=0, comparison=None),
        MODELS / "forest_initial.joblib",
        compress=3,
    )
    pred = model.predict(test[FEATURES].values)
    forecasts = {
        "Mean": np.full(len(test), train.target.mean()),
        "Rules": rules(test),
        "Forest": pred,
    }
    results = {k: operational(test, v) for k, v in forecasts.items()}
    report = dict(
        origin="synthetic",
        seed=SEED,
        train=len(train),
        test=len(test),
        groups=2000,
        site=SITE,
        features=FEATURES,
        results=results,
    )
    (OUT / "metrics/model.json").write_text(json.dumps(report, indent=2))
    print(results)
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), layout="constrained")
    for ax, (key, v) in zip(axes[0], forecasts.items()):
        ax.scatter(test.target, v, s=5, alpha=0.16, color="#087769")
        ax.plot([0, 100], [0, 100], "--", color="#e08a43")
        ax.set(
            title=f"{key}   ·   MAE {results[key]['mae']:.2f} pp",
            xlabel="Preferred (%)",
            ylabel="Predicted (%)",
        )
    ax, bx, cx = axes[1]
    ax.hist(pred - test.target, bins=40, color="#157669")
    ax.set(title="Forest residuals", xlabel="Prediction − target (pp)")
    ids = model.feature_importances_.argsort()
    bx.barh(np.array(FEATURES)[ids], model.feature_importances_[ids], color="#2e6482")
    bx.set_title("Forest impurity importance")
    for i, (key, label) in enumerate(
        [
            ("coverage_pct", "Covered when needed"),
            ("unnecessary_pct", "Deployed when unnecessary"),
        ]
    ):
        cx.bar(
            np.arange(3) + i * 0.36,
            [x[key] for x in results.values()],
            width=0.36,
            label=label,
            color=["#157669", "#e08a43"][i],
        )
    cx.set(
        xticks=np.arange(3) + 0.18, xticklabels=list(results), ylim=(0, 125), ylabel="%"
    )
    cx.legend(fontsize=8)
    fig.suptitle("Crosswalk shelter    /    Synthetic holdout · 400 unseen scenarios")
    fig.savefig(OUT / "figures/model.png", dpi=150)


if __name__ == "__main__":
    train()
