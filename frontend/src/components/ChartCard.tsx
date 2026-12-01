import { Card, Segmented, Space } from "antd";
import { useState, type ReactNode } from "react";

interface Props {
  title: string;
  extra?: ReactNode;
  chart: ReactNode;
  table: ReactNode;
  className?: string;
}

/** Tarjeta de gráfica con su equivalente en tabla: la tabla da acceso a cada valor sin pasar el cursor. */
export function ChartCard({ title, extra, chart, table, className }: Props) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <Card
      title={title}
      className={className ? `reveal ${className}` : "reveal"}
      extra={
        <Space wrap>
          {extra}
          <Segmented
            size="small"
            value={view}
            onChange={setView}
            options={[
              { label: "Gráfica", value: "chart" },
              { label: "Datos", value: "table" },
            ]}
          />
        </Space>
      }
    >
      {view === "chart" ? chart : table}
    </Card>
  );
}
