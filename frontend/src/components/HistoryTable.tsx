import { DownloadOutlined } from "@ant-design/icons";
import { Button, Card, Select, Table, Tag } from "antd";
import { useState } from "react";
import type { CityInfo, Reading } from "../api/types";
import { csvUrl } from "../api/client";
import { useWeatherPage } from "../hooks/useDashboard";
import { formatDateTime, formatDecimal, formatInteger, SOURCE_LABEL } from "../lib/format";
import { ErrorState } from "./ErrorState";

const PAGE_SIZE = 10;

interface Props {
  cities: CityInfo[];
}

export function HistoryTable({ cities }: Props) {
  const [page, setPage] = useState(1);
  const [city, setCity] = useState<string | undefined>(undefined);
  const query = useWeatherPage(page, PAGE_SIZE, city);
  const names = Object.fromEntries(cities.map((item) => [item.slug, item.name]));

  const columns = [
    { title: "Fecha", dataIndex: "timestamp", key: "timestamp", render: (value: string) => formatDateTime(value) },
    { title: "Ciudad", dataIndex: "city", key: "city", render: (value: string) => names[value] ?? value },
    { title: "Temperatura (°C)", dataIndex: "temperature", key: "temperature", align: "right" as const, render: formatDecimal },
    { title: "Humedad (%)", dataIndex: "humidity", key: "humidity", align: "right" as const, render: formatInteger },
    { title: "Viento (m/s)", dataIndex: "wind_speed", key: "wind_speed", align: "right" as const, render: formatDecimal },
    {
      title: "Fuente",
      dataIndex: "source",
      key: "source",
      render: (value: Reading["source"]) => <Tag>{SOURCE_LABEL[value]}</Tag>,
    },
  ];

  return (
    <Card
      className="reveal"
      title="Historial de lecturas"
      extra={
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <Select
            allowClear
            placeholder="Todas las ciudades"
            aria-label="Filtrar historial por ciudad"
            style={{ minWidth: 200 }}
            value={city}
            onChange={(value) => {
              setCity(value);
              setPage(1);
            }}
            options={cities.map((item) => ({ value: item.slug, label: item.name }))}
          />
          <Button icon={<DownloadOutlined />} href={csvUrl(city)} download>
            Exportar CSV
          </Button>
        </div>
      }
    >
      {query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} title="No se pudo cargar el historial" />
      ) : (
        <Table
          size="small"
          rowKey="id"
          columns={columns}
          dataSource={query.data?.results}
          loading={query.isFetching}
          scroll={{ x: "max-content" }}
          locale={{ emptyText: "Sin lecturas" }}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total: query.data?.count ?? 0,
            showSizeChanger: false,
            showTotal: (total) => `${total} lecturas`,
            onChange: setPage,
          }}
        />
      )}
    </Card>
  );
}
