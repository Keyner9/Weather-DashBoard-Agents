import type { ChatResponse, CitiesResponse, DashboardData, Page, Reading } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) {
    let code = "http_error";
    let message = `Error ${response.status}`;
    try {
      const body = await response.json();
      code = body.error.code;
      message = body.error.message;
    } catch {
      // El cuerpo no es JSON con el formato de error: se deja el mensaje genérico.
    }
    throw new ApiError(message, response.status, code);
  }
  return response.json() as Promise<T>;
}

export const api = {
  cities: (signal?: AbortSignal) => request<CitiesResponse>("/api/cities/", { signal }),

  dashboard: (cities: string[], hours: number, signal?: AbortSignal) =>
    request<DashboardData>(`/api/dashboard-data/?cities=${encodeURIComponent(cities.join(","))}&hours=${hours}`, { signal }),

  weather: (page: number, pageSize: number, city?: string, signal?: AbortSignal) => {
    const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
    if (city) params.set("city", city);
    return request<Page<Reading>>(`/api/weather/?${params}`, { signal });
  },

  chat: (message: string, conversationId: string | null) =>
    request<ChatResponse>("/api/agent/chat/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, ...(conversationId ? { conversation_id: conversationId } : {}) }),
    }),

  conversation: (id: string, signal?: AbortSignal) => request<ChatResponse>(`/api/agent/conversations/${id}/`, { signal }),

  refresh: (city: string) =>
    request<Reading>("/api/weather/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ city }),
    }),
};

export function csvUrl(city?: string): string {
  return city ? `/api/weather/export.csv?city=${encodeURIComponent(city)}` : "/api/weather/export.csv";
}
