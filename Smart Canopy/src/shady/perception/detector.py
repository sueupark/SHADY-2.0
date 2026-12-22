"""YOLO person detector with ByteTrack ids.

The weights are a published Ultralytics checkpoint. This module does not
train a model and does not invent accuracy numbers.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np

from shady.perception.types import RawDetection


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_weights(requested: str, dest_dir: Path) -> Path:
    """Return a local checkpoint, downloading a published file into models/ if needed."""

    candidate = Path(requested)
    if candidate.is_file():
        return candidate
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / candidate.name
    if target.is_file():
        return target
    from ultralytics import YOLO

    previous = Path.cwd()
    try:
        os.chdir(dest_dir)
        YOLO(candidate.name)
    finally:
        os.chdir(previous)
    if not target.is_file():
        raise FileNotFoundError(
            f"Ultralytics did not write {target}. Requested weights: {requested}"
        )
    return target


class YoloPersonTracker:
    """Track COCO class 0 (person). One instance corresponds to one video."""

    def __init__(
        self,
        weights: Path,
        conf: float = 0.25,
        iou: float = 0.5,
        device: str | None = None,
        imgsz: int = 640,
    ) -> None:
        from ultralytics import YOLO

        self.weights = weights
        self.conf = conf
        self.iou = iou
        self.device = device
        self.imgsz = imgsz
        self.model = YOLO(str(weights))

    def track(self, frame: np.ndarray) -> list[RawDetection]:
        kwargs = dict(
            source=frame,
            persist=True,
            classes=[0],
            conf=self.conf,
            iou=self.iou,
            imgsz=self.imgsz,
            verbose=False,
            tracker="bytetrack.yaml",
        )
        if self.device:
            kwargs["device"] = self.device
        results = self.model.track(**kwargs)
        if not results:
            return []
        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return []
        xyxy = boxes.xyxy.detach().cpu().numpy()
        confs = boxes.conf.detach().cpu().numpy()
        classes = boxes.cls.detach().cpu().numpy().astype(int)
        if boxes.id is None:
            ids: list[int | None] = [None] * len(xyxy)
        else:
            ids = [int(value) for value in boxes.id.detach().cpu().numpy()]
        detections: list[RawDetection] = []
        for box, conf, class_id, track_id in zip(xyxy, confs, classes, ids):
            if int(class_id) != 0:
                continue
            detections.append(
                RawDetection(
                    confidence=float(conf),
                    x1=float(box[0]),
                    y1=float(box[1]),
                    x2=float(box[2]),
                    y2=float(box[3]),
                    track_id=track_id,
                )
            )
        return detections
