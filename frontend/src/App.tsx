import { App as AntApp, ConfigProvider, Empty, Segmented, Skeleton, theme } from "antd";
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api/client";
import type { Metric } from "./api/types";
import { ChatDrawer } from "./components/ChatDrawer";
import { useChat } from "./hooks/useChat";
import { ChartCard } from "./components/ChartCard";
import { CityTile } from "./components/CityTile";
import { ComparisonCharts, ComparisonTable } from "./components/ComparisonCharts";
import { ErrorState } from "./components/ErrorState";
import { FilterBar } from "./components/FilterBar";
import { Header } from "./components/Header";
import { HistoryTable } from "./components/HistoryTable";
import { TimeSeriesChart, TimeSeriesTable } from "./components/TimeSeriesChart";
import { useCities, useDashboard } from "./hooks/useDashboard";
import { useCityColors } from "./hooks/useCityColors";
import { useNow } from "./hooks/useNow";
import { useThemeMode, type ThemeMode } from "./hooks/useThemeMode";
import { useWeatherSocket } from "./hooks/useWeatherSocket";
import { METRIC_LABEL } from "./lib/format";

const INVALIDATE_DELAY_MS = 400;

const TOKENS: Record<ThemeMode, { surface: string; page: string; primary: string }> = {
  light: { surface: "#ffffff", page: "#f9f9f9", primary: "#257de0" },
  dark: { surface: "#191919", page: "#0b0b0b", primary: "#338ced" },
};

function Dashboard({ mode, onMode }: { mode: ThemeMode; onMode: (mode: ThemeMode) => void }) {
  const { message } = AntApp.useApp();
  const queryClient = useQueryClient();
  const now = useNow();
  const cities = useCities();
  const [selection, setSelection] = useState<string[] | null>(null);
  const [hours, setHours] = useState(24);
  const [metric, setMetric] = useState<Metric>("temperature");
  const [refreshing, setRefreshing] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const chat = useChat(chatOpen);

  const selected = useMemo(() => selection ?? cities.data?.default ?? [], [selection, cities.data]);
  const slots = useCityColors(selected);

  // Llegan varias lecturas seguidas (una por ciudad): se agrupan en una sola recarga.
  const timer = useRef<number | undefined>(undefined);
  const invalidate = useCallback(() => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["weather"] });
    }, INVALIDATE_DELAY_MS);
  }, [queryClient]);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const socket = useWeatherSocket(invalidate);
  const wasOpen = useRef(false);
  const lastStatus = useRef(socket);
  useEffect(() => {
    // Solo al reconectar (no en la primera conexión) se recarga: pudo perderse algún evento.
    if (socket === "open" && lastStatus.current !== "open" && wasOpen.current) invalidate();
    if (socket === "open") wasOpen.current = true;
    lastStatus.current = socket;
  }, [socket, invalidate]);

  const dashboard = useDashboard(selected, hours, socket === "open");
  const blocks = dashboard.data?.cities ?? [];

  const refresh = async () => {
    setRefreshing(true);
    const results = await Promise.allSettled(selected.map((slug) => api.refresh(slug)));
    setRefreshing(false);
    const failed = results.filter((result) => result.status === "rejected").length;
    if (failed === 0) void message.success("Datos actualizados");
    else if (failed === results.length) void message.error("No se pudieron actualizar los datos");
    else void message.warning(`Se actualizaron ${results.length - failed} de ${results.length} ciudades`);
    invalidate();
  };

  const metricPicker = (
    <Segmented
      size="small"
      value={metric}
      onChange={setMetric}
      options={(["temperature", "humidity", "wind_speed"] as const).map((value) => ({ value, label: METRIC_LABEL[value] }))}
    />
  );

  let body;
  if (cities.isError) {
    body = <ErrorState error={cities.error} onRetry={() => cities.refetch()} title="No se pudo conectar con el servidor" />;
  } else if (!cities.data || (dashboard.isPending && selected.length > 0)) {
    body = <Skeleton active paragraph={{ rows: 8 }} />;
  } else if (dashboard.isError) {
    body = <ErrorState error={dashboard.error} onRetry={() => dashboard.refetch()} />;
  } else if (selected.length === 0 || blocks.length === 0) {
    body = <Empty description="Elige al menos una ciudad" />;
  } else {
    body = (
      <div className={dashboard.isFetching && !dashboard.isPending ? "refreshing" : undefined} style={{ display: "contents" }}>
        <section className="tiles" aria-label="Condiciones actuales">
          {blocks.map((block) => (
            <CityTile key={block.slug} block={block} slot={slots[block.slug]} hours={hours} now={now} />
          ))}
        </section>
        <ChartCard
          title="Evolución en el tiempo"
          extra={metricPicker}
          chart={<TimeSeriesChart blocks={blocks} metric={metric} hours={hours} slots={slots} />}
          table={<TimeSeriesTable blocks={blocks} metric={metric} slots={slots} />}
        />
        <ChartCard
          title="Comparación entre ciudades"
          chart={<ComparisonCharts blocks={blocks} slots={slots} />}
          table={<ComparisonTable blocks={blocks} slots={slots} />}
        />
      </div>
    );
  }

  return (
    <main className="page">
      <Header
        socket={socket}
        mode={mode}
        onMode={onMode}
        onRefresh={() => void refresh()}
        onOpenChat={() => setChatOpen(true)}
        hasChat={chat.hasConversation}
        refreshing={refreshing}
        canRefresh={selected.length > 0}
      />
      {cities.data && (
        <FilterBar cities={cities.data.results} selected={selected} onSelected={setSelection} hours={hours} onHours={setHours} />
      )}
      {body}
      <ChatDrawer open={chatOpen} onClose={() => setChatOpen(false)} chat={chat} />
      {cities.data && <HistoryTable cities={cities.data.results} />}
    </main>
  );
}

export default function App() {
  const [mode, setMode] = useThemeMode();
  const tokens = TOKENS[mode];
  return (
    <ConfigProvider
      theme={{
        algorithm: mode === "dark" ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: { colorPrimary: tokens.primary, colorBgContainer: tokens.surface, colorBgLayout: tokens.page },
      }}
    >
      <AntApp>
        <Dashboard mode={mode} onMode={setMode} />
      </AntApp>
    </ConfigProvider>
  );
}
