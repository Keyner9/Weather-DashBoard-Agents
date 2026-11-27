export type Source = "openweather" | "open-meteo" | "seed";
export type Metric = "temperature" | "humidity" | "wind_speed";

export interface Reading {
  id: number;
  city: string;
  temperature: number;
  humidity: number;
  wind_speed: number;
  timestamp: string;
  source: Source;
}

export interface LatestReading extends Reading {
  stale: boolean;
}

export interface CityInfo {
  slug: string;
  name: string;
  country: string;
}

export interface CitiesResponse {
  default: string[];
  results: CityInfo[];
}

export interface CityStats {
  samples: number;
  temperature: { avg: number | null; min: number | null; max: number | null };
  humidity: { avg: number | null };
  wind_speed: { avg: number | null };
}

export interface SeriesPoint {
  timestamp: string;
  temperature: number;
  humidity: number;
  wind_speed: number;
}

export interface CityBlock extends CityInfo {
  latest: LatestReading | null;
  stats: CityStats;
  series: SeriesPoint[];
}

export interface DashboardData {
  generated_at: string;
  window_hours: number;
  cities: CityBlock[];
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type SocketMessage =
  | { type: "connection.ready" }
  | { type: "pong" }
  | { type: "weather.created"; data: Reading };

export interface ToolCallInfo {
  name: string;
  arguments: Record<string, unknown>;
  ok: boolean;
  output: Record<string, unknown>;
  duration_ms: number;
}

export interface RunInfo {
  status: "running" | "completed" | "failed";
  error_code: string;
  model: string;
  ungrounded_figures: number[];
  tool_calls: ToolCallInfo[];
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  run?: RunInfo;
}

export interface ChatResponse {
  conversation_id: string;
  messages: ChatMessage[];
}
