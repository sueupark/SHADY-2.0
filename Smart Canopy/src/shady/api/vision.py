"""Local and hosted video sessions. Keep the tracker and temporary media per run."""
import asyncio
import csv
import errno
import logging
import json
from dataclasses import asdict
import io
import math
import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException, APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from typing import Literal
from shady.perception.detector import YoloPersonTracker, sha256_file
from shady.perception.types import RawDetection
from shady.perception.evaluate import score_detections

HOSTED = os.getenv("SHADY_PUBLIC") == "1" or os.getenv("RENDER") == "true"
router = APIRouter()
busy = asyncio.Lock()  # ByteTrack resets a process-wide ID counter on startup.
weights = Path(__file__).resolve().parents[3] / "models/yolo11n.pt"


class Settings(BaseModel):
    camera: bool
    demo: bool = False
    device: Literal["auto", "cpu", "mps"]
    confidence: float = Field(ge=.01, le=1)
    iou: float = Field(ge=.01, le=1)


class Evaluation(BaseModel):
    predictions: str = Field(max_length=32_000_000)
    labels: str = Field(max_length=4_000_000)
    frames: int = Field(gt=0, le=18000)


@router.post("/api/vision/evaluate")
def evaluate(data: Evaluation):
    labels = data.labels.lstrip("\ufeff")
    try:
        reader = csv.DictReader(io.StringIO(labels))
        fields = ["frame_index", "x1", "y1", "x2", "y2"]
        if reader.fieldnames != fields:
            raise ValueError("Use the five template columns. The tracks export contains predictions.")
        for row in reader:
            if not 0 <= int(row["frame_index"]) < data.frames:
                raise ValueError("Frame numbers must refer to this processed clip.")
            box = [row[k] for k in fields[1:]]
            if any(box):
                x, y, right, bottom = map(float, box)
                if not (0 <= x < right < math.inf and 0 <= y < bottom < math.inf):
                    raise ValueError("Check the box coordinates.")
        with TemporaryDirectory() as folder:
            pred, truth = Path(folder)/"tracks.csv", Path(folder)/"labels.csv"
            pred.write_text(data.predictions)
            truth.write_text(labels)
            scores = score_detections(pred, truth)
            return {k: scores[k] for k in ("precision", "recall", "f1", "mean_matched_iou", "frames")}
    except (ValueError, KeyError, TypeError, csv.Error) as exc:
        raise HTTPException(422, "Check your labels. " + str(exc)[:140]) from exc


class Motion:
    def __init__(self):
        self.anchors = {}

    def classify(self, person, now):
        key = person.track_id
        if key is None:
            return "Detecting"
        x, y = person.foot_point
        ax, ay, start, last = self.anchors.get(key, (x, y, now, now))
        fresh = key not in self.anchors or now - last > 1
        if fresh or math.hypot(ax-x, ay-y) > max(5, .12*(person.y2-person.y1)):
            ax, ay, start = x, y, now
        self.anchors[key] = ax, ay, start, now
        return "Waiting" if now-start >= 2 else "Moving" if not fresh else "Tracking"


def load_tracker(settings):
    import torch
    device = settings.device
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    if device == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS is unavailable. Choose CPU.")
    if not weights.exists():
        raise ValueError("Install yolo11n.pt in models/ first.")
    return YoloPersonTracker(weights, settings.confidence, settings.iou, device)


DEMO = weights.parents[1] / "dashboard/crosswalk-dist/demo.mp4"
CACHE = weights.parent / "demo-tracks.json"


def demo_key(settings):
    return [sha256_file(DEMO), sha256_file(weights), settings.confidence, settings.iou]


def build_demo_cache():
    """Run once per Docker build, using the same complete tracking pass as uploads."""
    import cv2
    settings = Settings(camera=False, demo=True, confidence=.25, iou=.5, device="cpu")
    tracker = load_tracker(settings)
    cap = cv2.VideoCapture(str(DEMO), cv2.CAP_FFMPEG)
    frames = []
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frames.append([asdict(p) for p in tracker.track(frame)])
        if not frames or len(frames) != int(cap.get(cv2.CAP_PROP_FRAME_COUNT)):
            raise RuntimeError("Incomplete demo decode")
    finally:
        cap.release()
    CACHE.write_text(json.dumps({"key": demo_key(settings), "frames": frames}))


