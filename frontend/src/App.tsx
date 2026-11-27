import { useEffect, useState } from "react";

type Health = { status: string; db: string; redis: string };
type WsState = "conectando" | "conectado" | "desconectado";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [wsState, setWsState] = useState<WsState>("conectando");
  const [events, setEvents] = useState<string[]>([]);

  useEffect(() => {
    fetch("/api/health/")
      .then((response) => response.json() as Promise<Health>)
      .then(setHealth)
      .catch((error) => setHealthError(String(error)));
  }, []);

  useEffect(() => {
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${window.location.host}/ws/weather/`);
    socket.onopen = () => setWsState("conectado");
    socket.onclose = () => setWsState("desconectado");
    socket.onmessage = (message) => setEvents((previous) => [message.data, ...previous].slice(0, 10));
    return () => socket.close();
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", maxWidth: 720, margin: "2rem auto", padding: "0 1rem" }}>
      <h1>Weather Dashboard</h1>
      <p>Monitoreo meteorológico en tiempo real</p>

      <h2>API</h2>
      {healthError && <p>No se pudo conectar con la API: {healthError}</p>}
      {!health && !healthError && <p>Cargando…</p>}
      {health && (
        <p>
          Estado: <strong>{health.status}</strong> · base de datos: {health.db} · Redis: {health.redis}
        </p>
      )}

      <h2>Eventos en vivo</h2>
      <p>
        Conexión: <strong>{wsState}</strong>
      </p>
      <ul>
        {events.map((event, index) => (
          <li key={index}>
            <code>{event}</code>
          </li>
        ))}
      </ul>
    </main>
  );
}
