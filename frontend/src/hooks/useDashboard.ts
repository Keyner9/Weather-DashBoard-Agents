import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export function useCities() {
  return useQuery({ queryKey: ["cities"], queryFn: ({ signal }) => api.cities(signal), staleTime: Infinity });
}

/** Si el WebSocket está caído, se consulta cada 30 s para no quedar desactualizado. */
export function useDashboard(cities: string[], hours: number, live: boolean) {
  return useQuery({
    queryKey: ["dashboard", cities, hours],
    queryFn: ({ signal }) => api.dashboard(cities, hours, signal),
    enabled: cities.length > 0,
    placeholderData: keepPreviousData,
    refetchInterval: live ? false : 30_000,
  });
}

export function useWeatherPage(page: number, pageSize: number, city: string | undefined) {
  return useQuery({
    queryKey: ["weather", page, pageSize, city ?? null],
    queryFn: ({ signal }) => api.weather(page, pageSize, city, signal),
    placeholderData: keepPreviousData,
  });
}
