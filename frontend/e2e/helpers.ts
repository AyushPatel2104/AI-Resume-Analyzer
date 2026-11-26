import path from "node:path";
import { expect, type Page } from "@playwright/test";

export const API_ORIGIN = process.env.E2E_API_ORIGIN ?? "http://localhost:8010";
export const E2E_UPLOAD_DIR = path.resolve(__dirname, "../../data/e2e/uploads");
export const TEST_PASSWORD = "Secret123";

export function disposableEmail(runId: string): string {
  return `e2e-${runId}@example.com`;
}

export async function registerViaSignup(page: Page, email: string): Promise<void> {
  await page.goto("/signup");
  await expect(page.getByRole("heading", { name: "Create account" })).toBeVisible();
  const emailInput = page.locator('input[type="email"]');
  const passwordInput = page.locator('input[type="password"]');
  await emailInput.fill(email);
  await passwordInput.fill(TEST_PASSWORD);
  await expect(emailInput).toHaveValue(email);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 30_000 });
  await waitForDashboardReady(page);
}

export async function loginViaUi(page: Page, email: string): Promise<void> {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  const emailInput = page.locator('input[type="email"]');
  const passwordInput = page.locator('input[type="password"]');
  await emailInput.fill(email);
  await passwordInput.fill(TEST_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 30_000 });
  await waitForDashboardReady(page);
}

export async function waitForDashboardReady(page: Page): Promise<void> {
  const heading = page.getByRole("heading", {
    name: /Resume intelligence overview|Analysis history|Resume library|Job library|New analysis/i,
  });
  await expect(heading).toBeVisible({ timeout: 90_000 });
}

export async function assertNoAccessTokenInStorage(page: Page): Promise<void> {
  const token = await page.evaluate(() => window.localStorage.getItem("access_token"));
  expect(token).toBeNull();
}

export async function getApiAuthCookie(page: Page, name = "access_token") {
  const cookies = await page.context().cookies(API_ORIGIN);
  return cookies.find((c) => c.name === name);
}

export function resumeFixturePath(): string {
  return path.join(__dirname, "fixtures", "e2e-resume.pdf");
}

/** Playwright file selection + change events so React controlled inputs update `file` state. */
export async function attachResumeFixture(page: Page): Promise<void> {
  const fileInput = page.locator('input[type="file"]').first();
  await fileInput.setInputFiles(resumeFixturePath());
  await fileInput.evaluate((el: HTMLInputElement) => {
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  });
}