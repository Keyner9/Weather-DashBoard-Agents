import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, csvUrl } from "./client";

afterEach(() => vi.unstubAllGlobals());

const respond = (status: number, body: unknown) =>
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => new Response(JSON.stringify(body), { status })));

describe("api", () => {
  it("convierte el error uniforme en ApiError", async () => {
    respond(502, { error: { code: "providers_unavailable", message: "Proveedores no disponibles" } });
    const error = await api.refresh("bogota").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 502, code: "providers_unavailable", message: "Proveedores no disponibles" });
  });

  it("deja un mensaje genérico si el cuerpo no es JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>", { status: 500 })));
    await expect(api.cities()).rejects.toMatchObject({ status: 500, code: "http_error" });
  });

  it("arma la URL del dashboard", async () => {
    respond(200, { cities: [] });
    await api.dashboard(["a", "b"], 24);
    expect(fetch).toHaveBeenCalledWith("/api/dashboard-data/?cities=a%2Cb&hours=24", expect.anything());
  });

  it("arma la URL del historial con filtro", async () => {
    respond(200, { count: 0, results: [] });
    await api.weather(2, 10, "bogota");
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("/api/weather/?page=2&page_size=10&city=bogota");
  });
});

describe("csvUrl", () => {
  it("con y sin ciudad", () => {
    expect(csvUrl()).toBe("/api/weather/export.csv");
    expect(csvUrl("bogota")).toBe("/api/weather/export.csv?city=bogota");
  });
});

describe("chat", () => {
  it("envía conversation_id solo si existe", async () => {
    respond(200, { conversation_id: "abc", messages: [] });
    await api.chat("hola", null);
    expect(JSON.parse(vi.mocked(fetch).mock.calls[0][1]?.body as string)).toEqual({ message: "hola" });
    await api.chat("otra", "abc");
    expect(JSON.parse(vi.mocked(fetch).mock.calls[1][1]?.body as string)).toEqual({ message: "otra", conversation_id: "abc" });
  });

  it("pide el historial por id", async () => {
    respond(200, { conversation_id: "abc", messages: [] });
    await api.conversation("abc");
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("/api/agent/conversations/abc/");
  });
});
