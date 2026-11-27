import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Solo para `npm run dev`. En Docker el proxy lo hace nginx.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
});
