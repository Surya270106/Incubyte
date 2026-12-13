import { defineConfig, devices } from "@playwright/test";

const databaseUrl = process.env.DATABASE_URL;
const chromiumExecutable = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
if (
  !databaseUrl ||
  new URL(databaseUrl).pathname.replace(/^\//, "") !== "incubyte_e2e"
) {
  throw new Error(
    "Playwright requires DATABASE_URL to point to the isolated incubyte_e2e database.",
  );
}

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...devices["Desktop Chrome"],
    ...(chromiumExecutable
      ? { launchOptions: { executablePath: chromiumExecutable } }
      : {}),
  },
  webServer: [
    {
      command:
        "python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000",
      cwd: "..",
      url: "http://127.0.0.1:8000/openapi.json",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "npm run dev -- --host localhost",
      url: "http://localhost:5173",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
