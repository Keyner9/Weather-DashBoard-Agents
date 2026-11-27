import { describe, expect, it } from "vitest";
import type { ToolCallInfo } from "../api/types";
import { describeArguments, describeEvidence } from "./chat";

const call = (overrides: Partial<ToolCallInfo>): ToolCallInfo => ({
  name: "calcular_estadistica",
  arguments: {},
  ok: true,
  output: {},
  duration_ms: 3,
  ...overrides,
});

describe("describeArguments", () => {
  it("traduce los nombres y deja los desconocidos tal cual", () => {
    expect(describeArguments(call({ arguments: { ciudad: "Bogotá", ultimas_horas: 24, otro: "x" } }))).toEqual([
      ["Ciudad", "Bogotá"],
      ["Últimas horas", "24"],
      ["otro", "x"],
    ]);
  });
});

describe("describeEvidence", () => {
  it("cuenta lecturas", () => {
    expect(describeEvidence(call({ output: { evidencia: { registros: 144 } } }))).toBe("144 lecturas");
    expect(describeEvidence(call({ output: { evidencia: { registros: 1 } } }))).toBe("1 lectura");
  });
  it("lista hasta 5 ids", () => {
    const text = describeEvidence(call({ output: { evidencia: { registros: 7, ids: [1, 2, 3, 4, 5, 6] } } }));
    expect(text).toBe("7 lecturas · ids 1, 2, 3, 4, 5…");
  });
  it("avisa cuando no hay datos", () => {
    expect(describeEvidence(call({ output: { evidencia: { registros: 0 } } }))).toBe("Sin lecturas en ese filtro");
  });
  it("muestra el motivo del error", () => {
    expect(describeEvidence(call({ ok: false, output: { error: "argumentos_invalidos", detalle: "ciudad: fuera del catálogo" } }))).toBe(
      "ciudad: fuera del catálogo",
    );
  });
});
