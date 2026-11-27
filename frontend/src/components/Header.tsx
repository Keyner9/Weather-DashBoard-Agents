import { DownloadOutlined, MessageOutlined, MoonOutlined, ReloadOutlined, SunOutlined } from "@ant-design/icons";
import { Badge, Button, Tooltip } from "antd";
import type { SocketStatus } from "../hooks/useWeatherSocket";
import type { ThemeMode } from "../hooks/useThemeMode";
import { csvUrl } from "../api/client";

const STATUS: Record<SocketStatus, { label: string; status: "success" | "processing" | "error" }> = {
  open: { label: "En vivo", status: "success" },
  connecting: { label: "Conectando", status: "processing" },
  closed: { label: "Sin conexión en vivo", status: "error" },
};

interface Props {
  socket: SocketStatus;
  mode: ThemeMode;
  onMode: (mode: ThemeMode) => void;
  onRefresh: () => void;
  onOpenChat: () => void;
  hasChat: boolean;
  refreshing: boolean;
  canRefresh: boolean;
}

export function Header({ socket, mode, onMode, onRefresh, onOpenChat, hasChat, refreshing, canRefresh }: Props) {
  const state = STATUS[socket];
  return (
    <header className="page-header">
      <div>
        <h1>Weather Dashboard</h1>
        <p>Monitoreo meteorológico en tiempo real</p>
      </div>
      <div className="header-actions">
        <span role="status" aria-live="polite">
          <Badge status={state.status} text={state.label} />
        </span>
        <Button icon={<ReloadOutlined />} onClick={onRefresh} loading={refreshing} disabled={!canRefresh}>
          Actualizar
        </Button>
        <Badge dot={hasChat} offset={[-4, 4]} title="Hay una conversación guardada">
          <Button type="primary" icon={<MessageOutlined />} onClick={onOpenChat}>
            Asistente
          </Button>
        </Badge>
        <Button icon={<DownloadOutlined />} href={csvUrl()} download>
          CSV
        </Button>
        <Tooltip title={mode === "dark" ? "Modo claro" : "Modo oscuro"}>
          <Button
            aria-label={mode === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            icon={mode === "dark" ? <SunOutlined /> : <MoonOutlined />}
            onClick={() => onMode(mode === "dark" ? "light" : "dark")}
          />
        </Tooltip>
      </div>
    </header>
  );
}
