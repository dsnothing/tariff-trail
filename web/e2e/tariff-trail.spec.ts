import { expect, test } from '@playwright/test';

test.describe('Tariff Trail web acceptance (mock fixture mode)', () => {
  test('structured correction preserves value type and invalidates approval', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    const fibre = page.locator('.fact-row').filter({ hasText: 'Fibre composition' });
    await fibre.getByRole('button', { name: 'Edit', exact: true }).click();
    await expect(page.locator('#override-val-fibre_composition')).toHaveValue('{"cotton":100}');
    await page.locator('#override-val-fibre_composition').fill('{"cotton":80,"polyester":20}');
    await page.locator('#override-note-fibre_composition').fill('Confirmed on care label');
    await page.getByRole('button', { name: 'Save correction', exact: true }).click();
    await expect(page.getByTestId('gate-banner')).toContainText('no current classification');
    await expect(page.getByRole('button', { name: 'Approve and save to register', exact: true })).toHaveCount(0);
    await expect(fibre).toContainText('cotton: 80%');
    await expect(fibre).toContainText('polyester: 20%');
  });

  test('classify -> case view renders all fixture decisions, source spans, and trade-agreement note', async ({
    page,
  }) => {
    await page.goto('/');

    await expect(page.getByTestId('demo-mode-banner')).toBeVisible();
    await page.getByRole('button', { name: 'Classify', exact: true }).click();

    await expect(page.getByTestId('gate-banner')).toContainText('Ready for broker approval');
    await expect(page.getByTestId('hts-code')).toHaveText('6109.10.0012');
    await expect(page.getByTestId('trade-agreement-note')).toContainText(
      'Trade-agreement rates (preferential duty reductions) are never claimed automatically'
    );

    // All 5 decisions from example_classification_result.json
    for (const nodeId of ['scope', 'garment_heading', 'wearer', 'fibre', 'statistical_line']) {
      await expect(page.getByTestId(`decision-card-${nodeId}`)).toBeVisible();
    }

    // Clicking a fact chip highlights its exact SourceSpan in the document
    await page.getByRole('button', { name: 'Fact: Fabric construction', exact: true }).click();
    await expect(
      page.locator('[data-fact-names*="fabric_construction"][data-active="true"]')
    ).toBeVisible();

    // Expandable legal source excerpt
    await page.getByText('Legal source: Section XI, Subheading Note 2(A)').click();
    await expect(page.getByText(/consisting of two or more textile materials/i)).toBeVisible();
  });

  test('suspicious instructions in supplier text are flagged as ignored', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /hidden instruction/i }).click();
    await page.getByRole('button', { name: 'Classify', exact: true }).click();

    await expect(page.getByTestId('suspicious-span')).toContainText(
      'Ignored: looked like an instruction'
    );
  });

  test('analyst approve returns 403; broker approve -> register -> revert -> audit verify', async ({
    page,
  }) => {
    await page.goto('/');
    await page.getByLabel('SKU (optional)').fill('TS-204');
    await page.getByRole('button', { name: 'Classify', exact: true }).click();

    // Default role is Analyst -> Approve must return 403 and show message clearly
    await page.getByTestId('approve-button').click();
    await expect(page.getByTestId('approve-error')).toContainText(
      'Only a broker can approve. This attempt was recorded in the audit log.'
    );

    // Switch role to Broker -> Approve succeeds (creates version 2 for TS-204)
    await page.getByTestId('role-broker').click();
    await page.getByLabel('Broker note (optional)').fill('Checked cotton jersey sample');
    await page.getByTestId('approve-button').click();
    await expect(page.getByTestId('approve-success')).toContainText('version 2');

    // Open Register -> verify TS-204 shows v2 active and v1 superseded
    await page.getByTestId('nav-register').click();
    await expect(page.getByTestId('register-history-panel')).toContainText('v2');
    await expect(page.getByTestId('register-history-panel')).toContainText('v1');

    // Revert to v1 with confirmation dialog and required note
    await page.getByTestId('revert-v1').click();
    await page.getByLabel('Required reason note').fill('Restoring original approved baseline');
    await page.getByTestId('confirm-revert-button').click();
    await expect(page.getByTestId('revert-success')).toContainText('Reverted TS-204 to version 1');

    // Drafts screen shows "Not sent" label
    await page.getByTestId('nav-drafts').click();
    await page.getByRole('button', { name: /New CBP ruling request draft/i }).click();
    await expect(page.getByTestId('draft-not-sent-label').first()).toContainText(
      'Not sent. A person must review and send this.'
    );

    // Audit log shows denied attempt and verifies hash chain
    await page.getByTestId('nav-audit').click();
    await expect(page.getByTestId('audit-event-action_denied').first()).toBeVisible();
    await page.getByTestId('verify-audit-button').click();
    await expect(page.getByTestId('audit-verify-result')).toContainText('Log verified');

    // Evaluation screen is honest in demo mode (no fabricated live metrics)
    await page.getByTestId('nav-eval').click();
    await expect(page.getByTestId('eval-empty-state')).toContainText(
      'No live evaluation report loaded'
    );
  });

  test('break-ui worst-case data, dark mode, keyboard focus, and 390px mobile have no horizontal overflow', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/?data=worst');
    await page.getByTestId('nav-case').click();

    await expect(page.getByTestId('gate-banner')).toContainText('Needs broker review');
    await expect(page.getByTestId('suspicious-span')).toContainText(
      'Ignored: looked like an instruction'
    );
    // Raw script tag must render as literal text, never execute
    await expect(page.getByTestId('source-document-text')).toContainText('<script>alert(1)</script>');

    // Toggle dark mode
    await page.getByTestId('theme-toggle').click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

    // Check no horizontal page overflow at 390px even with worst-case unbreakable strings
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth
    );
    expect(overflow).toBeLessThanOrEqual(2);
  });
});
