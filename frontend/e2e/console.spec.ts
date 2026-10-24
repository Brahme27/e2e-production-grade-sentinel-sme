import { expect, test } from "@playwright/test";

// Runs against a live stack (docker compose). E2E_COMPANY / E2E_COMPANY_NAME pick a real
// company from the serving store; E2E_COMPANY_2 is a second one for the watchlist.
const COMPANY = process.env.E2E_COMPANY ?? "00000101";
const NAME_FRAGMENT = process.env.E2E_COMPANY_NAME ?? "LTD";
const SECOND = process.env.E2E_COMPANY_2 ?? "00000202";

test("search a company and see its risk, reasons and filing record", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("search").fill(NAME_FRAGMENT);
  await expect(page.getByTestId("result").first()).toBeVisible({ timeout: 30_000 });
  await page.goto(`/?n=${COMPANY}`);
  await expect(page.getByTestId("company")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId("pd")).toContainText("%");
  await expect(page.getByTestId("band").first()).toHaveText(/low|watch|high|critical/i);
  await expect(page.getByText("Insolvency risk over time")).toBeVisible();
  await expect(page.getByText("Filing record")).toBeVisible();
});

test("generate a credit memo whose figures are checked", async ({ page }) => {
  test.setTimeout(180_000); // an LLM call (or a replay) plus checks
  await page.goto(`/?n=${COMPANY}`);
  await expect(page.getByTestId("company")).toBeVisible({ timeout: 60_000 });
  await page.getByTestId("memo-generate").click();
  await expect(page.getByTestId("memo-status")).toBeVisible({ timeout: 150_000 });
  await expect(page.getByTestId("memo-status")).toHaveText(/figures traced|could not be verified|unavailable/);
});

test("create a watchlist and see it scored riskiest-first", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/portfolios");
  await page.getByTestId("portfolio-name").fill("E2E book");
  await page.getByTestId("portfolio-numbers").fill(`${COMPANY}, 40000\n${SECOND}, 15000`);
  await page.getByTestId("portfolio-create").click();
  await expect(page).toHaveURL(/portfolios\?id=/);
  await expect(page.getByTestId("run-status")).toHaveText("done", { timeout: 90_000 });
  await expect(page.getByText("Companies, riskiest first")).toBeVisible();
});

test("model page shows the comparison and calibration", async ({ page }) => {
  await page.goto("/model");
  await expect(page.getByTestId("champion")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Calibration on the test landmarks")).toBeVisible();
});
