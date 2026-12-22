"""Run against an extracted package with SHADY_PUBLIC=1 and PYTHONPATH=src."""
from pathlib import Path
import sys
from fastapi.testclient import TestClient
from shady.api.crosswalk import app, PUBLIC, ROOT, retrain_demos

assert PUBLIC and ROOT == Path.cwd().resolve()
assert not (ROOT / "firmware").exists()
assert not any((ROOT / "src/shady").glob("**/*bench*"))
assert "cv2" not in sys.modules and "torch" not in sys.modules
payload = dict(session="visitor-a", lux=87500, temperature=31, humidity=57,
               rain=0, wind=3, red=24, arrivals=12, steps=40)
with TestClient(app) as client:
    for url in ("/", "/app.js", "/app.css", "/api/placement", "/healthz"):
        assert client.get(url).status_code == 200, url
    for url in ("/api/hardware", "/api/bench", "/models/crosswalk/forest_initial.joblib",
                "/openapi.json", "/docs"):
        assert client.get(url).status_code == 404, url

    def step(**changes):
        response = client.post("/api/step", json={**payload, **changes})
        response.raise_for_status()
        return response.json()

    def status(visitor):
        return client.get("/api/status", headers={"X-Shady-Session": visitor}).json()

    assert step()["people"] == []
    step()
    r = step()
    print("Simulated waiters, prediction, applied", r["waiting"], r["prediction"], r["applied"])
    assert r["waiting"] == 12 and r["prediction"] > 0 and r["applied"] > 0
    assert step(manual=80, save=True, steps=1)["saved"]
    step(session="visitor-b")
    s = status("visitor-a")
    assert s["public_demo"] and not s["hardware"]["connected"] and not s["replay"]
    assert s["hardware"]["position"] is None and s["energy"]
    assert s["history"][-1]["corrected"] == 80
    assert "scenario" not in s["history"][-1]
    assert not any(row["corrected"] for row in status("visitor-b")["history"])
    retrain_demos()
    assert status("visitor-a")["comparison"] and not status("visitor-b")["comparison"]
    assert step(reset=True)["version"] > 0
    assert step(session="visitor-b")["version"] == 0
    print("PASS: assets, public mode, ML, simulation, corrections, isolated retraining")
