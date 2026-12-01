import { ExclamationCircleOutlined } from "@ant-design/icons";
import { Card, Empty, Tag } from "antd";
import type { CSSProperties } from "react";
import type { CityBlock } from "../api/types";
import { useChanged } from "../hooks/useChanged";
import { seriesColor } from "../lib/colors";
import { formatDecimal, formatInteger, formatRelative, SOURCE_LABEL } from "../lib/format";
import { Sparkline } from "./Sparkline";

interface Props {
  block: CityBlock;
  slot: number;
  hours: number;
  now: number;
}

const windowLabel = (hours: number): string => (hours < 48 ? `${hours} h` : `${hours / 24} días`);

export function CityTile({ block, slot, hours, now }: Props) {
  const color = seriesColor(slot);
  const { latest, stats } = block;
  // Cuando llega una lectura nueva por WebSocket, la cifra se resalta un momento.
  const updates = useChanged(latest?.timestamp);
  return (
    <Card size="small">
      <div className="tile-city">
        <span className="tile-dot" style={{ background: color }} aria-hidden="true" />
        {block.name}
        <span style={{ color: "var(--text-2)", fontWeight: 400 }}>{block.country}</span>
      </div>

      {latest ? (
        <>
          <div key={updates} className={updates > 0 ? "tile-value updated" : "tile-value"} style={{ "--flash": color } as CSSProperties}>
            {formatDecimal(latest.temperature)}
            <small>°C</small>
          </div>
          <div className="tile-secondary">
            <span>
              Humedad <strong style={{ color: "var(--text)" }}>{formatInteger(latest.humidity)} %</strong>
            </span>
            <span>
              Viento <strong style={{ color: "var(--text)" }}>{formatDecimal(latest.wind_speed)} m/s</strong>
            </span>
          </div>
          <Sparkline values={block.series.slice(-36).map((point) => point.temperature)} color={color} />
          <div className="tile-meta">
            <span>{formatRelative(latest.timestamp, now)}</span>
            <span>·</span>
            <span>{SOURCE_LABEL[latest.source]}</span>
            {latest.stale && (
              <Tag icon={<ExclamationCircleOutlined />} color="warning" style={{ marginInlineEnd: 0 }}>
                Sin datos recientes
              </Tag>
            )}
          </div>
          {stats.samples > 0 && (
            <div className="tile-meta" style={{ marginTop: 2 }}>
              Últimas {windowLabel(hours)}: mín {formatDecimal(stats.temperature.min)} · máx {formatDecimal(stats.temperature.max)} °C
            </div>
          )}
        </>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin lecturas todavía" />
      )}
    </Card>
  );
}
