import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Solo para `npm run dev`. En Docker el proxy lo hace nginx.
export default defineConfig({
  plugins: [react()],
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
});
