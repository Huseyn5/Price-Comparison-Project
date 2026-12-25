import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const api = process.env.API_URL || "http://127.0.0.1:5000";

export default defineConfig({
  plugins: [react()],
  server: { port: 3000, strictPort: true, proxy: { "/api": api, "/images": api } },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/test-setup.js" },
});
