import { describe, expect, it } from "vitest";
import { assignSlots, seriesColor } from "./colors";

describe("assignSlots", () => {
  it("asigna slots en orden", () => {
    expect(assignSlots({}, ["a", "b", "c"])).toEqual({ a: 1, b: 2, c: 3 });
  });

  it("quitar una ciudad no repinta a las demás", () => {
    const first = assignSlots({}, ["a", "b", "c"]);
    expect(assignSlots(first, ["a", "c"])).toEqual({ a: 1, c: 3 });
  });

  it("una ciudad nueva toma el primer slot libre", () => {
    expect(assignSlots({ a: 1, c: 3 }, ["a", "c", "d"])).toEqual({ a: 1, c: 3, d: 2 });
  });
});

describe("seriesColor", () => {
  it("usa la variable CSS del slot", () => {
    expect(seriesColor(4)).toBe("var(--series-4)");
  });
});
