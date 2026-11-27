import type { ToolCallInfo } from "../api/types";

export const TOOL_LABEL: Record<string, string> = {
  consultar_clima: "Consultar lecturas",
  calcular_estadistica: "Calcular estadística",
};

const ARGUMENT_LABEL: Record<string, string> = {
  ciudad: "Ciudad",
  metrica: "Métrica",
  operacion: "Operación",
  desde: "Desde",
  hasta: "Hasta",
  ultimas_horas: "Últimas horas",
  limite: "Límite",
};

/** Argumentos de la llamada como pares legibles: [["Ciudad", "Bogotá"], ["Métrica", "temperatura"]]. */
export function describeArguments(call: ToolCallInfo): [string, string][] {
  return Object.entries(call.arguments).map(([key, value]) => [ARGUMENT_LABEL[key] ?? key, String(value)]);
}

/** Resumen de la evidencia que devolvió la herramienta, o el motivo del error. */
export function describeEvidence(call: ToolCallInfo): string {
  if (!call.ok) {
    const detail = typeof call.output.detalle === "string" ? call.output.detalle : "";
    return detail || "La herramienta devolvió un error.";
  }
  const evidence = call.output.evidencia as { registros?: number; ids?: number[] } | undefined;
  if (!evidence) return "";
  const count = evidence.registros ?? 0;
  if (count === 0) return "Sin lecturas en ese filtro";
  const base = `${count} ${count === 1 ? "lectura" : "lecturas"}`;
  const ids = evidence.ids ?? [];
  if (ids.length === 0) return base;
  const shown = ids.slice(0, 5).join(", ");
  return `${base} · ids ${shown}${ids.length > 5 ? "…" : ""}`;
}
