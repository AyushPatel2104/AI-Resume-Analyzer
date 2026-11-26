import path from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig, devices } from "@playwright/test";

const frontendDir = path.dirname(fileURLToPath(import.meta.url));
const e2eBackendPort = process.env.E2E_BACKEND_PORT ?? "8010";
const e2eApiOrigin = process.env.E2E_API_ORIGIN ?? `http://localhost:${e2eBackendPort}`;
process.env.E2E_BACKEND_PORT ??= e2eBackendPort;
process.env.E2E_API_ORIGIN ??= e2eApiOrigin;
const e2eFrontendPort = process.env.E2E_FRONTEND_PORT ?? "3010";
const defaultBase = `http://localhost:${e2eFrontendPort}`;
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? defaultBase;
process.env.E2E_FRONTEND_PORT ??= e2eFrontendPort;

if (baseURL !== defaultBase && !process.env.PLAYWRIGHT_ALLOW_REMOTE) {
  const host = new URL(baseURL).hostname;
  if (host !== "localhost" && host !== "127.0.0.1") {
    throw new Error(
      "Non-local PLAYWRIGHT_BASE_URL requires PLAYWRIGHT_ALLOW_REMOTE=1 and an approved staging workflow.",
    );
  }
}

export default defineConfig({
  testDir: path.join(frontendDir, "e2e"),
  globalSetup: path.join(frontendDir, "e2e", "global-setup.mjs"),
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 15_000 },
  reporter: [
    ["list"],
    ["html", { outputFolder: "playwright-report", open: "never" }],
  ],
  use: {
    baseURL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: "node e2e/start-backend.mjs",
      url: `${e2eApiOrigin}/health/ready`,
      reuseExistingServer: false,
      timeout: 120_000,
      cwd: frontendDir,
      env: {
        ...process.env,
        E2E_BACKEND_PORT: e2eBackendPort,
      },
    },
    {
      command: `npm run dev -- --port ${e2eFrontendPort}`,
      url: defaultBase,
      reuseExistingServer: false,
      timeout: 120_000,
      cwd: frontendDir,
      env: {
        ...process.env,
        E2E_API_ORIGIN: e2eApiOrigin,
        E2E_BACKEND_PORT: e2eBackendPort,
        E2E_FRONTEND_PORT: e2eFrontendPort,
        NEXT_PUBLIC_API_URL: e2eApiOrigin,
      },
    },
  ],
});