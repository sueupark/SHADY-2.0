"""Match detection rows to a label file. Does nothing when labels are absent.

Label CSV columns: frame_index,x1,y1,x2,y2
Optional column: track_id (ignored by this scorer).

The score is box matching at one IoU threshold. It is not a claim about a
video that has no label file.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def box_iou(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    if union <= 0.0:
        return 0.0
    return inter / union


def _read_boxes(path: Path, require_confidence: bool) -> dict[int, list[dict]]:
    grouped: dict[int, list[dict]] = defaultdict(list)
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path} has no header")
        required = {"frame_index", "x1", "y1", "x2", "y2"}
        missing = required.difference(reader.fieldnames)
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(sorted(missing))}")
        for row in reader:
            if not require_confidence and all(
                row[k] == "" for k in ("x1", "x2", "y1", "y2")
            ):
                grouped.setdefault(int(row["frame_index"]), [])
                continue
            item = {
                "box": (
                    float(row["x1"]),
                    float(row["y1"]),
                    float(row["x2"]),
                    float(row["y2"]),
                )
            }
            if require_confidence and "confidence" in row and row["confidence"] != "":
                item["confidence"] = float(row["confidence"])
            grouped[int(row["frame_index"])].append(item)
    return grouped


def score_detections(
    predictions_csv: Path,
    labels_csv: Path,
    iou_threshold: float = 0.5,
) -> dict:
    """Greedy one-to-one matching per frame, highest IoU first."""

    if not 0.0 < iou_threshold <= 1.0:
        raise ValueError("iou_threshold must be in (0, 1]")
    predictions = _read_boxes(predictions_csv, require_confidence=True)
    labels = _read_boxes(labels_csv, require_confidence=False)
    if not labels:
        raise ValueError(
            "No annotated frames. Use a row with four empty coordinates for a confirmed empty frame."
        )
    frames = sorted(labels)
    unlabeled = sorted(set(predictions) - set(labels))
    true_pos = 0
    false_pos = 0
    false_neg = 0
    ious: list[float] = []
    for frame in frames:
        preds = predictions.get(frame, [])
        gts = labels.get(frame, [])
        pairs: list[tuple[float, int, int]] = []
        for pi, pred in enumerate(preds):
            for gi, gt in enumerate(gts):
                overlap = box_iou(pred["box"], gt["box"])
                if overlap >= iou_threshold:
                    pairs.append((overlap, pi, gi))
        pairs.sort(reverse=True)
        used_p: set[int] = set()
        used_g: set[int] = set()
        for overlap, pi, gi in pairs:
            if pi in used_p or gi in used_g:
                continue
            used_p.add(pi)
            used_g.add(gi)
            true_pos += 1
            ious.append(overlap)
        false_pos += len(preds) - len(used_p)
        false_neg += len(gts) - len(used_g)
    precision = true_pos / (true_pos + false_pos) if (true_pos + false_pos) else 0.0
    recall = true_pos / (true_pos + false_neg) if (true_pos + false_neg) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "iou_threshold": iou_threshold,
        "frames": len(frames),
        "unlabeled_prediction_frames": unlabeled,
        "true_positives": true_pos,
        "false_positives": false_pos,
        "false_negatives": false_neg,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_matched_iou": (sum(ious) / len(ious)) if ious else 0.0,
        "predictions": str(predictions_csv),
        "labels": str(labels_csv),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Score a detection CSV against labels."
    )
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = score_detections(args.predictions, args.labels, args.iou)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
