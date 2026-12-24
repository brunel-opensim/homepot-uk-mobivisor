import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backendTarget = process.env.VITE_BACKEND_URL || "http://127.0.0.1:8000";

function bypassUnlessBackendFetch(req: {
  method?: string;
  headers: Record<string, string | string[] | undefined>;
}) {
  if (req.method === "POST" || req.headers["x-homepot-fetch"] === "1") {
    return undefined;
  }
  return "/index.html";
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": backendTarget,
      "/login": {
        target: backendTarget,
        bypass: bypassUnlessBackendFetch,
      },
      "/logout": {
        target: backendTarget,
        bypass: bypassUnlessBackendFetch,
      },
      "/discover": {
        target: backendTarget,
        bypass: bypassUnlessBackendFetch,
      },
    },
  },
});
