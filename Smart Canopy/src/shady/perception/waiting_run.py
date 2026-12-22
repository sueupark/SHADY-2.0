"""Postprocess an existing YOLO run registered in intersection coordinates."""

from pathlib import Path
import csv, json
from .behavior import Behavior, SITE
from shady.occupancy.coverage import summarize


def replay(folder):
    folder = Path(folder)
    meta = json.loads((folder / "run_meta.json").read_text())
    g = meta["ground_plane"]
    if [
        g["x_min"],
        g["y_min"],
        g["x_max"] - g["x_min"],
        g["y_max"] - g["y_min"],
    ] != SITE["scene"]:
        raise ValueError(
            "Register the camera in the intersection coordinate frame before replay"
        )
    frames = [[] for _ in range(meta["frame_count"])]
    times = {}
    with (folder / "detections.csv").open() as f:
        for r in csv.DictReader(f):
            i = int(r["frame_index"])
            times[i] = float(r["timestamp_s"])
            if r["in_grid"] == "true":
                frames[i].append(
                    (
                        int(r["track_id"]) if r["track_id"] else None,
                        float(r["ground_x_m"]),
                        float(r["ground_y_m"]),
                    )
                )
    if not frames:
        raise ValueError("Empty recording")
    b = Behavior()
    for i, pts in enumerate(frames):
        t = times.get(i, b.last + 1 / (meta["fps"] or 25) if i else 0)
        frames[i] = dict(t=max(t, b.last), people=b.update(max(t, b.last), pts))
    return dict(
        origin=meta["data_origin"],
        calibration=g["calibration_source"],
        frames=frames,
        fps=meta["fps"] or 25,
    )


def export(folder, pct):
    import numpy as np
    import matplotlib.pyplot as plt

    clip = replay(folder)
    counts = summarize([], pct)
    heat = np.zeros((counts["rows"], counts["cols"]))
    with (folder / "waiting.jsonl").open("w") as f:
        for frame in clip["frames"]:
            stats = summarize(frame["people"], pct)
            heat.flat[stats["cells"]] += 1
            print(
                json.dumps(
                    dict(
                        **frame,
                        **stats,
                        origin=clip["origin"],
                        calibration=clip["calibration"],
                        simulated_deployment=pct,
                    )
                ),
                file=f,
            )
    heat /= len(clip["frames"])
    np.savetxt(folder / "waiting_grid.csv", heat, delimiter=",")
    plt.figure()
    plt.imshow(heat, cmap="YlOrRd", vmin=0)
    plt.colorbar(label="Fraction of frames occupied")
    plt.title(f"Waiting area · {clip['origin']} · {clip['calibration']} projection")
    plt.savefig(folder / "waiting_density.png", dpi=140)
    plt.close()


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--deployment", type=float, default=100)
    a = p.parse_args()
    export(a.folder, a.deployment)
