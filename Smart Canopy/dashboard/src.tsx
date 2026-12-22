import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Point = [number, number];
type Result = {
  points: Point[];
  prediction: number;
  applied: number;
  occupancy: number;
  action: string;
  reasons: string[];
  saved: boolean;
};
type EventRow = {
  timestamp: string;
  predicted: number;
  applied: number;
  people: number;
  corrected: number | null;
};
type Status = {
  history: EventRow[];
  comparison?: { before: { mae: number }; after: { mae: number } };
  clip?: { frames: number; fps: number; origin: string; calibration: string };
};
const initial = {
  lux: 76000,
  temperature: 29,
  humidity: 54,
  people: 9,
  manual: 45,
  auto: true,
  blocked: false,
  sensors_ok: true,
  replay: false,
};
const range = (n: number) => Array.from({ length: n }, (_, i) => i);
const pct = (x?: number) => (x == null ? "—" : x.toFixed(1) + "%");
function MapView({ result, heat }: { result?: Result; heat: number[] }) {
  return (
    <svg
      viewBox="0 0 800 345"
      role="img"
      aria-label="Overhead sidewalk with teal canopy, pedestrians and golden occupancy heatmap"
    >
      <defs>
        <pattern
          id="paving"
          width="32"
          height="32"
          patternUnits="userSpaceOnUse"
        >
          <rect width="32" height="32" fill="#e7e7df" stroke="#d6d9d2" />
        </pattern>
        <pattern
          id="awning"
          width="48"
          height="48"
          patternUnits="userSpaceOnUse"
        >
          <rect width="48" height="48" fill="#139981" />
          <rect width="24" height="48" fill="#0a796e" />
        </pattern>
      </defs>
      <rect width="800" height="345" fill="#cedcca" />
      <rect y="262" width="800" height="83" fill="#505d60" />
      <path
        d="M0 318H800"
        stroke="#e2e2cb"
        strokeWidth="4"
        strokeDasharray="50 36"
      />
      <rect y="64" width="800" height="192" fill="url(#paving)" />
      {range(8).map((i) => (
        <g key={i} transform={"translate(" + (48 + i * 100) + " 26)"}>
          <circle r="27" fill="#84a88c" />
          <circle cx="-6" cy="-6" r="21" fill="#a0bd93" />
        </g>
      ))}
      {heat.map((v, i) => (
        <rect
          key={i}
          x={16 + (i % 24) * 32}
          y={64 + Math.floor(i / 24) * 32}
          width="32"
          height="32"
          fill="#ff9300"
          opacity={Math.min(0.95, Math.sqrt(v))}
        />
      ))}
      {result?.points.map(([x, y], i) => (
        <g
          key={i}
          transform={"translate(" + (16 + y * 64) + " " + (64 + x * 64) + ")"}
        >
          <ellipse rx="9" ry="13" fill="#163740" />
          <circle r="7" fill="#ffc887" stroke="#fff" strokeWidth="2" />
        </g>
      ))}
      <rect
        x="16"
        y="64"
        width="768"
        height={(result?.applied ?? 0) * 1.92}
        opacity=".46"
        fill="url(#awning)"
        style={{ transition: "height .28s" }}
      />
      <path d="M16 64H784" stroke="#124842" strokeWidth="7" />
      <text x="24" y="294" fill="white" fontSize="15" letterSpacing="2">
        12 M × 3 M / SIDEWALK
      </text>
    </svg>
  );
}
function Chart({
  rows,
  traffic = false,
}: {
  rows: EventRow[];
  traffic?: boolean;
}) {
  const max = traffic ? Math.max(10, ...rows.map((r) => r.people)) : 100;
  const series = traffic
    ? (["people"] as const)
    : (["predicted", "applied"] as const);
  return (
    <div>
      <h4>{traffic ? "Pedestrians" : "Extension (%)"}</h4>
      <svg viewBox="0 0 360 110">
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <text x="0" y={12 + 90 * v} fontSize="11" fill="#627572">
              {Math.round(max * (1 - v))}
            </text>
            <path d={"M30 " + (8 + 90 * v) + "h325"} stroke="#e1e9e6" />
          </g>
        ))}
        {series.map((key, j) => (
          <polyline
            key={key}
            points={rows
              .map(
                (r, i) =>
                  30 +
                  (320 * i) / Math.max(1, rows.length - 1) +
                  "," +
                  (98 - (r[key] * 90) / max),
              )
              .join(" ")}
            stroke={j ? "#df7822" : "#00766c"}
            strokeDasharray={j ? "5 4" : undefined}
            strokeWidth="2.5"
            fill="none"
          />
        ))}
      </svg>
      <small>
        {rows.at(0)?.timestamp.slice(11)} — {rows.at(-1)?.timestamp.slice(11)}{" "}
        UTC
      </small>
    </div>
  );
}
function App() {
  const [c, set] = useState(initial),
    [result, show] = useState<Result>(),
    [status, update] = useState<Status>({ history: [] });
  const [notice, message] = useState(""),
    [error, fail] = useState(""),
    [heat, paint] = useState<number[]>([]);
  const config = useRef(c),
    save = useRef(false);
  config.current = c;
  useEffect(() => {
    let stopped = false,
      t = 0,
      current = 0,
      frame = 0,
      last = false,
      history: number[][] = [],
      timer: number,
      clip: Status["clip"];
    async function loop() {
      try {
        if (t % 10 === 0 || t === 1 || save.current) {
          const response = await fetch("/api/status");
          if (!response.ok) throw Error("History unavailable");
          const data: Status = await response.json();
          update(data);
          clip = data.clip;
        }
        const a = config.current;
        if (last !== a.replay) {
          history = [];
          frame = 0;
          last = a.replay;
        }
        const replay = a.replay && clip;
        const points: Point[] = range(a.people).map((i) => {
          const y = (i * 3.71 + t * 0.25 * (i % 2 ? 1 : -1)) % 12;
          return [
            0.22 + ((i * 1.23) % 2.5) + Math.sin(i + t * 0.09) * 0.13,
            (12 + y) % 12,
          ];
        });
        const submit = save.current && !a.auto;
        save.current = false;
        const response = await fetch("/api/step", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            lux: a.lux,
            temperature: a.temperature,
            humidity: a.humidity,
            manual: a.auto ? null : a.manual,
            blocked: a.blocked,
            sensors_ok: a.sensors_ok,
            points: replay ? [] : points,
            current,
            frame: replay ? Math.floor(frame) % replay.frames : null,
            sample: t % 10 === 0,
            save: submit,
          }),
        });
        if (!response.ok) throw Error("Prediction failed · " + response.status);
        const r: Result = await response.json();
        current = r.applied;
        show(r);
        fail("");
        if (r.saved)
          message("Correction saved · " + new Date().toLocaleTimeString());
        if (replay) frame += replay.fps * 0.4;
        history.push([
          ...new Set(
            r.points.map(
              ([x, y]) =>
                Math.min(5, Math.floor(x * 2)) * 24 +
                Math.min(23, Math.floor(y * 2)),
            ),
          ),
        ]);
        if (history.length > 25) history.shift();
        paint(
          range(144).map(
            (i) =>
              history.filter((row) => row.includes(i)).length / history.length,
          ),
        );
        t++;
      } catch (e) {
        fail(String(e));
        message("");
      }
      if (!stopped) timer = window.setTimeout(loop, 400);
    }
    loop();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);
  function slider(
    key: "temperature" | "humidity" | "people" | "lux" | "manual",
    label: string,
    min: number,
    max: number,
    unit: string,
    step = 1,
  ) {
    return (
      <label>
        {label}
        <b>
          {c[key].toLocaleString()}
          {unit}
        </b>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={c[key]}
          onChange={(e) => set({ ...c, [key]: +e.target.value })}
        />
      </label>
    );
  }
  const blocked = c.blocked || !c.sensors_ok;
  return (
    <>
      <header>
        <strong>◒ SHADY</strong> <span>Sidewalk lab</span>
        <small>● &nbsp; Simulation only</small>
      </header>
      <main>
        <article>
          <section>
            <div className="line">
              <h2>Canopy overview</h2>
              <em>{c.replay ? "Detection replay" : "Simulated pedestrians"}</em>
            </div>
            <MapView result={result} heat={heat} />
            <div className="legend">
              <span className="swatch canopy" /> Canopy &nbsp;{" "}
              <span className="swatch heat" /> Recent occupancy &nbsp; ●
              Pedestrian
            </div>
            <div className="metrics">
              {["RF prediction", "Applied", "People", "Width occupied"].map(
                (name, i) => (
                  <div key={name}>
                    {name}
                    <strong>
                      {
                        [
                          pct(result?.prediction),
                          pct(result?.applied),
                          result?.points.length ?? "—",
                          pct(result && 100 * result.occupancy),
                        ][i]
                      }
                    </strong>
                  </div>
                ),
              )}
            </div>
            <div role="status" className={blocked || error ? "warn" : "ok"}>
              {error ||
                (!result
                  ? "Connecting…"
                  : (blocked
                      ? "Extension locked"
                      : "Virtual interlocks clear") +
                    " · " +
                    result.action.toUpperCase() +
                    " · " +
                    (c.blocked
                      ? "Sweep occupied"
                      : !c.sensors_ok
                        ? "Sensor fault"
                        : result.reasons.join(", ")))}
            </div>
          </section>
          <section>
            <div className="line">
              <h2>Recent history</h2>
              <small>
                <span className="swatch canopy" /> Prediction &nbsp;{" "}
                <span className="swatch heat" /> Applied
              </small>
            </div>
            <div className="charts">
              <Chart rows={status.history} />
              <Chart rows={status.history} traffic />
            </div>
            {status.comparison && (
              <p>
                Synthetic test MAE after feedback &nbsp;{" "}
                {status.comparison.before.mae.toFixed(3)} →{" "}
                {status.comparison.after.mae.toFixed(3)} pp
              </p>
            )}
          </section>
        </article>
        <aside>
          <section>
            <h2>Controls</h2>
            <div className="tabs">
              {["AUTO", "MANUAL"].map((v, i) => (
                <button
                  key={v}
                  aria-pressed={c.auto === !i}
                  onClick={() => set({ ...c, auto: !i })}
                >
                  {v}
                </button>
              ))}
            </div>
            {!c.auto && (
              <>
                {slider("manual", "Override", 0, 100, "%")}
                <button
                  className="save"
                  onClick={() => {
                    save.current = true;
                    message("Saving…");
                  }}
                >
                  Save correction
                </button>
                <small>{notice}</small>
              </>
            )}
            <h4>Environment</h4>
            {slider("lux", "Sunlight", 0, 120000, " lx", 500)}
            {slider("temperature", "Temperature", -10, 45, " °C")}
            {slider("humidity", "Humidity", 0, 100, "%")}
            {status.clip?.frames ? (
              <label>
                <input
                  type="checkbox"
                  checked={c.replay}
                  onChange={() => set({ ...c, replay: !c.replay })}
                />{" "}
                Replay · {status.clip.origin} / {status.clip.calibration}
              </label>
            ) : null}
            {!c.replay && slider("people", "Pedestrians", 0, 30, "")}
            <h4>Virtual safety inputs</h4>
            <label>
              <input
                type="checkbox"
                checked={c.blocked}
                onChange={() => set({ ...c, blocked: !c.blocked })}
              />{" "}
              Presence in sweep
            </label>
            <label>
              <input
                type="checkbox"
                checked={!c.sensors_ok}
                onChange={() => set({ ...c, sensors_ok: !c.sensors_ok })}
              />{" "}
              Sensor fault
            </label>
            <p>
              Manual requests follow the same interlocks. Only saved corrections
              train the model.
            </p>
          </section>
        </aside>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
