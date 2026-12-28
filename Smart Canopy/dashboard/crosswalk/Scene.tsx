import { useLayoutEffect, useRef, useState } from "react";
export type Rect = [number, number, number, number];
export type Site = {
  scene: Rect;
  road: Rect;
  side_road: Rect;
  sidewalk: Rect;
  ramp: Rect;
  waiting: Rect;
  canopy: Rect;
  crosswalk: Rect;
  route: Rect;
  signal: [number, number];
  cell: number;
  red_s: number;
  walk_s: number;
  rate_pct_s: number;
  wind_lock_mps: number;
};
type Person = {
  x: number;
  y: number;
  id: number | null;
  state: string;
  dwell: number;
  speed: number | null;
  zone: string;
  trail: [number, number][];
};
export type Result = {
  people: Person[];
  extensions: number[];
  frames: [number | null, number, number, string][][];
  clearance_pause: boolean;
  paused: boolean;
  reset: boolean;
  prediction: number;
  applied: number;
  waiting: number;
  covered: number;
  coverage: number | null;
  uncovered: number[];
  heat: number[];
  heat_centres: Record<number, [number, number]>;
  cols: number;
  occupancy: number;
  mean_wait: number;
  max_wait: number;
  walk: boolean;
  countdown: number;
  seconds: number;
  source: string;
  safety: string;
  version: number;
  elapsed: number;
  movements: number;
  motion_start: number | null;
  motion_reason: string | null;
  travel: number;
  decision: "HOLD" | "EXTEND" | "RETRACT";
  reason: string;
  approved: number;
  hold_left: number;
  idle_s: number;
  smoothed: number;
  forecast: number;
  cycles: number;
  manual: number | null;
  wind: number;
  lux: number;
  rain: number;
};

export type Layers = {
  heat: boolean;
  tracking: boolean;
  ids: boolean;
  trails: boolean;
  bounds: boolean;
};
export const defaultLayers: Layers = {
  heat: false,
  tracking: true,
  ids: true,
  trails: false,
  bounds: false,
};
const range = (n: number) => Array.from({ length: n }, (_, i) => i);
export function Scene({
  s,
  r,
  layers,
}: {
  s: Site;
  r: Result;
  layers: Layers;
}) {
  const [sx, sy, sw, sh] = s.sidewalk;
  const [a, b, w, h] = s.canopy;
  const [x, y, cw, ch] = s.crosswalk;


  // Mirror site Y for a curb-facing view, without changing analytics coordinates.
  const Y = (val: number) => sy + sh - val;
  const box = ([left, top, width, height]: Rect) => ({
    x: left,
    y: Y(top + height),
    width,
    height,
  });

  // Leave a visible heat border around the 0.305 m marker.
  const tile = Math.max(s.cell, 0.40);
  const roadDepth = Math.min(s.road[3], sh * 0.39);

  const stripeCount = Math.max(4, Math.round(ch / 0.46));
  return (
    <>
      <svg
        className="scene"
        viewBox={[sx, 0, sw, sh + roadDepth].join(" ")}
        role="img"
        aria-label="Curb-facing top view of the waiting area, canopy, clear sidewalk route, curb ramp and near edge of the crossing"
      >
        <defs>
          <clipPath id="wait">
            <rect {...box(s.waiting)} />
          </clipPath>
        </defs>
        <rect {...box(s.road)} fill="#64748b" />
        <rect {...box(s.sidewalk)} fill="#e2e8f0" />
        <path
          d={"M" + sx + " " + sh + "h" + sw}
          stroke="#94a3b8"
          strokeWidth=".075"
        />
        <path
          d={
            "M" +
            sx +
            " " +
            (sh + roadDepth * 0.6) +
            "H" +
            (x - 0.2) +
            " M" +
            (x + cw + 0.2) +
            " " +
            (sh + roadDepth * 0.6) +
            "H" +
            (sx + sw)
          }
          stroke="#cbd5e1"
          strokeWidth=".055"
          strokeDasharray=".46 .25"
        />
        {range(stripeCount).map((i) => (
          <rect
            key={i}
            x={x + 0.04}
            y={Y(y + ch) + ((i + 0.22) * ch) / stripeCount}
            width={cw - 0.08}
            height={(ch * 0.53) / stripeCount}
            fill="#f8fafc"
          />
        ))}
        <rect
          {...box(s.ramp)}
          fill="#cbd5e1"
          stroke="#9badc3"
          strokeWidth=".023"
        />
        <text x={sx + 0.43} y={0.46} className="map-label" fill="#64748b">
          SIDEWALK
        </text>
        <text x={sx + 0.43} y={sh + 0.61} className="map-label" fill="#f1f5f9">
          ROAD
        </text>
        <rect
          {...box(s.waiting)}
          fill="#d6e0ed"
          stroke="#899eb8"
          strokeWidth=".026"
          strokeDasharray=".13 .09"
        />
        {layers.bounds && (
          <>
            {[s.route, s.canopy, s.ramp, s.crosswalk].map((z, i) => (
              <rect
                key={i}
                {...box(z)}
                fill="none"
                stroke="#334155"
                strokeWidth=".025"
                strokeDasharray=".08 .06"
              />
            ))}
            <text
              x={sx + 0.3}
              y={Y(s.route[1]) - 0.16}
              fontSize=".17"
              fill="#475569"
            >
              Through route
            </text>
          </>
        )}
        {layers.heat && (
          <g clipPath="url(#wait)">
            {r.heat.map(
              (val, i) =>
                val > 0 && (
                  <rect
                    key={i}
                    x={r.heat_centres[i][0] - tile / 2}
                    y={Y(r.heat_centres[i][1]) - tile / 2}
                    width={tile}
                    height={tile}
                    fill="#1e3a8a"
                    opacity={0.1 + 0.8 * Math.sqrt(val)}
                  />
                ),
            )}
          </g>
        )}
        <path
          d={"M" + (a - 0.09) + " " + Y(b + h) + "h" + (w + 0.18)}
          stroke="#334155"
          strokeWidth=".125"
          strokeLinecap="round"
        />
        <text
          x={a + w / 2}
          y={Y(b + h) - 0.30}
          fontSize=".235"
          fontWeight="600"
          fill="#1e40af"
          textAnchor="middle"
        >
          {w} × {h} m shelter
        </text>
        {layers.trails &&
          r.people.map((p, i) => (
            <polyline
              key={i}
              fill="none"
              points={p.trail
                .map(([xx, yy]) => [xx, Y(yy)].join(","))
                .join(" ")}
              stroke={p.state === "waiting" ? "#2563eb" : "#64748b"}
              opacity=".64"
              strokeWidth=".035"
            />
          ))}
        <Walkers sidewalk={s.sidewalk} canopy={s.canopy} r={r} Y={Y} layers={layers} />
      </svg>
      <div className="legend">
        <span>
          <i />
          Waiting
        </span>
        <span>
          <i />
          Passing / moving
        </span>
        <span>
          <i />
          Canopy
        </span>
        <span>
          <i />
          Waiting zone
        </span>
      </div>
    </>
  );
}

