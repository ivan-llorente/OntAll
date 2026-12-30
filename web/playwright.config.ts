import { defineConfig } from "@playwright/test";

// It opens every page in a browser, with the real program and database behind and without calling any model. It only reads, but for one case of a flow of the invented bank, that it leaves finished.
// First: uv run python load.py, at the root, and npm run build, here. It uses ports of its own, so it can run while you work.
export default defineConfig({
  testDir: "e2e", fullyParallel: true, reporter: "list", forbidOnly: !!process.env.CI,
  timeout: 15_000,
  use: { baseURL: "http://localhost:3010", viewport: { width: 1440, height: 900 } },
  webServer: [
    { command: "uv run python server.py 8010", cwd: "..", env: { MODEL_PROVIDER: "anthropic", ANTHROPIC_API_KEY: "" }, url: "http://localhost:8010/docs/index.json" },
    { command: "npm start -- --port 3010", env: { API_URL: "http://127.0.0.1:8010" }, url: "http://localhost:3010/icon.svg" },
  ],
});
