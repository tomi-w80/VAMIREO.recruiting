import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Entwicklungsserver leitet /api an das Backend weiter; im Betrieb übernimmt das der Reverse Proxy.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: {
    port: 5173,
    // CHANGELOG.md, VERSION und docs/ liegen außerhalb des Frontend-Verzeichnisses (Software-Info, Handbuch)
    fs: { allow: [".."] },
    proxy: { "/api": process.env.VITE_BACKEND_URL ?? "http://127.0.0.1:8000" },
  },
  build: {
    sourcemap: false,
    assetsInlineLimit: 0,
    // Zwei Einstiege: interne Anwendung (/app) und öffentliches Karriereportal (/karriere)
    rollupOptions: { input: { app: "index.html", portal: "portal.html" } },
  },
  test: { environment: "jsdom" },
});
