import { expect, test } from "@playwright/test";

test("sign in, track an application and move it to interview", async ({ page }) => {
  // A fresh email per run, so the board starts empty without resetting the database.
  const email = `e2e-${Date.now()}@example.com`;

  await page.goto("/");
  await expect(page).toHaveURL(/\/signin/);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Applications" })).toBeVisible();

  await page.getByRole("link", { name: "New application" }).click();
  await page.getByLabel(/New company name/).fill("Octopus Energy");
  await page.getByLabel("Size").selectOption("medium");
  await page.getByLabel("Role").fill("Data engineer");
  await page.getByLabel("Applied on").fill("2026-11-02");
  await page.getByRole("button", { name: "Save application" }).click();

  await expect(page.getByRole("heading", { name: "Octopus Energy: Data engineer" })).toBeVisible();
  await page.getByLabel("Stage").selectOption("interview");
  await page.getByLabel("On").fill("2026-11-16");
  await page.getByRole("button", { name: "Add to history" }).click();
  await expect(page.locator(".timeline li")).toHaveCount(2);

  await page.getByRole("link", { name: "← Board" }).click();
  const interviewColumn = page.getByRole("region", { name: /Interview/ });
  await expect(interviewColumn.getByRole("link", { name: "Octopus Energy" })).toBeVisible();
  await page.screenshot({ path: "test-results/board.png", fullPage: true });
});
