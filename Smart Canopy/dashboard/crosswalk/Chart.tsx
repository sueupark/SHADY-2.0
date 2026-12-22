type EventRow = {
  timestamp: string;
  predicted: number;
  applied: number;
  people: number;
  corrected: number | null;
};
export function Chart({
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
      <h4>{traffic ? "Waiting pedestrians" : "Deployment (%)"}</h4>
      <svg viewBox="0 0 360 110">
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <text x="0" y={12 + 90 * v} fontSize="11" fill="#64748b">
              {Math.round(max * (1 - v))}
            </text>
            <path d={"M30 " + (8 + 90 * v) + "h325"} stroke="#e2e8f0" />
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
            stroke={j ? "#2563eb" : "#64748b"}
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
