import { test, expect } from '@playwright/test';

test('mock approval requires current identity, ready gate and bound SKU', async ({ page }) => {
  await page.goto('/');
  const statuses = await page.evaluate(async () => {
    // Use the same mock module as the app, without adding production test controls.
    // @ts-expect-error Vite serves source modules in this dev-only suite.
    const { mockStore: store } = await import('/src/mocks/mockStore.ts');
    const broker = { actor: 'test broker', role: 'broker' };
    const analyst = { actor: 'test analyst', role: 'analyst' };
    const cid = store.createCase({ text: 'cotton jersey tee', sku: 'MOCK-GATE' }, analyst).case_id;
    const result = store.classifyCase(cid, analyst);
    const req = { sku: 'MOCK-GATE', expected_result_created_at: result.created_at };
    const status = (body: unknown, auth = broker) => {
      try { store.approveCase(cid, body, auth); return 200; } catch (error) { return (error as { status: number }).status; }
    };
    const out = [status({ sku: req.sku }), status({ ...req, expected_result_created_at: '2026-11-29T12:00:00' }), status({ ...req, expected_result_created_at: '2000-01-01T00:00:00Z' }), status({ ...req, sku: 'REDIRECT' }), status(req, analyst)];
    // Reproduce a held classification that still contains a code (the reported mock defect).
    store.cases.get(cid).result.gate = 'needs_broker_review';
    out.push(status(req));
    store.cases.get(cid).result.gate = 'ready_for_approval';
    out.push(status(req));
    store.overrideFact(cid, 'thermal', { value: null, note: 'Unknown' }, analyst);
    out.push(status(req));
    return out;
  });
  expect(statuses).toEqual([422, 422, 409, 409, 403, 409, 200, 409]);
});
