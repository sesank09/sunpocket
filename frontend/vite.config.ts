import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Locally the browser calls /api and Vite forwards it to backend/local_server.py.
// A deployed build sets VITE_API_BASE to the API Gateway URL instead.
const proxy = {
  "/api": {
    target: "http://127.0.0.1:8787",
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 4173, strictPort: true, proxy },
  // three.js is large, but it is only downloaded when someone opens the 3D view.
  build: { chunkSizeWarningLimit: 1200 },
});
