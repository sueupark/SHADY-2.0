import { Vision } from "./Vision";
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Chart } from "./Chart";
import { Scene, Site, Result, Layers, defaultLayers } from "./Scene";
import "./style.css";

type Score = {
  mae: number;
  rmse: number;
  r2: number;
  coverage_pct: number;
  unnecessary_pct: number;
};
type Change = { before: Score; after: Score };
type Energy = {
  coverage_pct: number;
  mean_coverage_pct: number;
  movements: number;
  travel_m: number;
  travel_pp: number;
  unnecessary_s: number;
  estimated_wh: number;
};
type Tuning = {
  vacancy_s: number;
  hold_s: number;
  idle_s: number;
  deadband: number;
  reverse_margin: number;
  confirm_s: number;
  rain_s: number;
  movement_penalty: number;
  smoothing_s: number;
  memory_cycles: number;
};
type Status = {
  site: Site;
  tuning: Tuning;
  public_demo: boolean;
  hardware: { outputs: string; position: number | null; connected: boolean };
  energy: {
    overall: Record<string, Energy>;
    scenarios: Record<string, Record<string, Energy>>;
    power_w: number;
    start_j: number;
    cycles: number;
    cycle_s: number;
  } | null;
  history: Parameters<typeof Chart>[0]["rows"];
  model: { results: Record<string, Score>; test: number };
  behavior: {
    f1: number;
    precision: number;
    recall: number;
    count_mae: number;
  };
  comparison: Change | null;
  demo: Change;
  replay: boolean;
};
const defaults = {
  lux: 87500,
  temperature: 31,
  humidity: 57,
  rain: 0,
  wind: 3,
  arrivals: 12,
  rush: false,
  vary_arrivals: true,
  red: 24,
  manual: 65,
  auto: true,
  fault: false,
  blocked: false,
  replay: false,
  empty: false,
  paused: false,
  steps: 1,
  walk_s: 14,
  tuning: undefined as Tuning | undefined,
};
const cases: Record<string, Partial<typeof defaults>> = {
  Sunny: {},
  Rain: { lux: 14000, rain: 14, humidity: 91 },
  "Rush hour": { arrivals: 16, red: 36, rush: true },
  "Passing only": { arrivals: 0 },
  Empty: { empty: true },
  "High wind": { wind: 20 },
  Override: { auto: false, manual: 90 },
  Crossing: { red: 10 },
};
const pct = (n: number | null) => (n == null ? "N/A" : n.toFixed(1) + "%");
function App() {
  const params = new URLSearchParams(location.search);
  const start = params.get("case") || "Sunny";
  const [detecting, setDetecting] = useState(false);
  const [c, set] = useState({ ...defaults, ...cases[start] }),
    [r, render] = useState<Result>(),
    [status, update] = useState<Status>();
  const tabs = [
    "Overview",
    "Perception",
    "Intelligence & analytics",
    "System controls",
  ];
  const [tab, view] = useState(
    Math.max(
      0,
      ["overview", "perception", "analytics", "controls"].indexOf(
        location.hash.substring(1),
      ),
    ),
  );
  const [layers, show] = useState<Layers>(defaultLayers),
    [scenario, pick] = useState("Overall"),
    [error, fail] = useState(""),
    [note, say] = useState(""),
    [selected, select] = useState(start);
  const config = useRef(c),
    save = useRef(false),
    reset = useRef(false),
    blend = useRef(0);
  config.current = detecting ? { ...c, paused: true } : c;
  useEffect(() => {
    let stopped = false,
      timer: number,
      t = 0,
      publicDemo = false,
      session = crypto.randomUUID(),
      last = "";
    const weather = { ...config.current };
    const getStatus = () => fetch("/api/status", {
      headers: { "X-Shady-Session": session }, cache: "no-store"
    });
    async function loop() {
      if (document.hidden) {
        timer = window.setTimeout(loop, 1000);
        return;
      }
      const started = performance.now();
      try {
        if (t > 0 && (t % 12 === 0 || save.current)) {
          // History and analytics should never block the next motion sample.
          void getStatus()
            .then(async response => {
              if (!response.ok) return;
              const data: Status = await response.json();
              if (!stopped) update(data);
            })
            .catch(() => { /* Keep the last snapshot until the next refresh. */ });
        }
        if (!t) {
          const response = await getStatus();
          if (!response.ok) throw Error("Status unavailable");
          const data: Status = await response.json();
          publicDemo = data.public_demo;
          if (!t) {
            config.current = {
              ...config.current,
              red: cases[start]?.red ?? data.site.red_s,
              walk_s: data.site.walk_s,
              tuning: data.tuning,
            };
            set(config.current);
          }
          update(data);
        }
        const { auto, manual, ...a } = config.current;
        const submit = save.current && !auto;
        save.current = false;
        const change = reset.current;
        // Public resets retain the tab’s temporary feedback.
        if (change && !publicDemo) session = crypto.randomUUID();
        reset.current = false;
        if (change || a.paused) blend.current = 0;
        for (const key of ["lux", "rain", "humidity", "temperature"] as const) {
          if (blend.current > 1)
            a[key] = +(weather[key] + (a[key] - weather[key]) / blend.current).toFixed(2);
          weather[key] = a[key];
        }
        if (blend.current) blend.current--;
        const body = JSON.stringify({
          ...a,
          session,
          manual: auto ? null : manual,
          save: submit,
          reset: change,
        });
        if (!a.paused || body !== last) {
          const response = await fetch("/api/step", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body,
          });
          if (response.status === 503) throw Error("Demo busy. Retrying shortly.");
          if (!response.ok) throw Error("Simulation error " + response.status);
          const result: Result = await response.json();
          last = body;
          render(result);
          if (submit)
            say("Correction saved at " + new Date().toLocaleTimeString());
        }
        fail("");
        t++;
      } catch (e) {
        fail(String(e));
        if (!stopped) timer = window.setTimeout(loop, 3000);
        say("");
        return;
      }
      if (!stopped)
        timer = window.setTimeout(
          loop,
          Math.max(12, 250 - (performance.now() - started)),
        );
    }
    loop();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);
  function preset(key: string) {
    select(key);
    blend.current = 5;
    const keepFlow = ["Sunny", "Rain", "Override", "High wind"].includes(key)
      && !c.empty && c.arrivals > 0;
    set({
      ...c,
      ...defaults,
      red: status?.site.red_s ?? 24,
      walk_s: c.walk_s,
      tuning: c.tuning,
      steps: c.steps,
      vary_arrivals: c.vary_arrivals,
      paused: c.paused,
      ...(keepFlow ? { arrivals: c.arrivals, red: c.red } : {}),
      ...(key === "Override" ? { lux: c.lux, rain: c.rain, humidity: c.humidity, temperature: c.temperature } : {}),
      blocked: c.blocked,
      fault: c.fault,
      ...cases[key],
    });
    say("");
  }
  if (!r || !status || !c.tuning)
    return (
      <main role="status">{error || "Connecting to the simulation…"}</main>
    );
  const { site, energy, hardware } = status,
    tuning = c.tuning;
  const showVision = tab === 1;
  const change = status.comparison || status.demo;
  const comparison =
    energy &&
    (scenario === "Overall" ? energy.overall : energy.scenarios[scenario]);
  const time = (seconds: number) =>
    [Math.floor(seconds / 60), Math.floor(seconds % 60)]
      .map((n) => String(n).padStart(2, "0"))
      .join(":");
  const alarm = r.safety !== "Clear" && !r.clearance_pause;
  const go = (i: number) => {
    view(i);
    history.replaceState(
      null,
      "",
      "#" + ["overview", "perception", "analytics", "controls"][i],
    );
    window.scrollTo(0, 0);
  };
  function field(
    label: string,
    value: number,
    onChange: (n: number) => void,
    min: number,
    max: number,
    unit: string,
    step = 1,
  ) {
    return (
      <label className="field">
        <span>
          {label}
          <b>
            {value.toLocaleString("en-US")}
            {unit}
          </b>
        </span>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(+e.target.value)}
        />
      </label>
    );
  }
  function slider(
    k:
      | "lux"
      | "rain"
      | "wind"
      | "temperature"
      | "humidity"
      | "manual"
      | "red"
      | "arrivals"
      | "walk_s",
    label: string,
    max: number,
    unit: string,
    min = 0,
    step = 1,
  ) {
    return field(
      label,
      c[k],
      (n) => {
        set({ ...c, [k]: n });
        select("Custom");
      },
      min,
      max,
      unit,
      step,
    );
  }
  function tune(
    k: keyof Tuning,
    label: string,
    max: number,
    unit: string,
    min = 0,
    step = 1,
  ) {
    return field(
      label,
      tuning[k],
      (n) => set({ ...c, tuning: { ...tuning, [k]: n } }),
      min,
      max,
      unit,
      step,
    );
  }
  const overlay = (
    <div className="toggles">
      {(Object.keys(layers) as (keyof Layers)[]).map((k) => (
        <label key={k}>
          <input
            type="checkbox"
            checked={layers[k]}
            onChange={() => show({ ...layers, [k]: !layers[k] })}
          />
          {
            {
              heat: "Heatmap",
              tracking: "Track markers",
              ids: "Track IDs",
              trails: "Trajectories",
              bounds: "Boundaries",
            }[k]
          }
        </label>
      ))}
    </div>
  );
  const spatial = (
    <section>
      <div className="row">
        <h2>Spatial overview</h2>
        <small>Top view · curb side</small>
      </div>
      <Scene s={site} r={r} layers={layers} />
      {tab === 1 ? (
        overlay
      ) : (
        <details>
          <summary>Map overlays</summary>
          {overlay}
        </details>
      )}
    </section>
  );
  const card = (title: string, val: string | number, caption: string) => (
    <section className="metric">
      <small>{title}</small>
      <strong>{val}</strong>
      <span>{caption}</span>
    </section>
  );
  const item = (name: string, v: string | number) => (
    <div className="pair">
      <span>{name}</span>
      <b>{v}</b>
    </div>
  );
  const decision = (
    <section className="decision">
      <div className="row">
        <h2>Controller</h2>
        <small>{r.manual == null ? "AUTO" : "MANUAL"}</small>
      </div>
      <div className={alarm ? "decisionLine warn" : "decisionLine"}>
        <strong>{r.decision}</strong>
        <span>{r.reason}</span>
      </div>
      {item("ML target", pct(r.prediction))}
      {item("Approved target", pct(r.approved))}
      {item("Simulated extension", pct(r.applied))}
      <div className="progress">
        <div style={{ width: r.applied + "%" }} />
      </div>
      <div className="divider" />
      <div className="motion-log">
        {r.motion_start != null && (
          <>
            {item(
              "Last movement",
              pct(r.motion_start) + " → " + pct(r.applied),
            )}
            <small>{r.motion_reason}</small>
          </>
        )}
      </div>
      {item("Closing hold", time(r.hold_left))}
      {item("Inactive", time(r.idle_s))}
      {item("Movement starts", r.movements)}
    </section>
  );
  const toolbar = (
    <>
      <div className={showVision ? "categoryHeading" : "toolbar"}>
        {showVision ? (
          <div>
            <h2>Pedestrian Simulation</h2>
            <p>Runs independently of video analysis.</p>
          </div>
        ) : <h1>{tabs[tab]}</h1>}
        <div className="tools">
          <select
            aria-label="Scenario"
            value={selected}
            onChange={(e) => preset(e.target.value)}
          >
            {selected === "Custom" && <option>Custom</option>}
            {Object.keys(cases).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <select
            aria-label="Simulation speed"
            value={c.steps}
            onChange={(e) => set({ ...c, steps: +e.target.value })}
          >
            {[1, 4, 12, 40].map((k) => (
              <option key={k} value={k}>
                {k}×
              </option>
            ))}
          </select>
          <button disabled={detecting} onClick={() => set({ ...c, paused: !c.paused })}>
            {detecting ? "Paused" : c.paused ? "Resume" : "Pause"}
          </button>
          <button disabled={detecting}
            onClick={() => {
              reset.current = true;
              say("");
            }}
          >
            Reset
          </button>
        </div>
      </div>
      {error && (
        <p role="alert" className="alert">
          {error} · Displaying the last sample
        </p>
      )}
      {alarm && (
        <p className="alert" role="status">
          {r.safety} · Extension inhibited
        </p>
      )}
    </>
  );
  const SimulationGroup = showVision ? "section" : "div";
  return (
    <>
      <header>
        <div className="wrap">
          <div className="brand">
            <svg width="31" height="31" viewBox="0 0 32 32" aria-hidden="true">
              <path
                fill="#2563EB"
                d="M1 8L9 2H31L23 8ZM1 17L9 11H31L23 17ZM1 26L9 20H31L23 26Z"
              />
            </svg>
            SHADY <span>2.0</span>
          </div>
          <span className="subtitle">Crosswalk shelter</span>
          <span className="sim">Simulation</span>
          <span className="clock">{time(r.elapsed)}</span>
        </div>
      </header>
      <nav>
        <div className="wrap">
          {tabs.map((v, i) => (
            <button
              key={v}
              aria-current={i === tab ? "page" : undefined}
              onClick={() => go(i)}
            >
              {v}
            </button>
          ))}
        </div>
      </nav>
      <main className="wrap">
        {showVision && <>
          <div className="toolbar"><h1>{tabs[tab]}</h1></div>
          <Vision hosted={status.public_demo} onBusy={setDetecting} />
        </>}
        {!showVision && toolbar}
        {tab === 0 && (
          <>
            <div className="metrics">
              {card(
                "Simulated extension",
                pct(r.applied),
                ((r.applied * site.canopy[3]) / 100).toFixed(2) +
                  " m projection",
              )}
              {card(
                "Waiting pedestrians",
                r.waiting,
                "Mean wait " + r.mean_wait.toFixed(1) + " s",
              )}
              {card(
                "Waiting coverage",
                pct(r.coverage),
                r.waiting
                  ? r.covered + " of " + r.waiting + " under shelter"
                  : "No waiting pedestrians",
              )}
              {card(
                "Movement decision",
                r.decision,
                "Approved " + pct(r.approved),
              )}
            </div>
            <div className="split">
              <article>{spatial}</article>
              <aside>
                {decision}
                <section>
                  <h2>Conditions</h2>
                  {item(
                    "Pedestrian signal",
                    (r.walk ? "Walk" : "Wait") + " · " + r.countdown + " s",
                  )}
                  {item("Sunlight", r.lux.toLocaleString("en-US") + " lx")}
                  {item("Rain / wind", r.rain + " mm/h · " + r.wind + " m/s")}
                  {item("Safety", r.safety)}
                </section>
              </aside>
            </div>
          </>
        )}
        {tab === 1 && (
          <SimulationGroup className={showVision ? "perceptionCategory simulationGroup" : undefined}>
            {showVision && toolbar}
            <div className="split">
              <article>{spatial}</article>
              <aside>
                <section>
                  <h2>Waiting zone</h2>
                  {item("Data source", r.source)}
                  {item("Waiting", r.waiting)}
                  {item("Occupied cells", pct(100 * r.occupancy))}
                  {item("Longest wait", r.max_wait.toFixed(1) + " s")}
                  {item("Uncovered IDs", r.uncovered.join(", ") || "None")}
                  <p>
                    Heatmap shows the fraction of occupied frames over the
                    latest 10 simulated seconds.
                  </p>
                </section>
                <section>
                  <h2>Classification Performance</h2>
                  {item("Precision", pct(status.behavior.precision * 100))}
                  {item("Recall", pct(status.behavior.recall * 100))}
                  {item("F1", status.behavior.f1.toFixed(3))}
                  <p>Simulated trajectories with known identities.</p>
                </section>
              </aside>
            </div>
            <section>
              <h2>Pedestrian tracks</h2>
              <div className="table">
                <table>
                  <thead>
                    <tr>
                      {[
                        "ID",
                        "Behavior",
                        "Zone",
                        "Speed (m/s)",
                        "Dwell (s)",
                        "Coverage",
                      ].map((k) => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {r.people.map((p, i) => (
                      <tr key={i}>
                        <td>{p.id ?? "—"}</td>
                        <td>{p.state}</td>
                        <td>{p.zone}</td>
                        <td>{p.speed?.toFixed(2) ?? "—"}</td>
                        <td>{p.dwell.toFixed(1)}</td>
                        <td>
                          {p.state === "waiting"
                            ? r.uncovered.includes(p.id!)
                              ? "Outside"
                              : "Covered"
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!r.people.length && <p>No current tracks</p>}
            </section>
          </SimulationGroup>
        )}
        {tab === 2 && (
          <>
            <div className="metrics">
              {card("ML target", pct(r.prediction), "Random Forest")}
              {card(
                "Smoothed demand",
                pct(r.smoothed),
                tuning.smoothing_s + " s time constant",
              )}
              {card(
                "Cycle forecast",
                pct(r.forecast),
                Math.min(r.cycles, tuning.memory_cycles) + " prior cycles",
              )}
              {card(
                "Simulated travel",
                ((r.travel * site.canopy[3]) / 100).toFixed(2) + " m",
                r.movements +
                  (r.movements === 1 ? " movement start" : " movement starts"),
              )}
            </div>
            <section>
              <div className="row">
                <h2>Control strategies</h2>
                {energy && (
                  <select
                    aria-label="Comparison scenario"
                    value={scenario}
                    onChange={(e) => pick(e.target.value)}
                  >
                    {["Overall", ...Object.keys(energy.scenarios)].map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                )}
              </div>
              {energy && comparison ? (
                <>
                  <p>
                    Reference experiment ·{" "}
                    {energy.cycles *
                      (scenario === "Overall"
                        ? Object.keys(energy.scenarios).length
                        : 1)}{" "}
                    simulated cycles · {energy.cycle_s} s per cycle
                  </p>
                  <div className="table">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Strategy",
                            "Covered time",
                            "Mean coverage",
                            "Starts",
                            "Travel",
                            "Unneeded",
                            "Est. energy",
                          ].map((k) => (
                            <th key={k}>{k}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(comparison).map(([k, m]) => (
                          <tr key={k}>
                            <td>{k}</td>
                            <td>{pct(m.coverage_pct)}</td>
                            <td>{pct(m.mean_coverage_pct)}</td>
                            <td>{m.movements}</td>
                            <td>{m.travel_m.toFixed(1)} m</td>
                            <td>{(m.unnecessary_s / 60).toFixed(1)} min</td>
                            <td>{m.estimated_wh.toFixed(3)} Wh</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p>
                    Covered time weights each waiting person equally per second.
                    Mean coverage weights each occupied frame equally. Estimated
                    drive energy assumes {energy.power_w} W in motion and{" "}
                    {energy.start_j} J per start. No physical power was
                    measured.
                  </p>
                </>
              ) : (
                <p>Run the energy experiment to populate this comparison.</p>
              )}
            </section>
            <section>
              <div className="row">
                <h2>History</h2>
                <small>Slate · ML target &nbsp; Blue · extension</small>
              </div>
              {status.history.length ? (
                <div className="columns charts">
                  <Chart rows={status.history} />
                  <Chart rows={status.history} traffic />
                </div>
              ) : (
                <p>No samples yet</p>
              )}
            </section>
            <section>
              <h2>Model evaluation</h2>
              <p>
                Initial models · {status.model.test.toLocaleString()} synthetic
                test rows
              </p>
              <div className="table">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Estimator",
                        "MAE (pp)",
                        "RMSE (pp)",
                        "R²",
                        "Coverage when needed",
                        "Unnecessary deployment",
                      ].map((k) => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(status.model.results).map(([k, v]) => (
                      <tr key={k}>
                        <td>{k}</td>
                        <td>{v.mae.toFixed(2)}</td>
                        <td>{v.rmse.toFixed(2)}</td>
                        <td>{v.r2.toFixed(3)}</td>
                        <td>{pct(v.coverage_pct)}</td>
                        <td>{pct(v.unnecessary_pct)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section>
              <h2>Human-on-the-Loop results</h2>
              <p>
                {status.comparison
                  ? "Latest saved feedback"
                  : "Synthetic feedback demonstration"}{" "}
                · Same held-out test groups · Active model{" "}
                {r.version || "initial"}
              </p>
              <div className="table">
                <table>
                  <thead>
                    <tr>
                      <th>Retraining</th>
                      <th>MAE (pp)</th>
                      <th>RMSE (pp)</th>
                      <th>R²</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(change).map(([key, z]) => (
                      <tr key={key}>
                        <td>{key}</td>
                        <td>{z.mae.toFixed(3)}</td>
                        <td>{z.rmse.toFixed(3)}</td>
                        <td>{z.r2.toFixed(3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
        {tab === 3 && (
          <div className="columns">
            <article>
              <section>
                <h2>Operation</h2>
                {status.public_demo && <p>Public simulation · Hardware disabled. History and retraining are temporary and limited to this tab.</p>}
                <div className="modes">
                  {["AUTO", "MANUAL"].map((k, i) => (
                    <button
                      key={k}
                      aria-pressed={c.auto === !i}
                      onClick={() => {
                        set({ ...c, auto: !i });
                        say("");
                      }}
                    >
                      {k}
                    </button>
                  ))}
                </div>
                {!c.auto && (
                  <>
                    {slider("manual", "Manual target", 100, "%")}
                    <button
                      className="primary"
                      disabled={c.paused}
                      onClick={() => {
                        save.current = true;
                        say("Saving…");
                      }}
                    >
                      Save correction
                    </button>
                    <p role="status">
                      {c.paused
                        ? "Resume before saving feedback."
                        : note ||
                          "Only saved corrections are used for retraining."}
                    </p>
                  </>
                )}
                {item(
                  "ML target / approved",
                  pct(r.prediction) + " / " + pct(r.approved),
                )}
                {item("Simulation", r.decision + " · " + pct(r.applied))}
                <p>{r.reason}</p>
              </section>
              <section>
                <h2>Weather simulation</h2>
                {slider("lux", "Sunlight", 120000, " lx", 0, 500)}
                {slider("temperature", "Temperature", 43, " °C", -5)}
                {slider("humidity", "Humidity", 100, "%")}
                {slider("rain", "Rain", 25, " mm/h", 0, 0.5)}
                {slider("wind", "Wind", 30, " m/s", 0, 0.5)}
              </section>
              <section>
                <h2>Traffic and tracking</h2>
                {status.replay && (
                  <label>
                    <input
                      type="checkbox"
                      checked={c.replay}
                      onChange={() => set({ ...c, replay: !c.replay })}
                    />{" "}
                    Replay registered tracks
                  </label>
                )}
                {!c.replay && (
                  <>
                    <label>
                      <input
                        type="checkbox"
                        checked={c.empty}
                        onChange={() => set({ ...c, empty: !c.empty })}
                      />{" "}
                      Stop new arrivals
                    </label>
                    {!c.empty && (
                      <>
                        <label>
                          <input type="checkbox" checked={c.vary_arrivals}
                            onChange={() => set({ ...c, vary_arrivals: !c.vary_arrivals })} />{" "}
                          Vary arrivals each cycle
                        </label>
                        {slider("arrivals", c.vary_arrivals ? "Maximum arrivals" : "Arrivals per cycle", 16, "")}
                      </>
                    )}
                  </>
                )}
                {slider("red", "Wait phase", 90, " s", 10)}
                {slider("walk_s", "Walk phase", 90, " s", 6)}
              </section>
            </article>
            <aside>
              <section>
                <div className="row">
                  <h2>Energy-aware policy</h2>
                  <button onClick={() => set({ ...c, tuning: status.tuning })}>
                    Defaults
                  </button>
                </div>
                {tune("vacancy_s", "Queue gap", 300, " s", 0, 5)}
                {tune("hold_s", "Minimum hold", 3600, " s", 0, 30)}
                {tune("idle_s", "Inactivity timeout", 7200, " s", 0, 30)}
                {tune("deadband", "Extension deadband", 100, " pp")}
                {tune("reverse_margin", "Reversal margin", 50, " pp")}
                {tune("smoothing_s", "Smoothing time", 300, " s", 1)}
                {tune("memory_cycles", "Forecast history", 20, " cycles", 1)}
                {tune("movement_penalty", "Movement penalty", 5, "", 0, 0.01)}
                <p>
                  Manual requests bypass AUTO timing. Safety overrides both
                  modes. Empty stops new arrivals. People already here finish their trips. AUTO bridges gaps for the
                  longer of Queue gap and WALK plus 8 s. Set Queue gap to zero
                  for immediate closing.
                </p>
              </section>
              <section>
                <h2>Virtual safety</h2>
                <div className="toggles">
                  {(["blocked", "fault"] as const).map((k) => (
                    <label key={k}>
                      <input
                        type="checkbox"
                        checked={c[k]}
                        onChange={() => set({ ...c, [k]: !c[k] })}
                      />
                      {k === "blocked" ? "Sweep occupied" : "Sensor fault"}
                    </label>
                  ))}
                </div>
                <p>
                  Both directions pause for collision risks. Closing waits for everyone beneath the sheet to leave.
                  Simulated overhead clearance only.
                </p>
                {item("Full stroke", (100 / site.rate_pct_s).toFixed(1) + " s simulated")}
                {item("Wind lock", site.wind_lock_mps + " m/s")}
                {item("Status", r.safety)}
              </section>
              <section>
                <h2>Hardware</h2>
                {item("Motor outputs", hardware.outputs)}
                {item("Physical position", hardware.position ?? "Unknown")}
                <p>
                  The simulation has no connection to the ESP32 bench. Physical
                  commissioning remains pending.
                </p>
              </section>
            </aside>
          </div>
        )}
        <footer>
          SHADY 2.0 &nbsp; / &nbsp; {r.source} · Geometric coverage · Physical
          actuator position unknown
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
