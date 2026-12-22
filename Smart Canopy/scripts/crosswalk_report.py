"""Reproduce diagrams and time-series from one full simulated cycle."""

import json
from types import SimpleNamespace
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Rectangle
from shady.api.crosswalk import Input, Session, DT, Behavior
from shady.learning.crosswalk import ROOT, OUT, MODELS, SITE


def diagrams(name, title, rows):
    fig, ax = plt.subplots(figsize=(13, 1.65 * len(rows) + 1.25), layout="constrained")
    ax.set(xlim=(0, 13), ylim=(0, len(rows) + 0.65))
    ax.axis("off")
    ax.text(0.1, len(rows) + 0.27, title, fontsize=19, color="#15384b", weight="bold")
    for i, (label, *nodes) in enumerate(rows):
        y = len(rows) - i - 0.52
        ax.text(0.1, y, label, fontsize=11, weight="bold", va="center", color="#08776d")
        for j, node in enumerate(nodes):
            x = 2.3 + j * 2.73
            ax.add_patch(
                FancyBboxPatch(
                    (x, y - 0.29),
                    2.38,
                    0.58,
                    boxstyle="round,pad=.04,rounding_size=.08",
                    fc="#143e4d" if j == 3 else "#e5f2ef",
                    ec="none",
                )
            )
            ax.text(
                x + 1.19,
                y,
                node,
                ha="center",
                va="center",
                fontsize=10,
                color="white" if j == 3 else "#173e4a",
            )
            if j < 3:
                ax.annotate(
                    "",
                    xy=(x + 2.7, y),
                    xytext=(x + 2.42, y),
                    arrowprops=dict(arrowstyle="->", color="#08776d"),
                )
    fig.savefig(OUT / "diagrams" / (name + ".png"), dpi=170)
    plt.close(fig)


