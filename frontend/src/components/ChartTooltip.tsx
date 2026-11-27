import { seriesColor } from "../lib/colors";
import { formatDateTime, formatDecimal } from "../lib/format";

interface Entry {
  dataKey?: unknown;
  value?: unknown;
}

interface SeriesTooltipProps {
  active?: boolean;
  payload?: readonly Entry[];
  label?: unknown;
  names: Record<string, string>;
  slots: Record<string, number>;
  unit: string;
}

/** Tooltip de la serie de tiempo: un renglón por ciudad en el instante bajo el cursor. */
export function SeriesTooltip({ active, payload, label, names, slots, unit }: SeriesTooltipProps) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <div className="when">{formatDateTime(Number(label))}</div>
      {payload.map((entry) => {
        const slug = String(entry.dataKey);
        if (typeof entry.value !== "number") return null;
        return (
          <div key={slug} className="row">
            <span className="key-line" style={{ background: seriesColor(slots[slug]) }} aria-hidden="true" />
            <span className="value">
              {formatDecimal(entry.value)} {unit}
            </span>
            <span className="name">{names[slug] ?? slug}</span>
          </div>
        );
      })}
    </div>
  );
}

interface BarTooltipProps {
  active?: boolean;
  payload?: readonly { payload?: { name?: string; slug?: string; value?: number } }[];
  slots: Record<string, number>;
  unit: string;
}

/** Tooltip de las barras de comparación: ciudad y valor. */
export function BarTooltip({ active, payload, slots, unit }: BarTooltipProps) {
  const row = payload?.[0]?.payload;
  if (!active || !row || row.slug === undefined || typeof row.value !== "number") return null;
  return (
    <div className="chart-tooltip">
      <div className="row">
        <span className="key-line" style={{ background: seriesColor(slots[row.slug]) }} aria-hidden="true" />
        <span className="value">
          {formatDecimal(row.value)} {unit}
        </span>
        <span className="name">{row.name}</span>
      </div>
    </div>
  );
}
