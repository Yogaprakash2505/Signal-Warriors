import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Set VITE_API_TARGET to point the dev proxy at another API port.
const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    fs: {
      allow: [".."],
    },
    proxy: {
      "/api": apiTarget,
      "/run-system": apiTarget,
    },
  },
});
