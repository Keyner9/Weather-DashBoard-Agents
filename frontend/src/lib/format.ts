const LOCALE = "es-CO";

const numberFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const integerFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 });

export const formatDecimal = (value: number | null | undefined): string =>
  value === null || value === undefined ? "—" : numberFormat.format(value);

export const formatInteger = (value: number | null | undefined): string =>
  value === null || value === undefined ? "—" : integerFormat.format(value);

const dateTime = new Intl.DateTimeFormat(LOCALE, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const timeOnly = new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit" });
const timeSeconds = new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const fullDate = new Intl.DateTimeFormat(LOCALE, {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export const formatDateTime = (value: number | string): string => dateTime.format(new Date(value));
export const formatTime = (value: number | string): string => timeOnly.format(new Date(value));
export const formatClock = (value: number | string): string => timeSeconds.format(new Date(value));
export const formatFullDate = (value: number | string): string => fullDate.format(new Date(value));

/** Etiqueta del eje X: solo la hora en rangos cortos y día + hora en rangos largos. */
export const formatTick = (value: number, hours: number): string => (hours <= 24 ? formatTime(value) : formatDateTime(value));

const relative = new Intl.RelativeTimeFormat(LOCALE, { numeric: "auto" });

/** "hace 3 minutos", "hace 2 horas". `now` se inyecta para poder probarlo. */
export function formatRelative(timestamp: string | number, now: number = Date.now()): string {
  const seconds = Math.round((Date.parse(String(timestamp)) - now) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return relative.format(0, "second");
  if (abs < 3600) return relative.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return relative.format(Math.round(seconds / 3600), "hour");
  return relative.format(Math.round(seconds / 86400), "day");
}

export const METRIC_LABEL = {
  temperature: "Temperatura",
  humidity: "Humedad",
  wind_speed: "Viento",
} as const;

export const METRIC_UNIT = {
  temperature: "°C",
  humidity: "%",
  wind_speed: "m/s",
} as const;

export const SOURCE_LABEL = {
  openweather: "OpenWeather",
  "open-meteo": "Open-Meteo",
  seed: "Demostración",
} as const;
