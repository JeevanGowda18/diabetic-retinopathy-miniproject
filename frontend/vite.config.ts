import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "url";
import { dirname, resolve } from "path";

// Allow proxying API calls to the backend for local dev
const API_PROXY = {
  target: process.env.VITE_API_TARGET || "http://127.0.0.1:5050",
  changeOrigin: true,
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": API_PROXY,
      "/static": API_PROXY,
    },
    fs: { allow: [resolve("../../")] },
  },
  build: {
    outDir: "../backend/dist",
    sourcemap: true,
    chunkSizeWarningLimit: 600,
  },
});
