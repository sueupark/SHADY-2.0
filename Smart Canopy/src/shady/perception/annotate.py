"""Draw boxes, track ids, confidence, and the in-frame pedestrian count."""

from __future__ import annotations

import cv2
import numpy as np

from shady.perception.types import RawDetection


def draw_detections(
    frame: np.ndarray,
    detections: list[RawDetection],
    unique_track_count: int,
) -> np.ndarray:
    canvas = frame.copy()
    for det in detections:
        p1 = (int(round(det.x1)), int(round(det.y1)))
        p2 = (int(round(det.x2)), int(round(det.y2)))
        cv2.rectangle(canvas, p1, p2, (40, 200, 40), 2)
        track = "?" if det.track_id is None else str(det.track_id)
        label = f"id {track}  {det.confidence:.2f}"
        cv2.putText(
            canvas,
            label,
            (p1[0], max(18, p1[1] - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (40, 200, 40),
            1,
            cv2.LINE_AA,
        )
    hud = f"pedestrians {len(detections)}   tracks {unique_track_count}"
    cv2.rectangle(canvas, (8, 8), (8 + 280, 36), (0, 0, 0), -1)
    cv2.putText(
        canvas,
        hud,
        (14, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    return canvas
