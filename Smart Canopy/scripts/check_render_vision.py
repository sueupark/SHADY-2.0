"""Run in the packaged app with SHADY_PUBLIC=1, PYTHONPATH=src and httpx."""
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from shady.api.crosswalk import app, PUBLIC

assert PUBLIC
headers = {"host": "test.onrender.com", "origin": "https://test.onrender.com"}


def track(client, clip, camera=False, demo=False):
    with client.websocket_connect("/api/vision", headers=headers) as ws:
        ws.send_json(dict(demo=demo, camera=camera, confidence=.25, iou=.5, device="auto"))
        ready = ws.receive_json()
        assert ready["ready"] == "cpu" and ready.get("cached", False) == demo
        if not camera and not demo:
            for i in range(0, len(clip), 524288):
                ws.send_bytes(clip[i:i+524288])
            ws.send_bytes(b"")
        count = 0
        while True:
            if camera:
                ws.send_bytes(clip if count < 3 else b"")
            data = ws.receive_json()
            if "file" in data:
                break
            assert data["frame"] == count and "counts" in data, data
            frame = ws.receive_bytes()
            assert frame.startswith(b"\xff\xd8")
            count += 1
            if not camera:
                ws.send_text("next")
        assert count == (3 if camera else 351)
        results = {}
        for name in ("tracks.csv", "tracked.mp4"):
            if results:
                data = ws.receive_json()
            assert data == {"file": name}, data
            buf = bytearray()
            while "bytes" in (chunk := ws.receive()):
                buf.extend(chunk["bytes"])
            results[name] = buf
        with TemporaryDirectory() as folder:
            path = Path(folder)/"replay.mp4"
            path.write_bytes(results["tracked.mp4"])
            cap = cv2.VideoCapture(str(path))
            assert cap.read()[0] and int(cap.get(7)) == count
            cap.release()
        print("Verified MP4 frames", count, flush=True)
        return results["tracks.csv"].decode()


with TestClient(app) as client:
    try:
        with client.websocket_connect("/api/vision", headers={**headers, "origin":"https://other.example"}):
            raise AssertionError("Cross-origin request accepted")
    except WebSocketDisconnect:
        pass
    assert client.get("/models/yolo11n.pt").status_code == 404
    demo = client.get("/demo.mp4")
    labels = client.get("/ground_truth.csv")
    assert demo.status_code == labels.status_code == 200
    tracks = track(client, demo.content)
    from shady.api.vision import CACHE, Settings, cached_demo
    if CACHE.is_file():
        assert track(client, None, demo=True) == tracks
        for conf, iou in ((.4, .5), (.25, .7)):
            assert cached_demo(Settings(camera=False, demo=True, device="auto",
                                        confidence=conf, iou=iou)) is None
    assert {"Moving", "Waiting"} <= {row["state"] for row in csv.DictReader(io.StringIO(tracks))}
    scores = client.post("/api/vision/evaluate", json=dict(predictions=tracks, labels=labels.text, frames=351))
    assert scores.json()["frames"] == 5, scores.text
    print(scores.json())
    cap = cv2.VideoCapture("dashboard/crosswalk-dist/demo.mp4")
    jpeg = cv2.imencode(".jpg", cap.read()[1])[1].tobytes()
    cap.release()
    assert len(track(client, jpeg, True).splitlines()) > 1
