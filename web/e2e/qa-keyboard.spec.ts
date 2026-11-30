import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const QA_OUT_DIR = path.join(REPO_ROOT, 'evidence', 'submission', 'qa');

async function assertFocusedElementVisible(page: Page) {
  const info = await page.evaluate(() => {
    const el = document.activeElement as HTMLElement | null;
    if (!el || el === document.body || el === document.documentElement) {
      return { tag: 'BODY', hasFocusRing: false, rect: null };
    }
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    const outlineWidth = parseFloat(style.outlineWidth || '0');
    const hasOutline = style.outlineStyle !== 'none' && outlineWidth > 0;
    const hasShadow = style.boxShadow !== 'none' && style.boxShadow.length > 0;
    return {
      tag: el.tagName,
      text: (el.textContent || el.getAttribute('aria-label') || el.id || '').trim().slice(0, 40),
      hasFocusRing: hasOutline || hasShadow,
      rect: { w: rect.width, h: rect.height },
    };
  });
  expect(info.tag).not.toBe('BODY');
  expect(info.rect?.w ?? 0).toBeGreaterThan(0);
  expect(info.rect?.h ?? 0).toBeGreaterThan(0);
  expect(info.hasFocusRing, `Expected visible focus ring on ${info.tag} (${info.text})`).toBe(true);
  return info;
}

async function tabUntilSelector(page: Page, selector: string, maxTabs = 60): Promise<boolean> {
  for (let i = 0; i < maxTabs; i += 1) {
    await page.keyboard.press('Tab');
    const matched = await page.evaluate((sel) => {
      const el = document.activeElement;
      return Boolean(el && el.matches(sel));
    }, selector);
    if (matched) return true;
  }
  return false;
}

async function assertNoHorizontalOverflow(page: Page, label: string) {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `${label}: horizontal overflow (${metrics.scrollWidth}px > ${metrics.clientWidth}px)`
  ).toBeLessThanOrEqual(metrics.clientWidth + 1);
}

