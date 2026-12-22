"""Simulated actor schedules provide labels independent of the classifier."""

import json
import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from shady.perception.behavior import Behavior, RULES, SITE
from shady.learning.forest import ROOT


def observations():
    rng = np.random.default_rng(42)
    a, b, w, h = SITE["waiting"]
    for trial in range(40):
        n = int(rng.integers(0, 8))
        stops = rng.uniform(4, 17, n)
        targets = rng.uniform(
            [a + 0.05, b + 0.05], [a + w - 0.05, b + h - 0.05], (n, 2)
        )
        v = rng.uniform(0.22, 1.8, 4)
        for t in np.arange(0, 20, 0.25):
            rows = []
            for i, ((x, y), stop) in enumerate(zip(targets, stops)):
                rows.append((i, x + max(0, t - stop) * 1.2, y, t < stop))
            for j, speed in enumerate(v):
                rows.append((n + j, a - 1 + speed * (t - j * 2), b + h * 0.5, False))
            yield (
                trial,
                float(t),
                [
                    (
                        i,
                        float(x + rng.normal(0, 0.055)),
                        float(y + rng.normal(0, 0.055)),
                        bool(label),
                    )
                    for i, x, y, label in rows
                ],
            )


def score(data, speed, dwell):
    true, pred, count, duration = [], [], [], []
    for trial, t, rows in data:
        if t == 0:
            b = Behavior(rules=dict(RULES, speed_mps=speed, dwell_s=dwell))
        people = b.update(t, [row[:3] for row in rows])
        labels = [r[-1] for r in rows]
        seen = [p["state"] == "waiting" for p in people]
        true.extend(labels)
        pred.extend(seen)
        count.append(abs(sum(labels) - sum(seen)))
        duration.extend(
            abs(t - (p["dwell"] if ok else 0))
            for p, ok, label in zip(people, seen, labels)
            if label
        )
    p, r, f, _ = precision_recall_fscore_support(
        true, pred, average="binary", zero_division=0
    )
    return dict(
        speed=speed,
        dwell=dwell,
        precision=p,
        recall=r,
        f1=f,
        count_mae=np.mean(count),
        elapsed_wait_mae_s=np.mean(duration),
        matrix=confusion_matrix(true, pred).tolist(),
    )


if __name__ == "__main__":
    data = list(observations())
    main = score(data, RULES["speed_mps"], RULES["dwell_s"])
    sweep = [score(data, s, d) for d in (1, 2, 3) for s in (0.15, 0.3, 0.45, 0.6)]
    out = ROOT / "reports/crosswalk"
    (out / "metrics/behavior.json").write_text(
        json.dumps(
            dict(origin="simulated", seed=42, primary=main, sensitivity=sweep), indent=2
        )
    )
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    ax.imshow(main["matrix"], cmap="GnBu")
    for (i, j), v in np.ndenumerate(main["matrix"]):
        ax.text(
            j,
            i,
            str(v),
            ha="center",
            color="white" if v > np.max(main["matrix"]) * 0.6 else "black",
        )
    ax.set(
        xticks=[0, 1],
        yticks=[0, 1],
        xticklabels=["Other", "Waiting"],
        yticklabels=["Other", "Waiting"],
        xlabel="Classified",
        ylabel="Scheduled",
    )
    for d in (1, 2, 3):
        bx.plot(
            [0.15, 0.3, 0.45, 0.6],
            [x["f1"] for x in sweep if x["dwell"] == d],
            "o-",
            label=f"{d} s dwell",
        )
    bx.set(xlabel="Speed threshold (m/s)", ylabel="Waiting F1")
    bx.legend()
    fig.suptitle("Waiting recognition  /  Simulated trajectories")
    fig.savefig(out / "figures/behavior.png", dpi=150)
    print(main)
