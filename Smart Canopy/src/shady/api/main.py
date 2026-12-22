"""Local, simulation-only service. No hardware transport."""

import asyncio
import csv
import json
import logging
import os
import numpy as np
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from shady.learning.feedback import Store
from shady.learning.forest import ROOT
from shady.safety import Action, CommandSource, SafetyContext, SafetyLimits, evaluate


def replay(folder):
    meta = json.loads((folder / "run_meta.json").read_text())
    p = meta["ground_plane"]
    if [p[k] for k in ("x_min", "x_max", "y_min", "y_max")] != [0, 3, 0, 12]:
        raise ValueError("Replay requires a 3 × 12 m ground plane starting at (0,0)")
    frames = [[] for _ in range(meta["frame_count"])]
    with (folder / "detections.csv").open() as f:
        for row in csv.DictReader(f):
            if row["in_grid"] == "true":
                frames[int(row["frame_index"])].append(
                    [float(row["ground_x_m"]), float(row["ground_y_m"])]
                )
    return dict(
        frames=frames,
        fps=meta["fps"],
        origin=meta["data_origin"],
        calibration=p["calibration_source"],
    )


@asynccontextmanager
async def lifespan(app):
    app.state.store = Store()
    folder = os.getenv("SHADY_RUN")
    app.state.clip = replay(Path(folder)) if folder else None
    interval = max(5, int(os.getenv("RETRAIN_SECONDS", "300")))
    stop = asyncio.Event()

    async def worker():
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), interval)
            except asyncio.TimeoutError:
                try:
                    await asyncio.to_thread(app.state.store.retrain)
                except Exception:
                    logging.exception("Feedback update failed")

    task = asyncio.create_task(worker())
    try:
        yield
    finally:
        stop.set()
        await task


app = FastAPI(lifespan=lifespan)


class Scene(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    lux: float = Field(ge=0, le=120000)
    temperature: float = Field(ge=-10, le=45)
    humidity: float = Field(ge=0, le=100)
    points: list[tuple[float, float]] = Field(default_factory=list, max_length=30)
    frame: int | None = Field(None, ge=0)
    current: float = Field(ge=0, le=100)
    manual: float | None = Field(None, ge=0, le=100)
    blocked: bool = False
    sensors_ok: bool = True
    save: bool = False
    sample: bool = False


@app.get("/api/status")
def status():
    store, clip = app.state.store, app.state.clip
    return dict(
        history=store.history(),
        comparison=store.state["comparison"],
        clip={**clip, "frames": len(clip["frames"])} if clip else None,
    )


@app.post("/api/step")
def step(s: Scene):
    store = app.state.store
    state = store.state
    points, source = s.points, "simulated"
    if s.frame is not None:
        clip = app.state.clip
        if not clip or s.frame >= len(clip["frames"]):
            raise HTTPException(422, "Missing replay frame")
        points = clip["frames"][s.frame]
        source = "replay:" + clip["origin"] + ":" + clip["calibration"]
    if any(not (0 <= x <= 3 and 0 <= y <= 12) for x, y in points):
        raise HTTPException(422, "Point outside sidewalk")
    if s.save and s.manual is None:
        raise HTTPException(422, "Feedback requires a manual target")
    occupancy = len({min(5, int(x * 2)) for x, y in points}) / 6
    features = [s.lux, s.temperature, s.humidity, len(points), occupancy]
    votes = [tree.predict([features])[0] for tree in state["model"].estimators_]
    prediction = float(np.mean(votes))
    # Simulation heuristic only, not calibrated hardware confidence.
    confidence = float(np.clip(1 - np.std(votes) / 50, 0, 1))
    target = prediction if s.manual is None else s.manual
    action = (
        Action.EXTEND
        if target > s.current
        else Action.RETRACT
        if target < s.current
        else Action.HOLD
    )
    # Virtual stroke only. No learned confidence or real sensor claims.
    if s.blocked and s.current > 0:
        action, target = Action.RETRACT, 0
    gate = evaluate(
        CommandSource.ML if s.manual is None else CommandSource.USER,
        action,
        SafetyLimits(True, 100),
        SafetyContext(s.blocked, s.sensors_ok, s.current, target, confidence),
    )
    applied = target if gate.allowed else s.current
    if s.sample or s.save:
        store.record(
            features,
            prediction,
            s.manual if s.save else None,
            applied,
            source,
            state["through"],
        )
    return dict(
        confidence=confidence,
        prediction=prediction,
        occupancy=occupancy,
        points=points,
        applied=applied,
        action=gate.action.value,
        reasons=gate.reasons,
        saved=s.save,
        version=state["through"],
    )


app.mount(
    "/", StaticFiles(directory=ROOT / "dashboard/dist", html=True, check_dir=False)
)
