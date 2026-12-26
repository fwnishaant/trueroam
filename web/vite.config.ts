import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  // The recorded demo is served from a subfolder, with its saved files beside it.
  ...(mode === "demo" && { base: "./", publicDir: "demo" }),
  server: { proxy: { "/api": "http://127.0.0.1:8765" } },
  test: { environment: "jsdom", globals: true },
}));
