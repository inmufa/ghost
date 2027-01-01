import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    host: "127.0.0.1",
    port: 5190,
    strictPort: true,
    // The bot's server. It takes changes from here only with APP_URL=http://127.0.0.1:5190.
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
});
