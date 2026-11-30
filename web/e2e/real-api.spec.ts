import { test, expect } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PDF_FIXTURE = path.join(__dirname, 'fixtures', 'sample-cotton-tee.pdf');
const text = "Men's T-shirt; knit; 100% cotton.\nbottom tightening: false\nthermal: false\nall white: false\nUSD 100";
const analyst = { 'X-Actor': 'browser analyst', 'X-Role': 'analyst' };
const broker = { 'X-Actor': 'browser broker', 'X-Role': 'broker' };
const base = 'http://127.0.0.1:8769';

test('built UI uses actual API, rejects stale review, corrects, approves and reverts', async ({ page, request }) => {
  await page.goto('/');
  await expect(page.getByTestId('demo-mode-banner')).toHaveCount(0);
  await page.getByLabel('SKU (optional)').fill('BROWSER-TEE');
  await page.locator('textarea').fill(text);
  const classifiedResponse = page.waitForResponse(r => r.url().endsWith('/classify') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Classify', exact: true }).click();
  const visible = await (await classifiedResponse).json();
  const path = `/cases/${visible.case_id}`;
  await expect(page.getByTestId('gate-banner')).toContainText('Ready for broker approval');
  await expect(page.getByTestId('decision-card-subheading')).toContainText('Which six-digit subheading applies?');
  await expect(page.getByLabel('SKU to save in register')).toHaveValue('BROWSER-TEE');
  const denied = page.waitForResponse(r => r.url().endsWith('/approve'));
  await page.getByTestId('approve-button').click();
  expect((await denied).status()).toBe(403);
  await expect(page.getByTestId('approve-error')).toContainText('role not permitted');
  await page.getByTestId('role-broker').click();
  // Simulate another analyst reclassifying after the broker opened the case.
  await expect(page.getByTestId('gate-banner')).toContainText('Ready for broker approval');
  const newer = await request.post(base + path + '/classify', { headers: analyst });
  expect(newer.ok()).toBeTruthy();
  await expect(page.getByLabel('SKU to save in register')).toHaveValue('BROWSER-TEE');
  const stale = page.waitForResponse(r => r.url().endsWith('/approve'));
  await page.getByTestId('approve-button').click();
  const staleResponse = await stale;
  expect(staleResponse.status()).toBe(409);
  expect(staleResponse.request().postDataJSON().expected_result_created_at).toBe(visible.created_at);
  await expect(page.getByTestId('approve-error')).toContainText('Refresh the case');
  // Refresh and review the new result; a conflict never retries approval automatically.
  await page.getByRole('button', { name: 'Refresh case', exact: true }).click();
  await expect(page.getByTestId('approve-error')).toHaveCount(0);
  await page.getByLabel('SKU to save in register').fill('BROWSER-TEE');
  const approved = page.waitForResponse(r => r.url().endsWith('/approve'));
  await page.getByTestId('approve-button').click();
  expect((await approved).status()).toBe(200);
  await expect(page.getByTestId('approve-success')).toContainText('version 1');
  const value = page.locator('.fact-row').filter({ hasText: 'Declared customs value' });
  await value.getByRole('button', { name: 'Edit', exact: true }).click();
  await page.locator('#override-val-declared_value_usd').fill('200');
  await page.locator('#override-note-declared_value_usd').fill('Checked invoice');
  await page.getByRole('button', { name: 'Save correction', exact: true }).click();
  await expect(page.getByTestId('gate-banner')).toContainText('no current classification');
  await expect(page.getByTestId('approve-button')).toHaveCount(0);
  const reclassified = page.waitForResponse(r => r.url().endsWith('/classify') && r.request().method() === 'POST');
  await page.getByTestId('reclassify-button').click();
  const updated = await (await reclassified).json();
  await expect(page.getByTestId('gate-banner')).not.toContainText('no current classification');
  expect(updated.duty.estimated_amount).toBe(33);
  const second = await request.post(base + path + '/approve', { headers: broker, data: { sku: 'BROWSER-TEE', expected_result_created_at: updated.created_at } });
  expect(second.ok()).toBeTruthy();
  await page.getByTestId('nav-register').click();
  await expect(page.getByTestId('register-history-panel')).toContainText('v2');
  await page.getByTestId('revert-v1').click();
  await page.getByLabel('Required reason note').fill('Restore original review');
  await page.getByTestId('confirm-revert-button').click();
  await expect(page.getByTestId('revert-success')).toContainText('Reverted');
  await page.getByTestId('nav-audit').click();
  await expect(page.getByTestId('audit-event-action_denied').first()).toBeVisible();
  await expect(page.getByTestId('audit-event-register_revert').first()).toBeVisible();
  await page.getByTestId('verify-audit-button').click();
  await expect(page.getByTestId('audit-verify-result')).toContainText('Log verified');
});

test('real API: upload text-layer PDF shows page provenance and View original', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByTestId('demo-mode-banner')).toHaveCount(0);

  await page.getByTestId('mode-file').click();
  await page.getByLabel('SKU (optional)').fill('PDF-REAL-204');
  await page.locator('#case-file').setInputFiles(PDF_FIXTURE);

  const fileCreate = page.waitForResponse(
    (r) => r.url().endsWith('/cases/file') && r.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Classify', exact: true }).click();
  const createRes = await fileCreate;
  expect(createRes.status()).toBe(200);

  await expect(page.getByTestId('doc-origin-label')).toContainText('PDF with 1 page');
  await expect(page.getByTestId('segment-page-marker')).toContainText('Page 1');
  await expect(page.getByTestId('view-original-button')).toBeVisible();
});

test('real API: blocked loopback URL returns not allowed error', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByTestId('demo-mode-banner')).toHaveCount(0);

  await page.getByTestId('mode-url').click();
  await page.locator('#case-url').fill('http://127.0.0.1/');

  const urlCreate = page.waitForResponse(
    (r) => r.url().endsWith('/cases/url') && r.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Classify', exact: true }).click();
  const res = await urlCreate;
  expect(res.status()).toBe(422);
  await expect(page.getByTestId('new-case-error')).toContainText(/not allowed/i);
});
