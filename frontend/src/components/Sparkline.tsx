interface Props {
  values: number[];
  color: string;
}

/** Tendencia de las últimas lecturas: línea gris y punto del color de la ciudad en la lectura actual. */
export function Sparkline({ values, color }: Props) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = values.map((value, index) => {
    const x = (index / (values.length - 1)) * 100;
    const y = 4 + (1 - (value - min) / span) * 20;
    return [x, y] as const;
  });
  const last = points[points.length - 1];
  return (
    <div style={{ position: "relative", height: 28, margin: "8px 6px 0 0" }} aria-hidden="true">
      <svg width="100%" height="28" viewBox="0 0 100 28" preserveAspectRatio="none" style={{ display: "block" }}>
        <polyline
          points={points.map(([x, y]) => `${x},${y}`).join(" ")}
          fill="none"
          stroke="var(--text-2)"
          strokeWidth="1.5"
          strokeLinejoin="round"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <span
        style={{
          position: "absolute",
          left: `${last[0]}%`,
          top: last[1],
          width: 8,
          height: 8,
          marginLeft: -4,
          marginTop: -4,
          borderRadius: "50%",
          background: color,
          boxShadow: "0 0 0 2px var(--surface)",
        }}
      />
    </div>
  );
}
