import { describe, expect, it } from "vitest";
import { BUCKET_MS, lastIndexWithValue, mergeSeries, yDomain, yTicks, type MergedRow } from "./series";

const point = (timestamp: string, temperature: number) => ({ timestamp, temperature, humidity: 50, wind_speed: 2 });

describe("mergeSeries", () => {
  it("une ciudades en una fila por intervalo de 10 minutos", () => {
    const rows = mergeSeries(
      [
        { slug: "a", series: [point("2026-11-26T10:00:00Z", 20), point("2026-11-26T10:10:00Z", 21)] },
        { slug: "b", series: [point("2026-11-26T10:01:00Z", 30)] },
      ],
      "temperature",
    );
    expect(rows).toHaveLength(2);
    expect(rows[0]).toMatchObject({ a: 20, b: 30 });
    expect(rows[1].b).toBeUndefined();
  });

  it("ordena por tiempo y gana la lectura más reciente del intervalo", () => {
    const rows = mergeSeries(
      [{ slug: "a", series: [point("2026-11-26T10:12:00Z", 25), point("2026-11-26T10:00:00Z", 20), point("2026-11-26T10:13:00Z", 26)] }],
      "temperature",
    );
    expect(rows.map((row) => row.t)).toEqual([...rows.map((row) => row.t)].sort((x, y) => x - y));
    expect(rows[rows.length - 1].a).toBe(26);
    expect(rows[1].t - rows[0].t).toBe(BUCKET_MS);
  });

  it("sin series devuelve vacío", () => {
    expect(mergeSeries([], "temperature")).toEqual([]);
  });
});

describe("lastIndexWithValue", () => {
  it("devuelve la última fila con valor", () => {
    const rows: MergedRow[] = [{ t: 1, a: 1 }, { t: 2, a: 2 }, { t: 3 }];
    expect(lastIndexWithValue(rows, "a")).toBe(1);
    expect(lastIndexWithValue(rows, "z")).toBe(-1);
  });
});

describe("yDomain", () => {
  it("deja margen alrededor de los valores", () => {
    const [min, max] = yDomain([{ t: 1, a: 20 }, { t: 2, a: 30 }], ["a"], "temperature");
    expect(min).toBeLessThanOrEqual(20);
    expect(max).toBeGreaterThanOrEqual(30);
  });

  it("la humedad no pasa de 0 a 100", () => {
    const [min, max] = yDomain([{ t: 1, a: 1 }, { t: 2, a: 99 }], ["a"], "humidity");
    expect(min).toBeGreaterThanOrEqual(0);
    expect(max).toBeLessThanOrEqual(100);
  });
});

describe("yTicks", () => {
  it("genera marcas parejas dentro del rango", () => {
    const domain = yDomain([{ t: 1, a: 8.4 }, { t: 2, a: 33.9 }], ["a"], "temperature");
    const ticks = yTicks(domain);
    expect(ticks[0]).toBe(domain[0]);
    expect(ticks[ticks.length - 1]).toBe(domain[1]);
    const steps = new Set(ticks.slice(1).map((tick, i) => tick - ticks[i]));
    expect(steps.size).toBe(1);
  });
});
