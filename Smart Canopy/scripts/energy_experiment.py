"""Common-trace strategy comparison. All energy is an illustrative proxy."""

import json

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from shady.api.crosswalk import DT, Input, actors
from shady.decision.controller import DEFAULTS, Controller, required_depths
from shady.learning.crosswalk import FEATURES, MODELS, ROOT
from shady.occupancy.coverage import SITE, summarize
from shady.perception.behavior import Behavior
from shady.perception.crowd import Crowd

OUT = ROOT / "reports/energy-coverage"
SEED = 2027
CYCLES = 30
CYCLE = 60
STRATEGIES = ["Fixed", "Reactive", "Adaptive"]
COLORS = ["#64748b", "#93b4df", "#1d4ed8"]
POWER_W = 60
START_J = 3
SCENARIOS = ["Sunny", "Rain", "Intermittent", "Wind gusts"]


def schedules():
    rng = np.random.default_rng(SEED)
    result = {}
    for name in SCENARIOS:
        seq = []
        for i in range(CYCLES):
            count = int(rng.integers(4, 17))
            if name in ("Rain", "Intermittent") and 6 <= i < 19:
                count = 0
            rain = (
                12 if name == "Rain" or name == "Intermittent" and 21 <= i < 26 else 0
            )
            wind = 18 if name == "Wind gusts" and i in (8, 9, 23) else 3
            lux = 12000 if rain or name == "Intermittent" and 3 <= i < 6 else 87500
            seq.append(
                Input(
                    session=name,
                    red=46,
                    walk_s=14,
                    arrivals=count,
                    lux=lux,
                    temperature=23 if rain else 31,
                    humidity=90 if rain else 56,
                    wind=wind,
                    rain=rain,
                )
            )
        result[name] = seq
    return result


