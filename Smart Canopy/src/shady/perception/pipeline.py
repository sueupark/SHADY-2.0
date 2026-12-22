"""Run a tracker on a video or webcam and write the occupancy products.

The tracker is injected so tests can run without YOLO. The YOLO class is
used only by the command line.
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol

import cv2
import numpy as np

from shady import __version__
from shady.occupancy.grid import OccupancyGrid
from shady.occupancy.heatmap import write_heatmap
from shady.occupancy.homography import GroundPlane
from shady.occupancy.zones import coverage_report
from shady.perception.annotate import draw_detections
from shady.perception.types import RawDetection

CSV_FIELDS = [
    "origin",
    "calibration_source",
    "frame_index",
    "timestamp_s",
    "track_id",
    "class_name",
    "confidence",
    "x1",
    "y1",
    "x2",
    "y2",
    "foot_u",
    "foot_v",
    "ground_x_m",
    "ground_y_m",
    "in_grid",
]


class Tracker(Protocol):
    def track(self, frame: np.ndarray) -> list[RawDetection]:
        ...


@dataclass
class FramePacket:
    image: np.ndarray
    timestamp_s: float


def iter_capture(capture: cv2.VideoCapture, fallback_fps: float) -> Iterator[FramePacket]:
    started = time.perf_counter()
    index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        pos_ms = capture.get(cv2.CAP_PROP_POS_MSEC)
        if pos_ms and pos_ms > 0:
            timestamp_s = float(pos_ms) / 1000.0
        else:
            timestamp_s = index / fallback_fps if fallback_fps > 0 else time.perf_counter() - started
        yield FramePacket(frame, timestamp_s)
        index += 1


def process_frames(
    frames: Iterator[FramePacket],
    tracker: Tracker,
    plane: GroundPlane,
    output_dir: Path,
    *,
    origin: str,
    fps: float,
    source: str,
    show: bool,
    max_frames: int | None,
    weights_meta: dict | None = None,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    grid = OccupancyGrid(plane)
    csv_path = output_dir / "detections.csv"
    video_path = output_dir / "annotated.mp4"
    writer: cv2.VideoWriter | None = None
    unique_ids: set[int] = set()
    rows = 0
    frame_size = None
    shown = False
    try:
        with csv_path.open("w", newline="") as handle:
            out = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            out.writeheader()
            for packet in frames:
                if max_frames is not None and grid.frames >= max_frames:
                    break
                frame = packet.image
                if frame_size is None:
                    height, width = frame.shape[:2]
                    frame_size = (width, height)
                    writer = cv2.VideoWriter(
                        str(video_path),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        fps if fps > 1 else 30.0,
                        frame_size,
                    )
                    if not writer.isOpened():
                        raise RuntimeError(f"could not open video writer for {video_path}")
                detections = tracker.track(frame)
                for det in detections:
                    if det.track_id is not None:
                        unique_ids.add(det.track_id)
                annotated = draw_detections(frame, detections, len(unique_ids))
                writer.write(annotated)
                projected: list[tuple[float, float, int | None]] = []
                for det in detections:
                    u, v = det.foot_point
                    ground = plane.project(u, v)
                    in_grid = False
                    gx = gy = ""
                    if ground is not None:
                        gx_f, gy_f = ground
                        cell = grid.cell_at(gx_f, gy_f)
                        in_grid = cell is not None
                        gx = f"{gx_f:.4f}"
                        gy = f"{gy_f:.4f}"
                        projected.append((gx_f, gy_f, det.track_id))
                    out.writerow(
                        {
                            "origin": origin,
                            "calibration_source": plane.calibration_source,
                            "frame_index": grid.frames,
                            "timestamp_s": f"{packet.timestamp_s:.4f}",
                            "track_id": "" if det.track_id is None else det.track_id,
                            "class_name": det.class_name,
                            "confidence": f"{det.confidence:.4f}",
                            "x1": f"{det.x1:.2f}",
                            "y1": f"{det.y1:.2f}",
                            "x2": f"{det.x2:.2f}",
                            "y2": f"{det.y2:.2f}",
                            "foot_u": f"{u:.2f}",
                            "foot_v": f"{v:.2f}",
                            "ground_x_m": gx,
                            "ground_y_m": gy,
                            "in_grid": str(in_grid).lower(),
                        }
                    )
                    rows += 1
                grid.add_frame(projected)
                if show:
                    state = _show(annotated)
                    shown = shown or state == "shown"
                    if state == "quit":
                        break
                if grid.frames % 30 == 0:
                    print(f"frame {grid.frames}  pedestrians {len(detections)}  tracks {len(unique_ids)}")
    finally:
        if writer is not None:
            writer.release()
        if shown:
            cv2.destroyAllWindows()

    if frame_size is None:
        video_path.unlink(missing_ok=True)
    heatmap_path = output_dir / "occupancy_density.png"
    zones_path = output_dir / "canopy_zones.json"
    grid_path = output_dir / "occupancy_grid.csv"
    meta_path = output_dir / "run_meta.json"
    if grid.frames > 0:
        write_heatmap(grid, heatmap_path, origin)
    report = coverage_report(grid)
    zones_path.write_text(json.dumps(report, indent=2) + "\n")
    _write_grid_csv(grid, grid_path)
    meta = {
        "project": "shady-2.0",
        "version": __version__,
        "data_origin": origin,
        "source": source,
        "frame_count": grid.frames,
        "detection_rows": rows,
        "fps": fps,
        "frame_width": None if frame_size is None else frame_size[0],
        "frame_height": None if frame_size is None else frame_size[1],
        "unique_track_ids": sorted(unique_ids),
        "weights": weights_meta,
        "ground_plane": plane.to_meta(),
        "detection_metrics": None,
        "detection_metrics_note": "Not computed. No label file was provided for this run.",
        "actuator_command": None,
        "outputs": {
            "detections_csv": str(csv_path),
            "annotated_video": str(video_path) if frame_size is not None else None,
            "heatmap": str(heatmap_path) if grid.frames > 0 else None,
            "zones": str(zones_path),
            "grid_csv": str(grid_path),
        },
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    print(
        f"frames {grid.frames}  rows {rows}  tracks {len(unique_ids)}  "
        f"zones {len(report['zones'])}"
    )
    print(f"wrote {output_dir}")
    return meta


def _show(frame: np.ndarray) -> str:
    try:
        cv2.imshow("SHADY 2.0", frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            return "quit"
        return "shown"
    except cv2.error:
        return "hidden"


def _write_grid_csv(grid: OccupancyGrid, path: Path) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "row",
                "col",
                "x_min_m",
                "y_min_m",
                "x_max_m",
                "y_max_m",
                "observations",
                "unique_tracks",
                "density",
                "occupied",
            ]
        )
        mask = grid.occupied_mask()
        for row in range(grid.n_rows):
            for col in range(grid.n_cols):
                x0, y0, x1, y1 = grid.cell_bounds(row, col)
                writer.writerow(
                    [
                        row,
                        col,
                        f"{x0:.4f}",
                        f"{y0:.4f}",
                        f"{x1:.4f}",
                        f"{y1:.4f}",
                        grid.observations[row][col],
                        len(grid.track_ids[row][col]),
                        f"{grid.density(row, col):.6f}",
                        str(mask[row][col]).lower(),
                    ]
                )


def open_source(source: str) -> tuple[cv2.VideoCapture, float, str]:
    if source.isdigit():
        capture = cv2.VideoCapture(int(source))
        label = f"webcam:{source}"
    else:
        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"video not found: {path}")
        capture = cv2.VideoCapture(str(path))
        label = str(path)
    if not capture.isOpened():
        raise RuntimeError(f"could not open source {source}")
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps < 1 or fps > 120:
        fps = 30.0
    return capture, fps, label