type Marker = Pick<Person, "id" | "x" | "y" | "state"> & { dwell?: number };
type Sample = { at: number; extension: number; people: Marker[] };

// Keep a short reserve for network jitter. Only the marker group redraws
// at display refresh rate. Never project a track beyond its last sample.
function Walkers({
  sidewalk: [left, , width],
  canopy: [a, b, w, h],
  r,
  Y,
  layers,
}: {
  r: Result;
  canopy: Rect;
  sidewalk: Rect;
  Y: (v: number) => number;
  layers: Layers;
}) {
  const [extension, setExtension] = useState(r.applied);
  const [people, draw] = useState<Marker[]>(r.people);
  const queue = useRef<Sample[]>([]);
  const previous = useRef<Result | null>(null);
  useLayoutEffect(() => {
    const now = performance.now();
    const q = queue.current;
    const old = previous.current;
    previous.current = r;
    const end = q[q.length - 1];
    if (
      !old ||
      !end ||
      r.reset ||
      r.paused ||
      old.paused ||
      r.source !== old.source ||
      r.seconds <= old.seconds ||
      now - end.at > 250 ||
      matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      queue.current = [{ at: now, extension: r.applied, people: r.people }];
      setExtension(r.applied);
      draw(r.people);
      return;
    }
    // Correct slow drift without snapping to every response's arrival time.
    const start = Math.max(now, end.at);
    const duration = Math.max(
      215,
      Math.min(320, 250 + (now + 115 - start) * 0.3),
    );
    end.at = start;
    const frames = r.frames ?? [];
    frames.forEach((frame, i) =>
      q.push({
        at: start + (duration * (i + 1)) / (frames.length + 1),
        extension: r.extensions[i],
        people: frame.map(([id, x, y, state]) => ({ id, x, y, state })),
      }),
    );
    q.push({ at: start + duration, extension: r.applied, people: r.people });
    let id: number;
    function animate(t: number) {
      while (q.length > 1 && q[1].at <= t) q.shift();
      const [a, b] = q;
      if (!b) {
        setExtension(a.extension);
        draw(a.people);
        return;
      }
      const fraction = Math.max(0, (t - a.at) / (b.at - a.at));
      setExtension(a.extension + fraction * (b.extension - a.extension));
      const next = new Map(b.people.map((p) => [p.id, p]));
      // Blend new simulated tracks in from beyond the clipped SVG edge.
      const markers = [...a.people];
      if (r.source === "simulated") {
        const present = new Set(markers.map(p => p.id));
        for (const p of b.people) {
          if (present.has(p.id)) continue;
          if (p.x <= left + 0.42) markers.push({...p, x: left - 0.16});
          else if (p.x >= left + width - 0.42)
            markers.push({...p, x: left + width + 0.16});
        }
      }
      draw(
        markers.map((p) => {
          const target = p.id == null ? undefined : next.get(p.id);
          if (!target) return p;
          return {
            ...p,
            x: p.x + fraction * (target.x - p.x),
            y: p.y + fraction * (target.y - p.y),
          };
        }),
      );
      id = requestAnimationFrame(animate);
    }
    id = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(id);
  }, [r]);
  return (
    <>
        <g transform={"translate(" + a + " " + Y(b + h) + ")"}>
          <rect
            width={w}
            height={h}
            fill="#60a5fa"
            fillOpacity=".44"
            stroke="#2563eb"
            strokeWidth=".032"
            className="canopy-sheet"
            style={{ transform: "scaleY(" + extension / 100 + ")" }}
          />
          <g
            className="canopy-edge"
            style={{ transform: "translateY(" + extension * h / 100 + "px)" }}
          >
            <path d={"M0 0h" + w} stroke="#1d4ed8" strokeWidth=".064" />
            {extension > 0 && (
              <path d={"M" + (w + 0.12) + " 0h.22l-.11 .12Z"} fill="#1d4ed8" />
            )}
          </g>
          <path
            className="canopy-sheet"
            d={"M" + (w + 0.23) + " 0v" + h}
            stroke="#1d4ed8"
            strokeWidth=".027"
            style={{ transform: "scaleY(" + extension / 100 + ")" }}
          />
        </g>
      {layers.tracking && !layers.trails && r.people.map(p => {
        if (p.id == null || p.state === "waiting") return null;
        const marker = people.find(m => m.id === p.id);
        if (!marker) return null;
        // End the trail at the displayed marker, never ahead of it.
        const points = p.trail.slice(-5, -1);
        while (points.length > 1) {
          const [x, y] = points[points.length - 1];
          const [prevX, prevY] = points[points.length - 2];
          if ((marker.x - x) * (x - prevX) + (marker.y - y) * (y - prevY) >= 0) break;
          points.pop();
        }
        points.push([marker.x, marker.y]);
        return <g key={p.id} stroke="#087f8c" strokeLinecap="round">
          {points.slice(1).map(([x, y], i) => (
            <line key={i} x1={points[i][0]} y1={Y(points[i][1])}
              x2={x} y2={Y(y)} strokeWidth=".042" opacity={(i + 1) * .18} />
          ))}
        </g>;
      })}
      {[...people]
        .sort(
          (a, b) =>
            Number(a.state === "waiting") - Number(b.state === "waiting"),
        )
        .map((p, i) => {
          const waiting = p.state === "waiting";
          return (
            <g
              key={p.id ?? "anon" + i}
              className="pedestrian"
              style={{
                transform: "translate(" + p.x + "px," + Y(p.y) + "px)",
              }}
            >
              <title>{`${p.id ?? "Unknown"} · ${p.state}${p.dwell == null ? "" : " · " + p.dwell.toFixed(1) + " s"}`}</title>
              {layers.tracking && p.id != null && (
                <circle r=".192" fill="none" stroke={waiting ? "#2563eb" : "#087f8c"}
                  strokeWidth=".021" strokeDasharray=".21 .092" strokeLinecap="round"
                  transform="rotate(14)" />
              )}
              <circle r=".15" fill={waiting ? "#1d4ed8" : "#334155"}
                stroke="white" strokeWidth=".018" />
              {layers.ids && p.id != null && (
                <text textAnchor="middle" y=".051" fill="white" fontWeight="700"
                  fontSize={String(p.id).length > 2 ? ".115" : ".15"}>
                  {p.id}
                </text>
              )}
            </g>
          );
        })}
    </>
  );
}