def observations(seq, model):
    behavior = Behavior()
    crowd = Crowd()
    samples = []
    features = []
    for i in range(int(CYCLE * CYCLES / DT)):
        t = i * DT
        c = seq[int(t // CYCLE)]
        people = behavior.update(t, crowd.update(t, actors(t, c)))
        for person in people:
            person["overhead_clear"] = True
        points = [p for p in people if p["state"] == "waiting"]
        area = summarize(points, 0)
        features.append(
            [
                getattr(c, k)
                if k in ("lux", "humidity", "temperature", "rain")
                else area[k]
                for k in FEATURES
            ]
        )
        samples.append((t, c, people, required_depths(points)))
    X = np.asarray(features)
    votes = np.array([tree.predict(X) for tree in model.estimators_])
    return list(
        zip(samples, votes.mean(axis=0), np.clip(1 - votes.std(axis=0) / 50, 0, 1))
    )


def simulate(samples, name, strategy):
    ctrl = Controller(strategy)
    pos = 0.0
    log = []
    for (t, c, people, depths), pred, agreement in samples:
        phase = t % CYCLE
        walk = phase >= c.red
        state = ctrl.advance(
            pos,
            float(pred),
            float(agreement),
            people,
            c,
            int(t // CYCLE),
            walk,
            (CYCLE if walk else c.red) - phase,
            DT,
        )
        pos = state["applied"]
        covered = sum(0 < pos and depth <= pos + 1e-9 for depth in depths)
        pts = [p for p in people if p["state"] == "waiting"]
        needed = bool(pts and (c.rain > 0 or c.lux >= 30000))
        log.append(
            dict(
                origin="simulated",
                scenario=name,
                strategy=strategy,
                t=t,
                waiting=len(pts),
                covered=covered,
                need=needed,
                ml=pred,
                wind=c.wind,
                rain=c.rain,
                **state,
            )
        )
    return pd.DataFrame(log)


def metrics(d):
    # Count restarts per independent trial. No forced return stroke after the horizon.
    final = d.groupby("scenario").tail(1)
    moves = int(final.movements.sum())
    travel = float(final.travel.sum())
    waiting = d.waiting.sum()
    motor_s = travel / SITE["rate_pct_s"]
    return dict(
        coverage_pct=100 * float(d.covered.sum() / waiting) if waiting else None,
        mean_coverage_pct=100 * float((d.covered / d.waiting).mean())
        if waiting
        else None,
        need_coverage_pct=100 * float(d.covered[d.need].sum() / d.waiting[d.need].sum())
        if d.need.any()
        else None,
        waiting_person_s=float(waiting * DT),
        covered_person_s=float(d.covered.sum() * DT),
        movements=moves,
        travel_pp=travel,
        travel_m=travel * SITE["canopy"][3] / 100,
        unnecessary_s=float(((d.applied > 5) & ~d.need).sum() * DT),
        empty_s=float(((d.applied > 5) & (d.waiting == 0)).sum() * DT),
        estimated_wh=(motor_s * POWER_W + moves * START_J) / 3600,
    )


def figures(df, summary):
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#cbd5e1",
            "text.color": "#0f172a",
            "axes.titlecolor": "#334155",
        }
    )
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
    for ax, (key, label) in zip(
        axes.flat,
        [
            ("coverage_pct", "Covered waiter-time (%)"),
            ("mean_coverage_pct", "Mean occupied-frame coverage (%)"),
            ("movements", "Movement starts"),
            ("travel_m", "Simulated edge travel (m)"),
            ("unnecessary_s", "Unnecessary deployment (s)"),
            ("estimated_wh", "Estimated drive energy (Wh)"),
        ],
    ):
        bars = ax.bar(
            STRATEGIES, [summary[s][key] for s in STRATEGIES], color=COLORS, width=0.65
        )
        ax.bar_label(
            bars,
            fmt="%.2f" if key not in ("movements", "unnecessary_s") else "%.0f",
            padding=3,
        )
        ax.set_title(label, loc="left")
        ax.margins(y=0.2)
    fig.suptitle(
        "SHADY    /    120 simulated cycles  ·  Four 30-minute trials", fontsize=15
    )
    fig.savefig(OUT / "figures/comparison.png", dpi=170)
    plt.close(fig)
    fig, axes = plt.subplots(4, 1, figsize=(13, 9), sharex=True, layout="constrained")
    for ax, name in zip(axes, SCENARIOS):
        case = df[df.scenario == name]
        for strategy, color in zip(STRATEGIES, COLORS):
            r = case[case.strategy == strategy]
            ax.plot(r.t / 60, r.applied, label=strategy, color=color, lw=1.5)
        ax.set(title=name, ylabel="Extension (%)", ylim=(-5, 110), xlim=(0, 30))
    axes[0].legend(loc="lower right", ncol=3)
    axes[-1].set_xlabel("Simulated minutes")
    fig.suptitle(
        "Simulated canopy motion    /    Identical observations within each trial",
        fontsize=15,
    )
    fig.savefig(OUT / "figures/traces.png", dpi=160)
    plt.close(fig)


def main():
    for p in ("metrics", "figures"):
        (OUT / p).mkdir(parents=True, exist_ok=True)
    model = joblib.load(MODELS / "forest_initial.joblib")["model"]
    frames = []
    schedule = schedules()
    for name, seq in schedule.items():
        samples = observations(seq, model)
        for strategy in STRATEGIES:
            frames.append(simulate(samples, name, strategy))
    df = pd.concat(frames, ignore_index=True)
    assert len(df) == len(SCENARIOS) * len(STRATEGIES) * CYCLES * CYCLE / DT
    assert not ((df.wind >= SITE["wind_lock_mps"]) & (df.decision == "EXTEND")).any()
    overall = {s: metrics(df[df.strategy == s]) for s in STRATEGIES}
    results = dict(
        origin="simulated",
        seed=SEED,
        cycles=CYCLES,
        cycle_s=CYCLE,
        step_s=DT,
        power_w=POWER_W,
        start_j=START_J,
        rate_pct_s=SITE["rate_pct_s"],
        projection_m=SITE["canopy"][3],
        settings=DEFAULTS.model_dump(),
        overall=overall,
        scenarios={
            name: {
                s: metrics(df[(df.strategy == s) & (df.scenario == name)])
                for s in STRATEGIES
            }
            for name in schedule
        },
    )
    (OUT / "metrics/comparison.json").write_text(
        json.dumps(results, indent=2, allow_nan=False)
    )
    df.to_csv(
        OUT / "metrics/trace.csv.gz",
        index=False,
        float_format="%.6f",
        compression={"method": "gzip", "mtime": 0},
    )
    (OUT / "metrics/schedule.json").write_text(
        json.dumps(
            {name: [c.model_dump() for c in seq] for name, seq in schedule.items()},
            indent=2,
        )
    )
    figures(df, overall)
    print(json.dumps(overall, indent=2))


if __name__ == "__main__":
    main()
