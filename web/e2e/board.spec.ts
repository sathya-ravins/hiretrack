import { type Page, expect, test } from "@playwright/test";

// A fresh email per test, so each starts with an empty account without resetting
// the database.
async function signIn(page: Page, prefix: string): Promise<void> {
  await page.goto("/");
  await expect(page).toHaveURL(/\/signin/);
  await page.getByLabel("Email").fill(`${prefix}-${Date.now()}@example.com`);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Applications" })).toBeVisible();
}

test("sign in, track an application and move it to interview", async ({ page }) => {
  await signIn(page, "e2e-board");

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

  await page
    .getByLabel("Paste the job post")
    .fill("Job title: Data Engineer\nLocation: Leeds\nSalary £48,000 to £55k. Python and SQL.");
  await page.getByRole("button", { name: "Read job post" }).click();
  await expect(page.getByRole("row", { name: /Salary £48,000 to £55,000/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /Skills Python, SQL/ })).toBeVisible();

  await page.getByRole("link", { name: "← Board" }).click();
  const interviewColumn = page.getByRole("region", { name: /Interview/ });
  await expect(interviewColumn.getByRole("link", { name: "Octopus Energy" })).toBeVisible();
  await page.screenshot({ path: "test-results/board.png", fullPage: true });
});

test("compare two CV versions word by word", async ({ page }) => {
  await signIn(page, "e2e-cv");

  for (const [label, body] of [
    ["v1", "Built pipelines in Airflow.\nLed a team of three."],
    ["v2", "Built pipelines in Dagster.\nLed a team of three."],
  ]) {
    await page.goto("/cv");
    await page.getByLabel("Label").fill(label!);
    await page.getByLabel("CV text").fill(body!);
    await page.getByRole("button", { name: "Save version" }).click();
  }

  await page.getByRole("link", { name: "changes since v1" }).click();
  await expect(page.getByRole("heading", { name: "v1 → v2" })).toBeVisible();
  await expect(page.locator(".diff del")).toHaveText("Airflow.");
  await expect(page.locator(".diff ins")).toHaveText("Dagster.");
  await page.screenshot({ path: "test-results/compare.png", fullPage: true });
});

test("ghosting forecast from the seeded demo account", async ({ page }) => {
  // Seeded by `python -m hiretrack.demo_seed demo@example.com` before the run (CI does this).
  await page.goto("/signin");
  await page.getByLabel("Email").fill("demo@example.com");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Applications" })).toBeVisible();

  await page.goto("/insights?stage=applied&waited=14");
  await expect(page.getByRole("heading", { name: "All companies" })).toBeVisible();
  await expect(page.getByRole("img", { name: /Share still waiting/ }).first()).toBeVisible();
  await expect(page.getByText(/After 14 days with no reply/).first()).toBeVisible();
  await page.screenshot({ path: "test-results/insights.png", fullPage: true });

  await page.goto("/cv");
  await page.screenshot({ path: "test-results/cv.png", fullPage: true });
  await page.goto("/");
  await page.screenshot({ path: "test-results/board-demo.png", fullPage: true });
});