def cached_demo(settings):
    if settings.device == "mps" or not CACHE.is_file():
        return None
    cache = json.loads(CACHE.read_text())
    if cache["key"] == demo_key(settings):
        return cache["frames"]
    return None


def detect_next(cap, tracker, cached, index):
    ok, frame = cap.read()
    if not ok:
        return None, None
    if frame.size > 4096*2160*3:
        raise ValueError("Use a valid video up to 4K.")
    people = (tracker.track(frame) if cached is None else
              [RawDetection(**p) for p in cached[index]])
    return frame, people


def annotate(frame, people, motion, t, index, rows):
    import cv2
    counts = {"Waiting": 0, "Moving": 0, "Tracking": 0, "Detecting": 0}
    for p in people:
        state = motion.classify(p, t)
        counts[state] += 1
        rows.writerow([index, p.x1, p.y1, p.x2, p.y2, p.confidence, p.track_id, state])
        x, y, right, bottom = map(round, (p.x1, p.y1, p.x2, p.y2))
        color = (225, 87, 30) if state == "Waiting" else (107, 118, 0) if state == "Moving" else (84, 65, 51)
        label = f"#{p.track_id or '?'} {state} {p.confidence:.0%}"
        scale = max(.45, frame.shape[1]/2200)
        (w, h), base = cv2.getTextSize(label, 0, scale, 1)
        left = max(0, min(x, frame.shape[1]-w-10))
        top = max(0, y-h-base-8)
        cv2.rectangle(frame, (x, y), (right, bottom), color, 2)
        cv2.rectangle(frame, (left, top), (left+w+10, top+h+base+8), color, -1)
        cv2.putText(frame, label, (left+5, top+h+4), 0, scale, (255,255,255), 1, cv2.LINE_AA)
    return counts, cv2.imencode(".jpg", frame, [1, 82])[1].tobytes()


class HostedWriter:
    """Use bundled libx264 because Linux OpenCV wheels may lack an AVC encoder."""

    def __init__(self, path, fps, size):
        from imageio_ffmpeg import get_ffmpeg_exe

        self.size = size
        self.process = subprocess.Popen([
            get_ffmpeg_exe(), "-loglevel", "error", "-nostdin",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % size,
            "-r", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264",
            "-threads", "1", "-preset", "ultrafast", "-crf", "23",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(path),
        ], stdin=subprocess.PIPE)

    def write(self, frame):
        if frame.shape[1::-1] != self.size:
            raise ValueError("Video dimensions changed during recording.")
        self.process.stdin.write(memoryview(frame))

    def release(self):
        try:
            self.process.stdin.close()
        finally:
            if self.process.wait():
                raise ValueError("Could not finish the annotated MP4.")


async def receive(method):
    if HOSTED:
        return await asyncio.wait_for(method(), timeout=90)
    return await method()


