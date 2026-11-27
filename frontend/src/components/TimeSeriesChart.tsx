import { Empty, Table } from "antd";
import { useMemo } from "react";
import { CartesianGrid, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CityBlock, Metric } from "../api/types";
import { seriesColor } from "../lib/colors";
import { formatDateTime, formatDecimal, formatTick, METRIC_LABEL, METRIC_UNIT } from "../lib/format";
import { lastIndexWithValue, mergeSeries, yDomain, yTicks } from "../lib/series";
import { SeriesTooltip } from "./ChartTooltip";
import { Legend } from "./Legend";

interface Props {
  blocks: CityBlock[];
  metric: Metric;
  hours: number;
  slots: Record<string, number>;
}

function useSeries({ blocks, metric }: Pick<Props, "blocks" | "metric">) {
  return useMemo(() => {
    const rows = mergeSeries(blocks, metric);
    const slugs = blocks.map((block) => block.slug);
    return { rows, slugs, domain: yDomain(rows, slugs, metric) };
  }, [blocks, metric]);
}

export function TimeSeriesChart({ blocks, metric, hours, slots }: Props) {
  const { rows, slugs, domain } = useSeries({ blocks, metric });
  const names = useMemo(() => Object.fromEntries(blocks.map((block) => [block.slug, block.name])), [blocks]);
  const unit = METRIC_UNIT[metric];

  if (rows.length === 0) return <Empty description="Sin lecturas en este período" />;

  return (
    <div role="img" aria-label={`${METRIC_LABEL[metric]} en el tiempo: ${Object.values(names).join(", ")}`}>
      <Legend items={blocks} slots={slots} />
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" strokeWidth={1} />
          <XAxis
            dataKey="t"
            type="number"
            scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(value: number) => formatTick(value, hours)}
            tickLine={false}
            axisLine={{ stroke: "var(--axis)" }}
            tick={{ fill: "var(--text-2)", fontSize: 12 }}
            minTickGap={48}
          />
          <YAxis
            domain={domain}
            ticks={yTicks(domain)}
            width={44}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "var(--text-2)", fontSize: 12 }}
          />
          <Tooltip
            isAnimationActive={false}
            cursor={{ stroke: "var(--axis)", strokeWidth: 1 }}
            content={(props) => (
              <SeriesTooltip
                active={props.active}
                payload={props.payload}
                label={props.label}
                names={names}
                slots={slots}
                unit={unit}
              />
            )}
          />
          {slugs.map((slug) => (
            <Line
              key={slug}
              dataKey={slug}
              type="monotone"
              stroke={seriesColor(slots[slug])}
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              dot={false}
              activeDot={{ r: 4, fill: seriesColor(slots[slug]), stroke: "var(--surface)", strokeWidth: 2 }}
              connectNulls
              isAnimationActive={false}
            />
          ))}
          {slugs.map((slug) => {
            const index = lastIndexWithValue(rows, slug);
            if (index < 0) return null;
            return (
              <ReferenceDot
                key={`end-${slug}`}
                x={rows[index].t}
                y={rows[index][slug]}
                r={4}
                fill={seriesColor(slots[slug])}
                stroke="var(--surface)"
                strokeWidth={2}
              />
            );
          })}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Mismos datos de la gráfica en una tabla: lo más reciente primero. */
export function TimeSeriesTable({ blocks, metric, slots }: Omit<Props, "hours">) {
  const { rows } = useSeries({ blocks, metric });
  const unit = METRIC_UNIT[metric];
  const dataSource = useMemo(() => [...rows].reverse(), [rows]);
  const columns = [
    { title: "Fecha", dataIndex: "t", key: "t", render: (value: number) => formatDateTime(value) },
    ...blocks.map((block) => ({
      title: (
        <span>
          <span className="tile-dot" style={{ display: "inline-block", marginRight: 6, background: seriesColor(slots[block.slug]) }} aria-hidden="true" />
          {block.name} ({unit})
        </span>
      ),
      dataIndex: block.slug,
      key: block.slug,
      align: "right" as const,
      render: (value: number | undefined) => formatDecimal(value),
    })),
  ];
  return (
    <Table
      size="small"
      rowKey="t"
      columns={columns}
      dataSource={dataSource}
      pagination={{ pageSize: 8, showSizeChanger: false, hideOnSinglePage: true }}
      scroll={{ x: "max-content" }}
      locale={{ emptyText: "Sin lecturas en este período" }}
    />
  );
}
