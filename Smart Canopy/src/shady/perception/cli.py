"""Command line for webcam and video detection."""

from __future__ import annotations

import argparse
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import cv2

from shady.data_origin import DataOrigin
from shady.occupancy.homography import load_ground_plane
from shady.perception.detector import YoloPersonTracker, resolve_weights, sha256_file
from shady.perception.pipeline import iter_capture, open_source, process_frames

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PLANE = ROOT / "config" / "ground_plane.example.yaml"
DEFAULT_WEIGHTS = "yolo11n.pt"


def _versions() -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for name in ("ultralytics", "torch", "opencv-python", "numpy", "matplotlib"):
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    found["cv2"] = cv2.__version__
    return found


def _device(requested: str) -> str | None:
    if requested != "auto":
        return requested
    try:
        import torch
    except ImportError:
        return "cpu"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detect and track pedestrians, then build a sidewalk occupancy map."
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Webcam index (0) or a path to a video file.",
    )
    parser.add_argument(
        "--origin",
        required=True,
        choices=[item.value for item in DataOrigin],
        help="real, simulated, or synthetic. Required so the log is not unlabeled.",
    )
    parser.add_argument("--weights", default=DEFAULT_WEIGHTS)
    parser.add_argument("--ground-plane", type=Path, default=DEFAULT_PLANE)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="auto", help="auto, cpu, or mps")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--no-display", action="store_true")
    parser.add_argument(
        "--crosswalk",
        action="store_true",
        help="Use intersection coordinates and export per-track waiting analytics",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.crosswalk and args.ground_plane == DEFAULT_PLANE:
        args.ground_plane = ROOT / "config/crosswalk_plane.example.yaml"
    if not args.ground_plane.is_file():
        raise SystemExit(f"ground plane config not found: {args.ground_plane}")
    weights = resolve_weights(args.weights, ROOT / "models")
    device = _device(args.device)
    print(f"weights {weights}")
    print(f"sha256 {sha256_file(weights)}")
    print(f"device {device}")
    print(f"ground plane {args.ground_plane}")
    capture, fps, label = open_source(args.source)
    try:
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        if width <= 0 or height <= 0:
            ok, sample = capture.read()
            if not ok:
                raise SystemExit(f"source produced no frames: {args.source}")
            height, width = sample.shape[:2]
            capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        plane = load_ground_plane(args.ground_plane, width, height)
        if plane.calibration_source != "measured":
            print(
                "ground plane is defined, not a measured calibration; "
                f"meter coordinates depend on {args.ground_plane}"
            )
        tracker = YoloPersonTracker(
            weights,
            conf=args.conf,
            iou=args.iou,
            device=device,
            imgsz=args.imgsz,
        )
        meta = process_frames(
            iter_capture(capture, fps),
            tracker,
            plane,
            args.output_dir,
            origin=args.origin,
            fps=fps,
            source=label,
            show=not args.no_display,
            max_frames=args.max_frames,
            weights_meta={
                "requested": args.weights,
                "path": str(weights),
                "sha256": sha256_file(weights),
                "device": device,
                "conf": args.conf,
                "iou": args.iou,
                "imgsz": args.imgsz,
                "packages": _versions(),
            },
        )
    finally:
        capture.release()
    if args.crosswalk and meta["frame_count"]:
        from shady.perception.waiting_run import export

        export(args.output_dir, 100)
    print(
        json.dumps(
            {"frame_count": meta["frame_count"], "output_dir": str(args.output_dir)}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
