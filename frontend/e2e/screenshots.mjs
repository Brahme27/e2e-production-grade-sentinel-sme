// Captures the README screenshots from a running stack: node e2e/screenshots.mjs
// E2E_COMPANY picks the company shown; E2E_PORTFOLIO an existing watchlist id (optional).
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const BASE = process.env.E2E_BASE_URL ?? "http://localhost:3000";
const COMPANY = process.env.E2E_COMPANY ?? "00000101";
const PORTFOLIO = process.env.E2E_PORTFOLIO;
const OUT = "../docs/screenshots";
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });

await page.goto(`${BASE}/?n=${COMPANY}`);
await page.getByTestId("company").waitFor({ timeout: 90_000 });
await page.getByTestId("memo-generate").click();
await page.getByTestId("memo-status").waitFor({ timeout: 180_000 });
await page.waitForTimeout(1000);
await page.screenshot({ path: `${OUT}/company.png`, fullPage: true });

if (PORTFOLIO) {
  await page.goto(`${BASE}/portfolios?id=${PORTFOLIO}`);
  await page.getByTestId("run-status").waitFor({ timeout: 60_000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${OUT}/portfolio.png`, fullPage: true });
}

await page.goto(`${BASE}/model`);
await page.getByTestId("champion").waitFor({ timeout: 30_000 });
await page.waitForTimeout(2000);
await page.screenshot({ path: `${OUT}/model.png`, fullPage: true });

await browser.close();
console.log("screenshots written to docs/screenshots");
