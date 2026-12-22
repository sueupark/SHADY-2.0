"""One-board HTTP pull protocol. A reply is permission for one bounded jog only."""

from contextlib import closing
import hmac
import sqlite3
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
import joblib
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from shady.learning.forest import ROOT, MODEL
from shady.safety import Action, CommandSource, SafetyContext, SafetyLimits, evaluate


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    key: str = Field(pattern=r"^[0-9a-f]{64}$")
    wiring_verified: bool = False
    limits_verified: bool = False
    stroke_mm: float | None = Field(default=None, gt=0)
    # Worst-case travel including coast and electrical shutdown delay.
    jog_bound_mm: float | None = Field(default=None, gt=0)
    # Operator-observed bench scenario, never taken from the simulator.
    people: int = Field(default=0, ge=0, le=30)
    occupied_bands: int = Field(default=0, ge=0, le=6)


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    nonce: str = Field(pattern=r"^[0-9a-f]{32}$")
    lux: float = Field(ge=0, le=120000)
    temperature: float = Field(ge=-10, le=45)
    humidity: float = Field(ge=0, le=100)
    healthy: bool
    presence: bool
    home: bool
    end: bool
    permitted: bool
    request: Literal["stop", "auto", "extend", "retract"]


def decide(c, s, model):
    if not s.healthy or s.presence or (s.home and s.end):
        return "stop", None, "local interlock"
    if c.occupied_bands > c.people or bool(c.occupied_bands) != bool(c.people):
        return "stop", None, "invalid bench observation"
    x = [[s.lux, s.temperature, s.humidity, c.people, c.occupied_bands / 6]]
    votes = np.array([tree.predict(x)[0] for tree in model.estimators_])
    if not votes.size or not np.all((votes >= 0) & (votes <= 100)):
        return "stop", None, "invalid estimate"
    demand = float(votes.mean())
    if not s.permitted:
        return "stop", demand, "monitor only or permit open"
    if s.request == "stop":
        return "stop", demand, "idle"
    if not (
        c.wiring_verified
        and c.limits_verified
        and c.stroke_mm
        and c.jog_bound_mm
        and c.jog_bound_mm < c.stroke_mm
    ):
        return "stop", demand, "commissioning incomplete"
    auto = s.request == "auto"
    if auto and (not c.people or demand < 50):
        return "stop", demand, "below demo demand threshold"
    retract = s.request == "retract"
    if (retract and s.home) or (not retract and (not s.home or s.end)):
        return "stop", demand, "limit or unknown starting position"
    # EXTEND only from confirmed zero. RETRACT ignores numeric positions in
    # the shared gate; use a conservative upper bound, never log it as measured.
    action = Action.RETRACT if retract else Action.EXTEND
    gate = evaluate(
        CommandSource.ML if auto else CommandSource.USER,
        action,
        SafetyLimits(True, c.stroke_mm),
        SafetyContext(
            s.presence,
            s.healthy,
            c.stroke_mm if retract else 0.0,
            0.0 if retract else c.jog_bound_mm,
            float(np.clip(1 - votes.std() / 50, 0, 1)),
        ),
    )
    return (action.value if gate.allowed else "stop"), demand, ", ".join(gate.reasons)


def signature(key, text):
    return hmac.digest(key.encode(), text.encode(), "sha256").hex()


def create(settings, model, database):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    with closing(sqlite3.connect(database)) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS readings(
            nonce TEXT PRIMARY KEY, received_utc TEXT DEFAULT CURRENT_TIMESTAMP,
            origin TEXT, sample TEXT, people INTEGER, occupied_bands INTEGER,
            demand REAL, issued TEXT, reason TEXT)""")

    @app.post("/v1/poll")
    async def poll(request: Request):
        raw = await request.body()
        if len(raw) > 1024 or not raw.isascii():
            raise HTTPException(400)
        signed = signature(settings.key, "sample:" + raw.decode())
        if not hmac.compare_digest(
            signed.encode(), request.headers.get("x-signature", "").encode()
        ):
            raise HTTPException(401)
        try:
            sample = Sample.model_validate_json(raw)
        except ValidationError:
            raise HTTPException(422)
        cmd, demand, why = decide(settings, sample, model)
        try:
            with closing(sqlite3.connect(database, timeout=0.1)) as con, con:
                con.execute(
                    """INSERT INTO readings(nonce,origin,sample,people,occupied_bands,
                            demand,issued,reason) VALUES(?,?,?,?,?,?,?,?)""",
                    (
                        sample.nonce,
                        "real",
                        raw.decode(),
                        settings.people,
                        settings.occupied_bands,
                        demand,
                        cmd,
                        why,
                    ),
                )
        except sqlite3.IntegrityError:
            raise HTTPException(409)
        mac = signature(settings.key, "reply:" + signed + ":" + cmd)
        return Response(
            cmd + ":" + mac,
            media_type="text/plain",
            headers={"Cache-Control": "no-store"},
        )

    return app


def factory():
    path = ROOT / "config/bench.local.json"
    if not path.exists():
        raise RuntimeError("Missing config/bench.local.json. See firmware/README.md")
    try:
        settings = Settings.model_validate_json(path.read_bytes())
    except ValidationError:
        raise RuntimeError(
            "Invalid bench configuration; check the key and measurements"
        ) from None
    return create(settings, joblib.load(MODEL)["model"], ROOT / "logs/bench.sqlite")
