import type { CityBlock, Metric } from "../api/types";

export const BUCKET_MS = 10 * 60 * 1000;

export interface MergedRow {
  /** Instante (ms) redondeado al ciclo de refresco de 10 minutos. */
  t: number;
  [slug: string]: number;
}

/**
 * Une las series de varias ciudades en una sola tabla por instante, para que
 * un solo cursor muestre todas. Las lecturas se agrupan en intervalos de 10 minutos
 * (el ciclo de refresco); si hay dos en el mismo intervalo gana la más reciente.
 */
export function mergeSeries(blocks: Pick<CityBlock, "slug" | "series">[], metric: Metric): MergedRow[] {
  const rows = new Map<number, MergedRow>();
  for (const block of blocks) {
    for (const point of block.series) {
      const bucket = Math.round(Date.parse(point.timestamp) / BUCKET_MS) * BUCKET_MS;
      let row = rows.get(bucket);
      if (!row) {
        row = { t: bucket };
        rows.set(bucket, row);
      }
      row[block.slug] = point[metric];
    }
  }
  return [...rows.values()].sort((a, b) => a.t - b.t);
}

/** Índice de la última fila donde la serie tiene valor, o -1. */
export function lastIndexWithValue(rows: MergedRow[], slug: string): number {
  for (let i = rows.length - 1; i >= 0; i--) {
    if (typeof rows[i][slug] === "number") return i;
  }
  return -1;
}

/** Paso "redondo" (1, 2, 5, 10...) para tener unas 5 marcas en el eje. */
function niceStep(span: number): number {
  const raw = span / 5;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const factor = [1, 2, 5, 10].find((candidate) => candidate * magnitude >= raw) ?? 10;
  return factor * magnitude;
}

/** Rango del eje Y, redondeado a pasos redondos para que las marcas queden parejas. */
export function yDomain(rows: MergedRow[], slugs: string[], metric: Metric): [number, number] {
  let min = Infinity;
  let max = -Infinity;
  for (const row of rows) {
    for (const slug of slugs) {
      const value = row[slug];
      if (typeof value === "number") {
        min = Math.min(min, value);
        max = Math.max(max, value);
      }
    }
  }
  if (!Number.isFinite(min)) return [0, 1];
  const low = metric === "wind_speed" ? 0 : min;
  const step = niceStep(Math.max(max - low, 1));
  const floor = Math.floor(low / step) * step;
  const ceil = Math.ceil(max / step) * step;
  if (metric === "humidity") return [Math.max(0, floor), Math.min(100, ceil)];
  return [floor, ceil === floor ? floor + step : ceil];
}

/** Marcas del eje Y: de `domain[0]` a `domain[1]` con paso redondo. */
export function yTicks(domain: [number, number]): number[] {
  const step = niceStep(Math.max(domain[1] - domain[0], 1));
  const ticks: number[] = [];
  for (let value = domain[0]; value <= domain[1] + 1e-9; value += step) ticks.push(Math.round(value * 100) / 100);
  return ticks;
}
