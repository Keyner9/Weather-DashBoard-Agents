import { describe, expect, it } from "vitest";
import { formatDecimal, formatInteger, formatRelative } from "./format";

describe("formatDecimal", () => {
  it("usa coma decimal y un decimal", () => {
    expect(formatDecimal(27.46)).toBe("27,5");
  });
  it("muestra un guion si no hay valor", () => {
    expect(formatDecimal(null)).toBe("—");
    expect(formatDecimal(undefined)).toBe("—");
  });
});

describe("formatInteger", () => {
  it("redondea", () => {
    expect(formatInteger(81.6)).toBe("82");
  });
});

describe("formatRelative", () => {
  const now = Date.parse("2026-11-26T12:00:00Z");
  it("expresa minutos y horas hacia atrás", () => {
    expect(formatRelative("2026-11-26T11:57:00Z", now)).toBe("hace 3 minutos");
    expect(formatRelative("2026-11-26T10:00:00Z", now)).toBe("hace 2 horas");
  });
});
