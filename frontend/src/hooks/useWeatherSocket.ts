import { useEffect, useRef, useState } from "react";
import type { Reading, SocketMessage } from "../api/types";

export type SocketStatus = "connecting" | "open" | "closed";

const PING_EVERY_MS = 30_000;
const DEAD_AFTER_MS = 75_000;
const MAX_BACKOFF_MS = 30_000;

/** Espera exponencial con jitter: 1 s, 2 s, 4 s... hasta 30 s, entre 50 % y 100 % del valor. */
export function backoffDelay(attempt: number, random: number = Math.random()): number {
  const base = Math.min(MAX_BACKOFF_MS, 1000 * 2 ** attempt);
  return base * (0.5 + random * 0.5);
}

/**
 * Mantiene el WebSocket de lecturas nuevas: reconecta solo, y cierra la conexión si el
 * servidor deja de responder los ping. Devuelve el estado para mostrarlo en la interfaz.
 */
export function useWeatherSocket(onReading: (reading: Reading) => void): SocketStatus {
  const [status, setStatus] = useState<SocketStatus>("connecting");
  const handler = useRef(onReading);
  handler.current = onReading;

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pingTimer: number | undefined;
    let attempt = 0;
    let stopped = false;
    let lastSeen = Date.now();

    const connect = () => {
      setStatus("connecting");
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const current = new WebSocket(`${scheme}://${window.location.host}/ws/weather/`);
      socket = current;

      current.onopen = () => {
        attempt = 0;
        lastSeen = Date.now();
        setStatus("open");
        pingTimer = window.setInterval(() => {
          if (Date.now() - lastSeen > DEAD_AFTER_MS) {
            current.close();
          } else if (current.readyState === WebSocket.OPEN) {
            current.send(JSON.stringify({ type: "ping" }));
          }
        }, PING_EVERY_MS);
      };

      current.onmessage = (event) => {
        lastSeen = Date.now();
        try {
          const message = JSON.parse(event.data) as SocketMessage;
          if (message.type === "weather.created") handler.current(message.data);
        } catch {
          // Mensaje que no es JSON: se ignora.
        }
      };

      current.onclose = () => {
        window.clearInterval(pingTimer);
        if (stopped) return;
        setStatus("closed");
        retryTimer = window.setTimeout(connect, backoffDelay(attempt++));
      };
    };

    connect();
    return () => {
      stopped = true;
      window.clearTimeout(retryTimer);
      window.clearInterval(pingTimer);
      socket?.close();
    };
  }, []);

  return status;
}
