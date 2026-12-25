import { defineConfig } from "@playwright/test";

const SIGN_ON = "http://localhost:8012", ENV = { SIGN_ON_ISSUER: SIGN_ON, SIGN_ON_CLIENT_ID: "ontall", SIGN_ON_CLIENT_SECRET: "x", ASK_FOR_ACCESS: "Nora Vidal", PORTAL_KEY: "only for the tests of the web in a browser" };

// It opens every page in a browser, with the real program and database behind and without calling any model. It only reads: nothing of what you have loaded changes.
// First: uv run python load.py, at the root, and npm run build, here. It uses ports of its own, so it can run while you work.
export default defineConfig({
  testDir: "e2e", fullyParallel: true, reporter: "list", forbidOnly: !!process.env.CI,
  timeout: 15_000,
  use: { baseURL: "http://localhost:3010", viewport: { width: 1440, height: 900 } },
  webServer: [
    { command: "node e2e/sign-on.ts 8012 http://localhost:3010", url: `${SIGN_ON}/keys` },      // the company's sign-on, in small
    { command: "uv run python server.py 8010", cwd: "..", env: ENV, port: 8010 },
    { command: "npm start -- --port 3010", env: { API_URL: "http://127.0.0.1:8010", WORK_URL: SIGN_ON, ...ENV }, url: "http://localhost:3010/icon.svg" },
    { command: "npm start -- --port 3011", env: { API_URL: "http://127.0.0.1:8010", ...ENV }, url: "http://localhost:3011/icon.svg" },      // the same web alone, without the other one
    { command: "npm start -- --port 3012", env: { API_URL: "http://127.0.0.1:8010", ...ENV, SIGN_ON_ISSUER: "http://localhost:8019" }, url: "http://localhost:3012/icon.svg" },      // and with a sign-on that does not answer
  ],
});
