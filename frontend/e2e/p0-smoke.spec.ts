import fs from "node:fs";

import { expect, test } from "@playwright/test";

import {
  API_ORIGIN,
  E2E_UPLOAD_DIR,
  assertNoAccessTokenInStorage,
  disposableEmail,
  getApiAuthCookie,
  attachResumeFixture,
  loginViaUi,
  registerViaSignup,
  TEST_PASSWORD,
  waitForDashboardReady,
} from "./helpers";

const runId = `${Date.now().toString(36)}`;
const primaryEmail = disposableEmail(runId);

test.describe.configure({ mode: "serial" });

test("P0-1: health and landing page", async ({ page, request }) => {
  const ready = await request.get(`${API_ORIGIN}/health/ready`);
  expect(ready.ok()).toBeTruthy();
  const body = (await ready.json()) as { status?: string; database?: string };
  expect(body.status).toBe("ok");
  expect(body.database).toBe("ok");

  await page.goto("/");
  await expect(page.getByText("AI Resume Intelligence")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("P0-2: registration and cookie-only authentication", async ({ page }) => {
  const csrfHeaderSeen: string[] = [];
  page.on("request", (req) => {
    if (req.method() !== "GET" && req.url().includes("/api/v1/")) {
      const csrf = req.headers()["x-csrf-token"];
      if (csrf) csrfHeaderSeen.push(csrf);
    }
  });

  await registerViaSignup(page, primaryEmail);
  await assertNoAccessTokenInStorage(page);

  const logoutResponse = page.waitForResponse(
    (res) => res.url().includes("/api/v1/auth/logout") && res.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Sign out" }).click();
  const logout = await logoutResponse;
  expect(logout.ok(), `logout failed: ${logout.status()} ${await logout.text()}`).toBeTruthy();
  expect(csrfHeaderSeen.length, "authenticated unsafe API calls must send X-CSRF-Token").toBeGreaterThan(0);
  for (const token of csrfHeaderSeen) {
    expect(token.trim().length).toBeGreaterThan(0);
  }

  await loginViaUi(page, primaryEmail);

  const apiCookie = await getApiAuthCookie(page);
  expect(apiCookie).toBeDefined();
  expect(apiCookie?.httpOnly).toBe(true);
  expect(apiCookie?.secure).toBe(false);
  expect(["Lax", "lax"]).toContain(apiCookie?.sameSite ?? "");
  const documentCookie = await page.evaluate(() => document.cookie);
  expect(documentCookie).not.toMatch(/access_token/);
});

test("P0-3: dashboard session verification and reload persistence", async ({ page }) => {
  await loginViaUi(page, primaryEmail);
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForDashboardReady(page);

  const me = await page.request.get(`${API_ORIGIN}/api/v1/auth/me`);
  expect(me.ok()).toBeTruthy();
});

test("P0-4: resume PDF upload", async ({ page }) => {
  await loginViaUi(page, primaryEmail);
  await page.goto("/dashboard/resumes");
  await waitForDashboardReady(page);

  const beforeCount = fs.readdirSync(E2E_UPLOAD_DIR, { withFileTypes: true }).length;
  await attachResumeFixture(page);
  const uploadResponse = page.waitForResponse(
    (res) => res.url().includes("/api/v1/resumes") && res.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Upload to library" }).click();
  const upload = await uploadResponse;
  expect(upload.ok(), `resume upload failed: ${upload.status()} ${await upload.text()}`).toBeTruthy();
  await expect(page).toHaveURL(/\/dashboard\/resumes\//, { timeout: 30_000 });

  await page.goto("/dashboard/resumes");
  await expect(page.getByText(/E2E|e2e-resume|resume/i).first()).toBeVisible();

  const after = fs.readdirSync(E2E_UPLOAD_DIR, { withFileTypes: true });
  expect(after.length).toBeGreaterThan(beforeCount);
});

test("P0-5: manual job creation", async ({ page }) => {
  await loginViaUi(page, primaryEmail);
  const jobTitle = `E2E Software Engineer ${runId}`;
  const description =
    "We seek a fictional engineer with Python, FastAPI, React, and PostgreSQL experience for automated testing.";

  await page.goto("/dashboard/jobs");
  await waitForDashboardReady(page);
  await page.getByRole("button", { name: "Add manually" }).click();
  await page.getByPlaceholder("Job title").fill(jobTitle);
  await page.getByPlaceholder("Company (optional)").fill("Example Corp");
  await page.getByPlaceholder("Job description").fill(description);
  const saveJob = page.waitForResponse((res) => {
    if (res.request().method() !== "POST") return false;
    try {
      const { pathname } = new URL(res.url());
      return /\/api\/v1\/jobs\/?$/.test(pathname);
    } catch {
      return false;
    }
  });
  await page.getByRole("button", { name: "Save job" }).click();
  const saved = await saveJob;
  expect(saved.ok(), `job create failed: ${saved.status()} ${await saved.text()}`).toBeTruthy();
  const created = (await saved.json()) as { id?: string };
  expect(created.id, `job create response missing id: ${JSON.stringify(created)}`).toBeTruthy();
  expect(String(created.id).length).toBeGreaterThan(0);
  const jobId = String(created.id);
  const jobIdPattern = new RegExp(
    `/dashboard/jobs/${jobId.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?:\\?.*)?$`,
  );
  await expect(page).toHaveURL(jobIdPattern, { timeout: 30_000 });
  await expect(page.getByRole("heading", { name: jobTitle })).toBeVisible();
});

test("P0-6: resume-job analysis", async ({ page }) => {
  await loginViaUi(page, primaryEmail);
  await page.goto("/dashboard/analyze");
  await waitForDashboardReady(page);
  await expect(page.getByLabel("Resume")).toBeVisible();
  await expect(page.getByLabel("Job")).toBeVisible();
  await page.getByRole("button", { name: "Run analysis" }).click();
  await expect(page).toHaveURL(/\/dashboard\/results\//, { timeout: 60_000 });
  await expect(page.getByText(/\d+%/).first()).toBeVisible({ timeout: 30_000 });
});

test("P0-7: logout", async ({ page }) => {
  await loginViaUi(page, primaryEmail);
  await page.goto("/dashboard");
  await waitForDashboardReady(page);
  await page.getByRole("button", { name: "Sign out" }).click();

  await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
  const cookie = await getApiAuthCookie(page);
  expect(cookie).toBeUndefined();

  const me = await page.request.get(`${API_ORIGIN}/api/v1/auth/me`);
  expect(me.status()).toBe(401);
});

test("P0-8: protected dashboard navigation", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/dashboard/jobs");
  await expect(page).toHaveURL(/\/login/, { timeout: 30_000 });
  expect(page.url()).toMatch(/next=/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Job library" })).not.toBeVisible();
  await context.close();
});

test("P0-9: safe post-login redirect", async ({ browser }) => {
  const email = disposableEmail(`${runId}-redirect`);
  const safeContext = await browser.newContext();
  const safePage = await safeContext.newPage();
  await safePage.goto(`/signup?next=${encodeURIComponent("/dashboard/analyses")}`);
  await safePage.locator('input[type="email"]').fill(email);
  await safePage.locator('input[type="password"]').fill(TEST_PASSWORD);
  await safePage.getByRole("button", { name: "Create account" }).click();
  await expect(safePage).toHaveURL(/\/dashboard\/analyses/, { timeout: 30_000 });
  await waitForDashboardReady(safePage);
  await safeContext.close();

  const evilContext = await browser.newContext();
  const evilPage = await evilContext.newPage();
  const evilEmail = disposableEmail(`${runId}-evil`);
  await evilPage.goto(`/signup?next=${encodeURIComponent("https://evil.example/phish")}`);
  await evilPage.locator('input[type="email"]').fill(evilEmail);
  await evilPage.locator('input[type="password"]').fill(TEST_PASSWORD);
  await evilPage.getByRole("button", { name: "Create account" }).click();
  await expect(evilPage).toHaveURL(/\/dashboard/, { timeout: 30_000 });
  await waitForDashboardReady(evilPage);
  expect(evilPage.url()).not.toContain("evil.example");
  await evilContext.close();
});