async def run(ws, folder, settings):
    import cv2
    import numpy as np
    camera = settings.camera
    demo = HOSTED and settings.demo and not camera
    cached = await asyncio.to_thread(cached_demo, settings) if demo else None
    tracker = None if cached is not None else await asyncio.to_thread(load_tracker, settings)
    await ws.send_json({"ready": "cpu", "cached": True} if cached is not None
                       else {"ready": tracker.device})
    source = DEMO if demo else folder / "input.mp4"
    if not camera and not demo:
        with source.open("wb") as out:
            while chunk := await receive(ws.receive_bytes):
                if out.tell()+len(chunk) > 100*1024**2:
                    raise ValueError("Choose a clip under 100 MB.")
                out.write(chunk)
    cap = None
    if not camera:
        if HOSTED:
            with source.open("rb") as video:
                header = video.read(16)
            if not (header[4:8] in (b"ftyp", b"moov", b"wide", b"mdat")
                    or header.startswith(b"\x1aE\xdf\xa3") or header[8:12] == b"AVI "):
                raise ValueError("Choose an MP4, MOV, WebM, MKV or AVI video.")
        cap = await asyncio.to_thread(cv2.VideoCapture, str(source), cv2.CAP_FFMPEG)
    writer = None
    output = folder / "tracked.mp4"
    data = folder / "tracks.csv"
    motion = Motion()
    index = 0
    start = time.monotonic()
    try:
        fps = 10 if camera else cap.get(cv2.CAP_PROP_FPS)
        if not 0 < fps <= 120:
            raise ValueError("Cannot read this video. Try an H.264 MP4.")
        with data.open("w") as handle:
            rows = csv.writer(handle)
            rows.writerow("frame_index x1 y1 x2 y2 confidence track_id state".split())
            # One frame of lookahead overlaps inference with the browser round trip.
            # Commit rows and video only after the preceding frame is acknowledged.
            pending = None
            while True:
                if camera:
                    chunk = await receive(ws.receive_bytes)
                    if not chunk:
                        break
                    if HOSTED and not chunk.startswith(b"\xff\xd8"):
                        raise ValueError("Invalid camera frame.")
                    frame = cv2.imdecode(np.frombuffer(chunk, np.uint8), 1)
                    t = time.monotonic()-start
                else:
                    if pending is None:
                        pending = await asyncio.to_thread(detect_next, cap, tracker, cached, index)
                    frame, people = pending
                    pending = None
                    if frame is None:
                        break
                    t = index/fps
                if frame is None or frame.size > 4096*2160*3:
                    raise ValueError("Use a valid video up to 4K.")
                if camera:
                    people = await asyncio.to_thread(tracker.track, frame)
                if writer is None:
                    if HOSTED:
                        writer = HostedWriter(output, fps, frame.shape[1::-1])
                    else:
                        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"avc1"), fps, frame.shape[1::-1])
                        if not writer.isOpened():
                            raise ValueError("H.264 encoding is unavailable in this OpenCV build.")
                counts, jpeg = await asyncio.to_thread(annotate, frame, people, motion, t, index, rows)
                await asyncio.to_thread(writer.write, frame)
                await ws.send_json({"counts": counts, "frame": index, "seconds": t})
                await ws.send_bytes(jpeg)
                index += 1
                if not camera:
                    if HOSTED:
                        pending = await asyncio.to_thread(detect_next, cap, tracker, cached, index)
                    if await receive(ws.receive_text) == "stop":
                        break
                if (output.exists() and output.stat().st_size > 150*1024**2) or index >= 18000:
                    break
    finally:
        if cap is not None:
            cap.release()
        if writer is not None:
            await asyncio.to_thread(writer.release)
    if not index:
        raise ValueError("No frames decoded.")
    for path in (data, output):
        await ws.send_json({"file": path.name})
        with path.open("rb") as handle:
            while chunk := handle.read(512*1024):
                await ws.send_bytes(chunk)
        await ws.send_json({"complete": path.name})


@router.websocket("/api/vision")
async def vision(ws: WebSocket):
    host = ws.headers.get("host", "")
    origin = ws.headers.get("origin")
    local = host.split(":")[0] in ("localhost", "127.0.0.1") and origin == "http://" + host
    secure = HOSTED and host and origin == "https://" + host
    if not (local or secure):
        await ws.close()
        return
    await ws.accept()
    try:
        if busy.locked():
            raise ValueError("Another video is running. Stop it before starting a new one.")
        async with busy:
            settings = Settings(**await receive(ws.receive_json))
            with TemporaryDirectory() as folder:
                await run(ws, Path(folder), settings)
    except WebSocketDisconnect:
        return
    except asyncio.TimeoutError:
        await ws.send_json({"error": "Video session timed out. Start a new run."})
    except ValueError as exc:
        await ws.send_json({"error": str(exc)[:240]})
    except Exception as exc:
        logging.getLogger(__name__).exception("Video processing failed")
        if isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, errno.EDQUOT):
            message = ("Server storage is full. Try again later." if HOSTED else
                       "Low disk space. Free up space on your device and try again.")
        elif isinstance(exc, FileNotFoundError) and "No usable temporary directory" in str(exc):
            message = "Cannot create temporary files. Check storage and folder permissions."
        else:
            message = "Video processing failed. Check the server log for details."
        await ws.send_json({"error": message})
    await ws.close()
