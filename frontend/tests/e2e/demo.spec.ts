import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test } from '@playwright/test';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..', '..', '..');
const SCREENSHOT_DIR = path.join(ROOT_DIR, 'frontend', 'artifacts', 'screenshots');
const SAMPLE_EXPENSES_CSV = path.join(
  ROOT_DIR,
  'backend',
  'data',
  'sample',
  'expenses_template.csv'
);
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

test('complete judge & privacy-by-design end-to-end flow', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });

  // Reset demo data clean state before E2E flow via API after login
  await page.goto('/');
  await expect(page.getByText(/Independent hackathon prototype/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '00-landing-page.png'), fullPage: false });
  await page.getByRole('button', { name: /Sign In to Prototype/i }).click();
  await expect(page.getByText(/1\. Select Demo Merchant/i)).toBeVisible();

  // Select Lakshmi Kirana
  await page.getByRole('button', { name: /Lakshmi Kirana/i }).click();

  // Verify Dashboard is blocked before consent
  await page.getByRole('link', { name: /^Dashboard$/i }).click();
  await expect(page.getByText(/Explicit Consent Required/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01-consent-blocked.png'), fullPage: true });

  // Grant core scopes in Privacy Centre
  await page.getByRole('link', { name: /Manage Consent in Privacy Centre/i }).click();
  for (const scope of [
    'sales_forecast',
    'expense_analysis',
    'inventory_analysis',
    'debt_simulation',
  ]) {
    const btn = page.getByTestId(`consent-toggle-${scope}`);
    await expect(btn).toBeVisible();
    const label = await btn.innerText();
    if (label.includes('OFF')) {
      await btn.click();
      await expect(btn).toContainText('Granted');
    }
  }
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02-privacy-centre.png'), fullPage: true });

  // Dashboard loads real KPIs & chart
  await page.getByRole('link', { name: /^Dashboard$/i }).click();
  await expect(page.getByText(/Lakshmi Kirana — Business Overview/i)).toBeVisible();
  await expect(page.getByText(/30d Realized Revenue/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03-dashboard-desktop.png'), fullPage: true });

  // Digital Twin Cash Bridge
  await page.getByRole('link', { name: /^Digital Twin$/i }).click();
  await expect(page.getByText(/30-Day Reconciled Cash Bridge/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04-twin.png'), fullPage: true });

  // What-if Lab: simulate ₹50,000 loan & save scenario
  await page.getByRole('link', { name: /^What-if Lab$/i }).click();
  await page.getByRole('button', { name: /Run Simulation/i }).click();
  await expect(page.getByText(/Projected Cash Trajectory/i)).toBeVisible();
  await page.getByLabel('Scenario name').fill('E2E Festival 50k');
  await page.getByRole('button', { name: /Save Scenario/i }).click();
  await expect(page.getByText(/Saved scenario "E2E Festival 50k"/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '05-whatif-simulation.png'), fullPage: true });

  // Smart Credit: compare plans, inspect Mock KFS, separate partner handoff
  await page.getByRole('link', { name: /^Smart Credit$/i }).click();
  await page.getByRole('button', { name: /Compare Plans/i }).click();
  await expect(page.getByText(/5-Option Affordability/i)).toBeVisible();
  await page.getByRole('button', { name: /Mock KFS/i }).first().click();
  await expect(page.getByText(/Mock Key Facts Statement/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06-smart-credit-kfs.png'), fullPage: true });

  await page.getByRole('button', { name: /Simulate Partner Handoff/i }).first().click();
  await expect(page.getByText(/Simulate Partner Handoff Preview/i)).toBeVisible();
  const grantPartnerBtn = page.getByRole('button', { name: /Grant Separate partner_share Consent/i });
  if (await grantPartnerBtn.isVisible()) {
    await grantPartnerBtn.click();
  }
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: /Confirm Simulated Handoff Receipt/i }).click();
  await expect(page.getByText(/Simulated Handoff Receipt Recorded/i)).toBeVisible();

  // Stress Tests
  await page.getByRole('link', { name: /^Stress Tests$/i }).click();
  await page.getByRole('button', { name: /Run Stress Test/i }).click();
  await expect(page.getByText(/Resilience Comparison/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '07-stress-test.png'), fullPage: true });

  // AI Assistant in English & Kannada
  await page.getByRole('link', { name: /^AI Assistant$/i }).click();
  await page.getByRole('button', { name: /Compare a ₹50,000 stock loan vs zero-loan/i }).click();
  await expect(page.getByText(/Open underlying result/i).first()).toBeVisible();
  await page.getByLabel('Assistant language').selectOption('kn');
  await page.getByRole('button', { name: /₹50,000 ಸಾಲ ಮತ್ತು ಸಾಲರಹಿತ ಯೋಜನೆ ಹೋಲಿಸಿ/i }).click();
  await expect(page.getByText(/ಆಪ್ಟಿಮೈಜರ್/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '08-assistant-multilingual.png'), fullPage: true });
  await page.getByLabel('Assistant language').selectOption('en');

  // CSV Import in Privacy & Data
  await page.getByRole('link', { name: /Privacy & Data/i }).click();
  await page.getByLabel('CSV import kind').selectOption('expenses');
  await page.getByLabel('Choose CSV file').setInputFiles(SAMPLE_EXPENSES_CSV);
  await page.getByRole('button', { name: /Validate & Preview CSV/i }).click();
  await expect(page.getByText(/Validated 2 row/i)).toBeVisible();
  await page.getByRole('button', { name: /Commit Import Atomically/i }).click();
  await expect(page.getByText(/Committed 2 CSV row/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '09-csv-import.png'), fullPage: true });

  // Reports & ML Metrics
  await page.getByRole('link', { name: /Reports & Model/i }).click();
  await expect(page.getByText(/E2E Festival 50k/i)).toBeVisible();
  await expect(page.getByText(/Chronological Holdout Model Evaluation/i)).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '10-reports-ml.png'), fullPage: true });

  // Revoke sales_forecast and verify Cash Flow is immediately blocked
  await page.getByRole('link', { name: /Privacy & Data/i }).click();
  await page.getByTestId('consent-toggle-sales_forecast').click();
  await expect(page.getByTestId('consent-toggle-sales_forecast')).toContainText('OFF');
  await page.getByRole('link', { name: /Cash Flow/i }).click();
  await expect(page.getByText(/Explicit Consent Required/i)).toBeVisible();

  // Re-grant sales_forecast and check 375px mobile layout (no horizontal overflow)
  await page.getByRole('link', { name: /Manage Consent in Privacy Centre/i }).click();
  await page.getByTestId('consent-toggle-sales_forecast').click();
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByRole('button', { name: /Open navigation/i }).click();
  await page.getByRole('link', { name: /^Dashboard$/i }).click();
  await expect(page.getByText(/Lakshmi Kirana — Business Overview/i)).toBeVisible();
  const hasOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 2
  );
  expect(hasOverflow).toBe(false);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '11-mobile-dashboard.png'), fullPage: true });
});
