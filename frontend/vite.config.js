import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const proxyTarget = env.VITE_PROXY_TARGET || "http://127.0.0.1:5000";
  // Explicit host allowlist for cloud previews (e.g. VITE_ALLOWED_HOSTS=abc-3002.agent37.app).
  const allowedHosts = env.VITE_ALLOWED_HOSTS
    ? env.VITE_ALLOWED_HOSTS.split(",").map((host) => host.trim()).filter(Boolean)
    : undefined;

  return {
    plugins: [react()],
    server: {
      host: "0.0.0.0",
      port: Number(env.PORT || 5173),
      strictPort: true,
      allowedHosts,
      proxy: {
        "/api": {
          target: proxyTarget,
          changeOrigin: true,
        },
      },
    },
    preview: {
      host: "0.0.0.0",
      port: Number(env.PORT || 5173),
    },
  };
});