test.describe('Card A9 Keyboard & Visual QA', () => {
  test('keyboard-only walk: Tab order, visible focus, Enter/Space, no traps across main actions', async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on('pageerror', (err) => errors.push(err.message));

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/');

    // 1. Tab through header controls (Role switcher, Theme toggle, Primary nav tabs)
    expect(await tabUntilSelector(page, '[data-testid="role-analyst"]', 20)).toBe(true);
    await assertFocusedElementVisible(page);

    expect(await tabUntilSelector(page, '[data-testid="role-broker"]', 10)).toBe(true);
    await assertFocusedElementVisible(page);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('role-broker')).toHaveAttribute('aria-pressed', 'true');

    expect(await tabUntilSelector(page, '[data-testid="theme-toggle"]', 10)).toBe(true);
    await assertFocusedElementVisible(page);

    expect(await tabUntilSelector(page, '[data-testid="nav-new"]', 10)).toBe(true);
    await assertFocusedElementVisible(page);

    // 2. New case screen: reach mode tabs and test ArrowRight / ArrowLeft keyboard navigation
    expect(await tabUntilSelector(page, '[data-testid="mode-text"]', 30)).toBe(true);
    await assertFocusedElementVisible(page);
    await page.keyboard.press('ArrowRight');
    await expect(page.getByTestId('mode-file')).toBeFocused();
    await expect(page.getByTestId('panel-file')).toBeVisible();
    await page.keyboard.press('ArrowRight');
    await expect(page.getByTestId('mode-url')).toBeFocused();
    await expect(page.getByTestId('panel-url')).toBeVisible();
    await page.keyboard.press('ArrowLeft');
    await page.keyboard.press('ArrowLeft');
    await expect(page.getByTestId('mode-text')).toBeFocused();

    // Reach Classify submit button via Tab and activate with Enter
    expect(await tabUntilSelector(page, 'button[type="submit"]', 25)).toBe(true);
    await assertFocusedElementVisible(page);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('gate-banner')).toBeVisible();

    // 3. Case view: Tab to approve button, approve via keyboard, and test fact row Space activation
    await page.getByTestId('nav-case').focus();
    expect(await tabUntilSelector(page, '[data-testid="approve-button"]', 30)).toBe(true);
    await assertFocusedElementVisible(page);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('approve-success')).toBeVisible();

    // Fact row keyboard toggle (Space)
    const firstFact = page.locator('.fact-row').first();
    await firstFact.focus();
    await assertFocusedElementVisible(page);
    await page.keyboard.press('Space');
    await expect(firstFact).toHaveClass(/fact-row-active/);
    await page.keyboard.press('Space');
    await expect(firstFact).not.toHaveClass(/fact-row-active/);

    // 4. Navigate to Drafts, Register, Audit log, Evaluation via keyboard Enter on nav tabs
    for (const navId of ['nav-drafts', 'nav-register', 'nav-audit', 'nav-eval'] as const) {
      await page.getByTestId(navId).focus();
      await assertFocusedElementVisible(page);
      await page.keyboard.press('Enter');
      await expect(page.getByTestId(navId)).toHaveAttribute('aria-current', 'page');
    }

    // 4b. Register revert modal: opening focuses reason textarea, Escape closes cleanly
    await page.getByTestId('nav-register').focus();
    await page.keyboard.press('Enter');
    const revertBtn = page.getByTestId('revert-v1');
    if (await revertBtn.isVisible()) {
      await revertBtn.focus();
      await assertFocusedElementVisible(page);
      await page.keyboard.press('Enter');
      await expect(page.locator('#revert-note-input')).toBeFocused();
      await page.keyboard.press('Escape');
      await expect(page.locator('#revert-note-input')).toHaveCount(0);
    }

    // 5. Audit log verify button reachable & operable via keyboard
    await page.getByTestId('nav-audit').focus();
    await page.keyboard.press('Enter');
    expect(await tabUntilSelector(page, '[data-testid="verify-audit-button"]', 25)).toBe(true);
    await assertFocusedElementVisible(page);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('audit-verify-result')).toContainText('Log verified');

    // 6. Verify no keyboard trap on continuous Tab walk (returns distinct elements, never stuck)
    const seen = new Set<string>();
    let stuckCount = 0;
    let prevSig = '';
    for (let i = 0; i < 15; i += 1) {
      await page.keyboard.press('Tab');
      const sig = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement | null;
        return el ? `${el.tagName}:${el.getAttribute('data-testid') || el.id || el.textContent?.slice(0, 20)}` : 'NONE';
      });
      if (sig === prevSig) stuckCount += 1;
      prevSig = sig;
      seen.add(sig);
    }
    expect(seen.size).toBeGreaterThan(3);
    expect(stuckCount).toBeLessThan(3);
    expect(errors).toEqual([]);
  });

  test('visual & responsive QA screenshots at 1280px and 375px + break-ui worst-case check', async ({
    page,
  }) => {
    fs.mkdirSync(QA_OUT_DIR, { recursive: true });
    const errors: string[] = [];
    page.on('pageerror', (err) => errors.push(err.message));

    const captureBoth = async (name: string) => {
      await page.setViewportSize({ width: 1280, height: 800 });
      await assertNoHorizontalOverflow(page, `${name} @1280`);
      await page.screenshot({
        path: path.join(QA_OUT_DIR, `${name}-1280.png`),
        fullPage: true,
      });

      await page.setViewportSize({ width: 375, height: 812 });
      await assertNoHorizontalOverflow(page, `${name} @375`);
      await page.screenshot({
        path: path.join(QA_OUT_DIR, `${name}-375.png`),
        fullPage: true,
      });

      await page.setViewportSize({ width: 1280, height: 800 });
    };

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/');

    // 1. New case
    await captureBoth('01-new-case');

    // Classify default fixture & approve as Broker so Register and Audit have rich content
    await page.getByTestId('role-broker').click();
    await page.getByRole('button', { name: 'Classify', exact: true }).click();
    await expect(page.getByTestId('gate-banner')).toBeVisible();

    // 2. Case view
    await captureBoth('02-case-view');

    // Approve to populate Register + Audit
    await page.getByTestId('approve-button').click();
    await expect(page.getByTestId('approve-success')).toBeVisible();

    // 3. Drafts
    await page.getByTestId('nav-drafts').click();
    await page.getByRole('button', { name: /New supplier email draft/i }).click();
    await expect(page.getByTestId('draft-not-sent-label').first()).toBeVisible();
    await captureBoth('03-drafts');

    // 4. Register
    await page.getByTestId('nav-register').click();
    await expect(page.getByTestId('register-history-panel')).toBeVisible();
    await captureBoth('04-register');

    // 5. Audit log
    await page.getByTestId('nav-audit').click();
    await page.getByTestId('verify-audit-button').click();
    await expect(page.getByTestId('audit-verify-result')).toBeVisible();
    await captureBoth('05-audit-log');

    // 6. Evaluation
    await page.getByTestId('nav-eval').click();
    await expect(page.getByTestId('eval-empty-state')).toBeVisible();
    await captureBoth('06-evaluation');

    // 7. break-ui worst-case check at 375px (dev mode ?data=worst)
    await page.goto('/?data=worst');
    await page.getByTestId('nav-case').click();
    await page.setViewportSize({ width: 375, height: 812 });
    await assertNoHorizontalOverflow(page, '07-case-view-worst @375');
    await page.screenshot({
      path: path.join(QA_OUT_DIR, '07-case-view-worst-375.png'),
      fullPage: true,
    });

    expect(errors).toEqual([]);
  });
});
