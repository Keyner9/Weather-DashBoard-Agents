import { Empty, Table } from "antd";
import { useMemo } from "react";
import { Bar, BarChart, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CityBlock, Metric } from "../api/types";
import { seriesColor } from "../lib/colors";
import { formatDecimal, METRIC_LABEL, METRIC_UNIT } from "../lib/format";
import { BarTooltip } from "./ChartTooltip";
import { Legend } from "./Legend";

interface Props {
  blocks: CityBlock[];
  slots: Record<string, number>;
  hours: number;
}

const METRICS: Metric[] = ["temperature", "humidity", "wind_speed"];

function average(block: CityBlock, metric: Metric): number | null {
  return block.stats[metric].avg;
}

interface PanelProps {
  metric: Metric;
  blocks: CityBlock[];
  slots: Record<string, number>;
}

function Panel({ metric, blocks, slots }: PanelProps) {
  const unit = METRIC_UNIT[metric];
  const rows = useMemo(
    () =>
      blocks
        .map((block) => ({ slug: block.slug, name: block.name, value: average(block, metric) }))
        .filter((row): row is { slug: string; name: string; value: number } => row.value !== null)
        .sort((a, b) => b.value - a.value),
    [blocks, metric],
  );

  return (
    <div role="img" aria-label={`Promedio de ${METRIC_LABEL[metric].toLowerCase()} por ciudad`}>
      <div style={{ color: "var(--text-2)", fontSize: 13, marginBottom: 4 }}>
        {METRIC_LABEL[metric]} promedio ({unit})
      </div>
      {rows.length === 0 ? (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin datos" />
      ) : (
        <ResponsiveContainer width="100%" height={rows.length * 36 + 16}>
          <BarChart layout="vertical" data={rows} margin={{ top: 4, right: 64, bottom: 4, left: 0 }} barCategoryGap={8}>
            <XAxis type="number" hide domain={[0, "dataMax"]} />
            <YAxis
              type="category"
              dataKey="name"
              width={96}
              tickLine={false}
              axisLine={{ stroke: "var(--axis)" }}
              tick={{ fill: "var(--text-2)", fontSize: 12 }}
            />
            <Tooltip
              isAnimationActive={false}
              cursor={{ fill: "var(--grid)", fillOpacity: 0.5 }}
              content={(props) => <BarTooltip active={props.active} payload={props.payload} slots={slots} unit={unit} />}
            />
            <Bar dataKey="value" barSize={20} radius={[0, 4, 4, 0]} isAnimationActive={false}>
              {rows.map((row) => (
                <Cell key={row.slug} fill={seriesColor(slots[row.slug])} />
              ))}
              <LabelList
                dataKey="value"
                position="right"
                formatter={(value: unknown) => (typeof value === "number" ? `${formatDecimal(value)} ${unit}` : "")}
                style={{ fill: "var(--text)", fontSize: 12 }}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

export function ComparisonCharts({ blocks, slots }: Omit<Props, "hours">) {
  return (
    <div>
      <Legend items={blocks} slots={slots} />
      <div className="compare-grid">
        {METRICS.map((metric) => (
          <Panel key={metric} metric={metric} blocks={blocks} slots={slots} />
        ))}
      </div>
    </div>
  );
}

export function ComparisonTable({ blocks, slots }: Omit<Props, "hours">) {
  const columns = [
    {
      title: "Ciudad",
      dataIndex: "name",
      key: "name",
      render: (name: string, row: CityBlock) => (
        <span>
          <span className="tile-dot" style={{ display: "inline-block", marginRight: 6, background: seriesColor(slots[row.slug]) }} aria-hidden="true" />
          {name}
        </span>
      ),
    },
    ...METRICS.map((metric) => ({
      title: `${METRIC_LABEL[metric]} (${METRIC_UNIT[metric]})`,
      key: metric,
      align: "right" as const,
      render: (_: unknown, row: CityBlock) => formatDecimal(average(row, metric)),
    })),
  ];
  return <Table size="small" rowKey="slug" columns={columns} dataSource={blocks} pagination={false} scroll={{ x: "max-content" }} />;
}
