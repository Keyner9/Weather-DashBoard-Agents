import { describe, expect, it } from "vitest";
import { backoffDelay } from "./useWeatherSocket";

describe("backoffDelay", () => {
  it("crece de forma exponencial", () => {
    expect(backoffDelay(0, 1)).toBe(1000);
    expect(backoffDelay(1, 1)).toBe(2000);
    expect(backoffDelay(3, 1)).toBe(8000);
  });
  it("tiene un tope de 30 s", () => {
    expect(backoffDelay(20, 1)).toBe(30_000);
  });
  it("el jitter va entre el 50 % y el 100 %", () => {
    expect(backoffDelay(2, 0)).toBe(2000);
    expect(backoffDelay(2, 0.5)).toBe(3000);
  });
});