def cycle():
    c = Input(
        session="report",
        lux=87500,
        temperature=31,
        humidity=57,
        rain=0,
        wind=3,
        arrivals=12,
        red=SITE["red_s"],
    )
    s = Session(c, None, strategy='Reactive')
    s.clock = 0
    s.b = Behavior()
    store = SimpleNamespace(state=joblib.load(MODELS / "forest_initial.joblib"))
    states = [
        s.step(c, store, None, False)
        for i in range(round((c.red + SITE["walk_s"]) / DT))
    ]
    directory = ROOT / "data/simulated/crosswalk"
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "cycle.jsonl").open("w") as f:
        for state in states:
            print(json.dumps({k: v for k, v in state.items() if k != "heat"}), file=f)
    df = pd.DataFrame(states)
    t = df.seconds
    first = lambda mask: float(t[mask].iloc[0]) if mask.any() else None
    wait = first(df.waiting > 0)
    opening = first(df.applied > 5)
    # Measure latency from the first qualifying deployment request as well as recognition.
    request = first(df.prediction > 5)
    summary = dict(
        origin="simulated",
        scene=c.model_dump(),
        step_s=DT,
        first_recognition_s=wait,
        first_deployment_above_5_s=opening,
        request_to_deployment_s=opening - request
        if request != None and opening != None
        else None,
        recognition_to_deployment_s=opening - wait
        if wait != None and opening != None
        else None,
        classified_waiter_seconds=float(df.waiting.sum() * DT),
        uncovered_waiter_seconds=float((df.waiting - df.covered).sum() * DT),
        covered_pct=float(100 * df.covered.sum() / df.waiting.sum())
        if df.waiting.sum()
        else None,
        empty_deployment_s=float(((df.waiting == 0) & (df.applied > 5)).sum() * DT),
        deployment_travel_pp=float(df.applied.diff().abs().sum()),
    )
    print(summary)
    (OUT / "metrics/cycle.json").write_text(json.dumps(summary, indent=2))
    heat = np.zeros((states[0]["rows"], states[0]["cols"]))
    dwells = {}
    for r in states:
        heat.flat[r["cells"]] += 1 / len(states)
        for p in r["people"]:
            if p["state"] == "waiting":
                dwells[p["id"]] = max(p["dwell"], dwells.get(p["id"], 0))
    np.savetxt(directory / "waiting_density.csv", heat, delimiter=",")
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    ax, bx, cx, dx = axes.flat
    for key, color in [("prediction", "#177469"), ("applied", "#de7331")]:
        ax.plot(t, df[key], label=key.capitalize(), color=color)
    for key, color in [("waiting", "#25526a"), ("covered", "#10927a")]:
        bx.step(t, df[key], label=key.capitalize(), color=color)
    for a in (ax, bx):
        a.axvspan(c.red, t.max(), color="#e5f6e7", zorder=-1, label="Walk")
        a.set_xlabel("Simulation time (s)")
        a.legend(fontsize=8)
    ax.set_title("Deployment (%)")
    bx.set_title("Classified pedestrians")
    a, b, w, h = SITE["waiting"]
    image = cx.imshow(heat, extent=(a, a + w, b + h, b), cmap="YlOrRd", vmin=0)
    x, y, l, d = SITE["canopy"]
    cx.add_patch(Rectangle((x, y), l, d, fill=False, ec="#12465b", lw=2, ls="--"))
    cx.set_title("Occupied frame fraction · dashed canopy limit")
    fig.colorbar(image, ax=cx, shrink=0.75)
    dx.hist(list(dwells.values()), bins=8, color="#217d75")
    dx.set(title="Longest recognized dwell by track", xlabel="Seconds", ylabel="Tracks")
    fig.suptitle("One simulated signal cycle   /   Sunny preset · initial forest")
    fig.savefig(OUT / "figures/cycle.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    diagrams(
        "architecture",
        "01    Crosswalk shelter · Information flow",
        [
            (
                "Vision",
                "Camera frames",
                "YOLO11n",
                "ByteTrack IDs",
                "Projected foot points",
            ),
            (
                "Perception",
                "Tracks or simulation",
                "Location and speed",
                "Dwell filter",
                "Waiting features",
            ),
            (
                "Decision",
                "Features and weather",
                "Random Forest",
                "Auto or override",
                "Virtual safety gate",
            ),
            (
                "Coverage",
                "Permitted target",
                "Rate-limited motion",
                "Footprint test",
                "Covered track IDs",
            ),
            (
                "Learning",
                "Saved corrections",
                "SQLite records",
                "Weighted refit",
                "Holdout comparison",
            ),
        ],
    )
    diagrams(
        "behavior",
        "02    Pedestrian classification · Example paths",
        [
            (
                "Waiting",
                "Tracked approach",
                "In waiting area",
                "Slow for dwell period",
                "Waiting timer",
            ),
            (
                "Passing",
                "Moving track",
                "No sustained stop",
                "Passing or approach",
                "Excluded from demand",
            ),
            (
                "Crossing",
                "Waiting ends",
                "Move toward ramp",
                "Enter crosswalk",
                "Crossing",
            ),
            (
                "Track loss",
                "Lost observations",
                "Gap exceeds tolerance",
                "Discard timer",
                "Reacquire track",
            ),
        ],
    )
    diagrams(
        "experiments",
        "03    Training, independent experiments and safety",
        [
            (
                "Training",
                "Synthetic groups",
                "Group split",
                "64-tree regression",
                "Unseen test groups",
            ),
            (
                "Feedback",
                "Explicit correction",
                "Train split + overrides",
                "Candidate model",
                "Same test split",
            ),
            (
                "Safety",
                "Virtual request",
                "Wind, fault, sweep",
                "Independent gate",
                "Simulation only",
            ),
            (
                "SLAM plan",
                "Gazebo rover",
                "Laser and odometry",
                "RTAB-Map and RViz",
                "Compare with truth",
            ),
            (
                "Bench only",
                "ESP32-S3 sample",
                "Signed HTTP poll",
                "Legacy model gate",
                "Local interlocks",
            ),
        ],
    )
    cycle()
