"""Independent simulation sessions sharing only the crosswalk feedback store."""

import asyncio
import json
import logging
from random import Random
import os
import time
from contextlib import asynccontextmanager
from threading import Lock

import numpy as np
from fastapi import FastAPI, HTTPException, Header
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from shady.api.vision import router as vision_router
from shady.decision.controller import DEFAULTS, Controller, Tuning
from shady.learning.corrections import Corrections
from shady.learning.crosswalk import FEATURES, OUT, ROOT
from shady.occupancy.coverage import SITE, cell_index, summarize
from shady.occupancy.layout import inside
from shady.perception.behavior import Behavior
from shady.perception.crowd import Crowd, SPACING
from shady.perception.waiting_run import replay

DT = 0.25
PUBLIC = os.getenv("SHADY_PUBLIC") == "1" or os.getenv("RENDER") == "true"
PUBLIC_LIMIT = 8



class Input(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    session: str = Field(min_length=1, max_length=80)
    lux: float = Field(ge=0, le=120000)
    temperature: float = Field(ge=-5, le=43)
    humidity: float = Field(ge=0, le=100)
    rain: float = Field(ge=0, le=25)
    wind: float = Field(ge=0, le=30)
    rush: bool = False
    vary_rows: bool = True
    vary_arrivals: bool = False
    arrivals: int = Field(ge=0, le=16)
    red: int = Field(ge=10, le=90)
    manual: float | None = Field(None, ge=0, le=100)
    # Projected object bounds (xmin, ymin, xmax, ymax) in site metres.
    obstacles: list[tuple[float, float, float, float]] = Field(default_factory=list, max_length=128)
    blocked: bool = False
    fault: bool = False
    replay: bool = False
    empty: bool = False
    save: bool = False
    reset: bool = False
    paused: bool = False
    tuning: Tuning = DEFAULTS
    steps: int = Field(1, ge=1, le=40)
    walk_s: int = Field(SITE["walk_s"], ge=6, le=90)


def actors(t, c, *, signal=None, rush_traffic=None):
    """Deterministic positions. The classifier receives no actor intent labels."""
    if c.empty or t < 1:
        return []
    a, b, w, h = SITE["waiting"]
    u, v, l, d = SITE["route"]
    x, y, r, m = SITE["crosswalk"]
    cycle = c.red + c.walk_s
    epoch = int(t // cycle)
    phase = t % cycle
    people = []
    if signal is not None:
        epoch, phase = signal
    # Alternate centre-left and centre-right, then work outwards.
    # Each approach stays on its own half until WALK.
    cx, cy, width, depth = SITE["canopy"]
    left, right = max(cx, a), min(cx + width, a + w)
    bottom = max(cy, b) + 0.20
    top = min(b + h, cy + depth) - 0.50
    columns = max(0, int((right - left) / 0.5))
    rows = max(0, min(int((top - bottom) / 0.5) + 1, int(r / SPACING)))
    if columns and rows:
        dx = (right - left) / columns
        dy = (top - bottom) / max(1, rows - 1)
    count = min(c.arrivals, columns * rows)
    # Rebuild the same arrival plan on every tick of this signal cycle.
    rng = Random(f"{c.session}/{epoch}")
    if c.vary_arrivals and count:
        count = rng.randint(max(1, count - 2 if c.rush else count // 3), count)
    used = [0] * rows
    for i in range(count):
        # Reserve a centre-first slot in a row with capacity. The third
        # row is overflow for a full pair of primary rows.
        available = [j for j in range(min(2, rows)) if used[j] < columns]
        if not available or not c.vary_rows:
            available = [j for j in range(rows) if used[j] < columns]
        row = rng.choice(available) if c.vary_rows else available[0]
        rank = used[row]
        used[row] += 1
        middle = (columns - 1) // 2
        col = middle - rank // 2 if rank % 2 == 0 else middle + 1 + rank // 2
        from_left = rank % 2 == 0
        offset = rng.uniform(0, 0.65) if c.vary_arrivals else 0
        # Allow approach from the boundary and reserve time for dwell,
        # demand confirmation and a possible second opening stroke.
        first = 7.0
        last = max(first, c.red - 10)
        arrival = first + (last - first) * (i + offset) / count
        px = left + dx * (col + 0.5)
        py = top - row * dy
        if phase < arrival:
            px += (-1 if from_left else 1) * 1.25 * (arrival - phase)
        elif phase >= c.red:
            # Parallel exits, outside row takes the far crosswalk lane.
            lane = x + r * (1 - (row + 0.5) / rows)
            path = max(0, (phase - c.red - (columns - 1 - col) * 0.12) * 1.42)
            py -= max(0, path - (lane - px))
            px = min(lane, px + path)
        if u <= px <= u + l and py >= y:
            people.append((100 * epoch + i, float(px), float(py)))
    for i in range(5):
        distance = (t - 1) * 1.25 - i * l / 5
        if distance < 0:
            continue
        pos = distance % l
        people.append(
            (
                -(i + 1) - 10 * int(distance / l),
                u + (pos if i % 2 else l - pos),
                v + d * (0.25 + 0.48 * (i % 2)),
            )
        )
    if rush_traffic is None:
        rush_traffic = c.rush
    if rush_traffic:
        # Additional streams enter at the sidewalk boundaries.
        for i in range(8):
            distance = (t - 1) * 1.3 - i * l / 8
            if distance < 0:
                continue
            lap, pos = divmod(distance, l)
            people.append((-500000 - 10 * int(lap) - i,
                           u + (pos if i % 2 else l - pos),
                           v + d * (0.98 if i % 2 else 0.02)))
    # Send one passer through the vacant shelter after the queue
    # has departed, only if the full traverse fits before the next WAIT.
    left, _, width, _ = SITE["sidewalk"]
    _, base, _, depth = SITE["canopy"]
    ramp = SITE["ramp"]
    low = max(base, ramp[1] + ramp[3])
    if c.arrivals:
        pos = (phase - c.red - 3) * 1.35
        if c.walk_s >= 3 + width / 1.35 and 0 <= pos < width:
            side = epoch % 2
            px = left + (pos if side else width - pos)
            people.append((-2000000 - epoch, px, low + (base + depth - low) * 0.5))
        return people
    for side in (0, 1):
        distance = (t - 1 - side * 1.5) * 1.2
        if distance < 0:
            continue
        lap, pos = divmod(distance, width)
        py = low + (base + depth - low) * (0.23 + 0.41 * side)
        px = left + (pos if side else width - pos)
        people.append((-1000000 - 2 * int(lap) - side, px, py))
    return people


class Session:
    def __init__(self, c, clip, strategy="Adaptive"):
        self.controller = Controller(strategy)
        self.last_features = None
        self.trails = {}
        self.elapsed = 0.0
        self.updated = time.monotonic()
        self.clock = 0.0
        self.applied = 0.0
        self.tick = 0
        self.b = Behavior()
        self.crowd = Crowd()
        self.plan = c.model_copy(update={"empty": False})
        self.cycle_start = 0.0
        self.epoch = 0
        self.excluded = set()
        self.display_ids = {}
        self.source = c.replay
        self.recent = []
        self.index = 0

    def simulate(self, t, c):
        # Finish the current signal cycle on its original schedule. Replacing
        # the plan mid-cycle would move existing tracks to new destinations.
        if t - self.cycle_start >= self.plan.red + self.plan.walk_s:
            self.cycle_start = t
            self.epoch += 1
            self.plan = c.model_copy(update={"empty": False})
        phase = t - self.cycle_start
        # Keep waiting destinations fixed, but start admitting extra through
        # traffic immediately without waiting for the next signal cycle.
        candidates = actors(t, self.plan, signal=(self.epoch, phase), rush_traffic=c.rush)
        active = self.crowd.positions
        ids = {k for k, _, _ in candidates}
        self.excluded.intersection_update(ids)
        # Never spawn halfway along a route when admissions resume.
        if c.empty or c.paused:
            self.excluded.update(ids - active.keys())
        elif not c.arrivals:
            self.excluded.update(k for k in ids if k >= 0 and k not in active)
        # A new stream can have virtual walkers already halfway through a
        # lap. Admit only the first step at the correct entrance, never the
        # outgoing end or an interior point. Existing tracks finish normally.
        start, _, span, _ = SITE["route"]
        for k, x, _ in candidates:
            if -1000000 < k <= -500000 and k not in active:
                travelled = x - start if (-k) % 2 else start + span - x
                if travelled >= 1.3 * DT + 1e-8:
                    self.excluded.add(k)
            elif -2000000 < k <= -1000000 and k not in active:
                left, _, width, _ = SITE["sidewalk"]
                travelled = x - left if (-k) % 2 else left + width - x
                if travelled >= 1.2 * DT + 1e-8:
                    self.excluded.add(k)
        targets = [p for p in candidates if p[0] not in self.excluded]
        # A shorter WALK or a switch out of passing-only can leave a
        # pedestrian on screen when their original schedule ends.
        left, _, width, _ = SITE["sidewalk"]
        for k, (x, y) in active.items():
            if k in ids:
                continue
            if k >= 0:
                if y > SITE["road"][1] + 0.1:
                    targets.append((k, max(x, SITE["crosswalk"][0] + 0.2),
                                    max(SITE["road"][1], y - 1.42 * DT)))
            elif k <= -500000:
                direction = 1 if (-k) % 2 else -1
                speed = 1.3 if k > -1000000 else 1.2
                nx = x + direction * speed * DT
                if left <= nx <= left + width:
                    targets.append((k, nx, y))
        people = self.b.update(t, self.crowd.update(t, targets))
        for p in people:
            p["overhead_clear"] = True  # synthetic overhead geometry only
        return people

    def step(self, c, store, clip, record=True):
        self.updated = time.monotonic()
        t = self.clock
        if c.replay:
            frames = clip["frames"]
            if t > frames[-1]["t"] + 1 / clip["fps"]:
                self.index = 0
                self.trails = {}
                self.clock = t = 0
                self.recent = []
            while self.index + 1 < len(frames) and frames[self.index + 1]["t"] <= t:
                self.index += 1
            people = frames[self.index]["people"]
            source = "replay:" + clip["origin"] + ":" + clip["calibration"]
        else:
            people = self.simulate(t, c)
            source = "simulated"
        if not c.paused:
            self.trails = {
                p["id"]: (self.trails.get(p["id"], []) + [[p["x"], p["y"]]])[-20:]
                for p in people
                if p["id"] is not None
            }
        people = [dict(p, trail=self.trails.get(p["id"], [])) for p in people]
        area = summarize(people, self.applied)
        x = {
            k: getattr(c, k)
            if k in ("lux", "humidity", "temperature", "rain")
            else area[k]
            for k in FEATURES
        }
        state = store.state
        # Reuse votes only for identical inputs and the exact same loaded model.
        key = (state["through"], tuple(x.values()))
        if key != self.last_features:
            # Validate once for the forest instead of converting the same row per tree.
            row = np.asarray([key[1]], dtype=np.float32)
            if not np.isfinite(row).all():
                raise ValueError("Non-finite model features")
            votes = [tree.predict(row, check_input=False)[0] for tree in state["model"].estimators_]
            self.prediction = float(np.mean(votes))
            self.agreement = float(np.clip(1 - np.std(votes) / 50, 0, 1))
            self.last_features = key
        pred = self.prediction
        agreement = self.agreement
        signal = c if c.replay else self.plan
        cycle = signal.red + signal.walk_s
        phase = self.clock % cycle if c.replay else t - self.cycle_start
        walk = phase >= signal.red
        remaining = (cycle if walk else signal.red) - phase
        control = self.controller.advance(
            self.applied,
            pred,
            agreement,
            people,
            c,
            int(self.clock // cycle) if c.replay else self.epoch,
            walk and not c.replay,
            remaining,
            0 if c.paused else DT,
            c.tuning,
        )
        self.applied = control["applied"]
        area = summarize(people, self.applied)
        # Retain occupancy frequency but draw each tile around the observed
        # foot positions, including when a track lies on a grid boundary.
        if not c.paused or not self.recent:
            points = [(cell_index(p["x"], p["y"], area["cols"], area["rows"]),
                       p["x"], p["y"]) for p in people
                      if p["state"] == "waiting" and inside(SITE["waiting"], p["x"], p["y"])]
            self.recent = (self.recent + [(area["cells"], points)])[-40:]
        heat = np.zeros(area["cols"] * area["rows"])
        totals = {}
        for cells, points in self.recent:
            heat[cells] += 1 / len(self.recent)
            for index, px, py in points:
                sx, sy, count = totals.get(index, (0, 0, 0))
                totals[index] = sx + px, sy + py, count + 1
        centres = {i: (sx / n, sy / n) for i, (sx, sy, n) in totals.items()}
        # Keep source identifiers for routing and tracking. Assign a stable
        # positive number at the dashboard boundary, including batched frames.
        for person in people:
            key = person["id"]
            if key is not None:
                person["id"] = self.display_ids.setdefault(key, len(self.display_ids) + 1)
        area["uncovered"] = [self.display_ids.get(k) for k in area["uncovered"]]
        if record and (c.save or (not c.paused and self.tick % 12 == 0)):
            store.capture(
                c.session,
                source,
                x,
                pred,
                c.manual if c.save else None,
                self.applied,
                control["safety"],
                c.wind,
                area["coverage"],
                state["through"],
            )
        if not c.paused:
            self.elapsed += DT
            self.clock += DT
            self.tick += 1
        return dict(
            **area,
            **control,
            people=people,
            prediction=pred,
            heat=heat.tolist(),
            heat_centres=centres,
            source=source,
            seconds=t,
            elapsed=self.elapsed,
            walk=walk,
            countdown=int(np.ceil(remaining)),
            manual=c.manual,
            wind=c.wind,
            lux=c.lux,
            rain=c.rain,
            saved=c.save,
            version=state["through"],
        )


def new_demo_store():
    # Share the immutable initial forest. Retraining replaces only this
    # visitor's state and writes to a server-generated temporary directory.
    temp = TemporaryDirectory(dir=app.state.temp_root)
    folder = Path(temp.name)
    store = Corrections(folder / "events.sqlite", folder / "forest.joblib",
                        initial_state=app.state.store.state)
    store.temp = temp
    return store


def expire_sessions():
    now = time.monotonic()
    for key, session in list(app.state.sessions.items()):
        if now - session.updated > 600:
            del app.state.sessions[key]


@asynccontextmanager
async def lifespan(app):
    if PUBLIC or os.getenv("SHADY_BROWSER_TEST"):
        temporary = TemporaryDirectory()
        app.state.temp_root = temporary.name
        folder = Path(temporary.name)
        app.state.store = Corrections(
            folder / "test.sqlite", folder / "candidate.joblib"
        )
    else:
        temporary = None
        app.state.store = Corrections()
    app.state.sessions = {}
    app.state.clip = replay(os.environ["SHADY_RUN"]) if not PUBLIC and os.getenv("SHADY_RUN") else None
    stop = asyncio.Event()
    interval = max(5, int(os.getenv("RETRAIN_SECONDS", "300")))

    async def worker():
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), interval)
            except asyncio.TimeoutError:
                try:
                    if PUBLIC:
                        await asyncio.to_thread(retrain_demos)
                    else:
                        await asyncio.to_thread(app.state.store.retrain)
                except Exception:
                    logging.exception("Crosswalk feedback update failed")

    task = asyncio.create_task(worker())
    try:
        yield
    finally:
        stop.set()
        await task
        app.state.sessions.clear()
        if temporary:
            temporary.cleanup()


def retrain_demos():
    with lock:
        expire_sessions()
        stores = [s.demo_store for s in app.state.sessions.values()]
    for store in stores:
        store.retrain()


app = FastAPI(lifespan=lifespan, openapi_url=None if PUBLIC else "/openapi.json")
app.include_router(vision_router)
lock = Lock()


@app.get("/healthz")
async def health():
    return {"status": "ok", "mode": "simulation", "vision": "YOLO11n + ByteTrack"}


@app.get("/api/status")
def status(x_shady_session: str | None = Header(default=None)):
    store = app.state.store
    if PUBLIC:
        with lock:
            session = app.state.sessions.get(x_shady_session)
            if session:
                store = session.demo_store
    return dict(
        public_demo=PUBLIC,
        tuning=DEFAULTS.model_dump(),
        hardware={
            "connected": False,
            "position": None,
            "outputs": "Disabled in simulation",
        },
        energy=json.loads(
            (ROOT / "reports/energy-coverage/metrics/comparison.json").read_text()
        )
        if (ROOT / "reports/energy-coverage/metrics/comparison.json").exists()
        else None,
        site=SITE,
        map_available=(ROOT / "reports/energy/figures/placement.png").exists(),
        history=[{k: v for k, v in row.items() if k != "scenario"}
                 for row in store.history()] if PUBLIC else store.history(),
        comparison=store.state["comparison"],
        model=json.loads((OUT / "metrics/model.json").read_text()),
        behavior=json.loads((OUT / "metrics/behavior.json").read_text())["primary"],
        demo=json.loads((OUT / "metrics/feedback.json").read_text())["scores"],
        replay=bool(app.state.clip),
    )


@app.get("/api/placement")
def placement():
    return FileResponse(ROOT / "reports/energy/figures/placement.png")


@app.post("/api/step")
def step(c: Input):
    clip = app.state.clip
    if c.replay and not clip:
        raise HTTPException(422, "No registered recording")
    if c.save and c.manual is None:
        raise HTTPException(422, "Manual correction required")
    with lock:
        sessions = app.state.sessions
        expire_sessions()
        session = sessions.get(c.session)
        if PUBLIC and not session and len(sessions) >= PUBLIC_LIMIT:
            raise HTTPException(503, "Demo busy. Try again later.")
        if not session or c.reset or session.source != c.replay:
            previous = session
            sessions[c.session] = session = Session(c, clip)
            if PUBLIC:
                session.demo_store = previous.demo_store if previous else new_demo_store()
        store = session.demo_store if PUBLIC else app.state.store
        record = not os.getenv("SHADY_PREVIEW")
        frames = []
        extensions = []
        # Always show the initial empty frame, including accelerated resets.
        if not c.paused and c.steps > 1 and (session.tick or c.replay):
            interim = c.model_copy(update={"save": False, "steps": 1})
            for _ in range(c.steps - 1):
                sample = session.step(interim, store, clip, record)
                extensions.append(sample["applied"])
                frames.append([[p["id"], p["x"], p["y"], p["state"]] for p in sample["people"]])
        result = session.step(c, store, clip, record)
        return dict(
            **result,
            frames=frames,
            extensions=extensions,
            paused=c.paused,
            reset=c.reset,
            clearance_pause=result["safety"] in (
                "Object in opening path", "Pedestrian in opening path",
                "Object in closing path", "Pedestrian in closing path", "Checking clearance"
            ),
        )


app.mount(
    "/",
    StaticFiles(
        directory=ROOT / "dashboard/crosswalk-dist", html=True, check_dir=False
    ),
)
