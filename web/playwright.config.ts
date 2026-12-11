import { defineConfig, devices } from "@playwright/test";

// One path through the real stack: Postgres (docker compose or the CI service),
// the FastAPI app and a production build of the web app.
const API_TOKEN_SECRET = "e2e-only-secret-that-is-long-enough-for-hs256";
const API_PORT = 8765;
const WEB_PORT = 3765;

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `uv run uvicorn --factory hiretrack.api:create_app --port ${API_PORT}`,
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: { API_TOKEN_SECRET, PYTHONPATH: "src" },
      reuseExistingServer: false,
    },
    {
      command: "npm run start",
      url: `http://127.0.0.1:${WEB_PORT}/signin`,
      env: {
        PORT: String(WEB_PORT),
        HOSTNAME: "127.0.0.1",
        API_URL: `http://127.0.0.1:${API_PORT}`,
        API_TOKEN_SECRET,
        AUTH_SECRET: "e2e-only-session-secret",
        AUTH_TRUST_HOST: "true",
        AUTH_LOCAL_LOGIN: "1",
      },
      reuseExistingServer: false,
    },
  ],
});
