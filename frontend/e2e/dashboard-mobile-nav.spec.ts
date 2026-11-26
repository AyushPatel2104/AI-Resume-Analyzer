import { expect, test } from "@playwright/test";

import { disposableEmail, registerViaSignup } from "./helpers";

const runId = `mobile-${Date.now().toString(36)}`;

test("mobile navigation drawer opens, navigates, and closes", async ({ page }) => {
  const email = disposableEmail(runId);
  await page.setViewportSize({ width: 390, height: 844 });
  await registerViaSignup(page, email);

  await page.getByRole("button", { name: "Open navigation menu" }).click();
  await expect(page.getByRole("dialog", { name: "Menu" })).toBeVisible();
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page).toHaveURL(/\/dashboard\/settings/);
  await expect(page.getByRole("dialog", { name: "Menu" })).toHaveCount(0);
});

test("desktop keeps sidebar visible without hamburger", async ({ page }) => {
  const email = disposableEmail(`${runId}-desktop`);
  await page.setViewportSize({ width: 1280, height: 800 });
  await registerViaSignup(page, email);

  await expect(page.getByRole("navigation", { name: "Dashboard navigation" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Open navigation menu" })).not.toBeVisible();
});

test("escape closes mobile drawer", async ({ page }) => {
  const email = disposableEmail(`${runId}-esc`);
  await page.setViewportSize({ width: 390, height: 844 });
  await registerViaSignup(page, email);
  await page.goto("/dashboard/resumes");
  await page.getByRole("button", { name: "Open navigation menu" }).click();
  await expect(page.getByRole("dialog", { name: "Menu" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Menu" })).toHaveCount(0);
});