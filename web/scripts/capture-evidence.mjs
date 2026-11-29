import { chromium } from '@playwright/test';
import { spawn } from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(__dirname, '..');
const passName = process.argv[2] || 'pass-1';
const port = Number(process.argv[3] || 4174);
const baseUrl = `http://127.0.0.1:${port}`;
const outDir = path.resolve(webRoot, 'evidence', passName);

async function waitForServer(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 300));
  }
  throw new Error(`Timed out waiting for Vite dev server at ${url}`);
}

async function run() {
  await fs.mkdir(outDir, { recursive: true });
  const viteBin = path.resolve(webRoot, 'node_modules/vite/bin/vite.js');
  const server = spawn(process.execPath, [viteBin, '--host', '127.0.0.1', '--port', String(port)], {
    cwd: webRoot,
    stdio: 'ignore',
  });

  try {
    await waitForServer(baseUrl);
    const browser = await chromium.launch({ headless: true });
    const metrics = {};

    try {
      // 1. Desktop 1280x800 Light — Case View (Demo fixture)
      const desktop = await browser.newPage({ viewport: { width: 1280, height: 800 } });
      await desktop.goto(baseUrl, { waitUntil: 'networkidle' });
      await desktop.getByRole('button', { name: 'Classify', exact: true }).click();
      await desktop.getByTestId('hts-code').waitFor({ state: 'visible' });
      await desktop.getByRole('button', { name: 'Fact: Fabric construction', exact: true }).click();
      await desktop.evaluate(() => window.scrollTo(0, 0));
      await desktop.screenshot({ path: path.join(outDir, 'case-view-1280-light.png'), fullPage: true });

      metrics.desktopDemoOverflow = await desktop.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );

      // 2. Desktop 1280x800 Dark — Case View (Demo fixture)
      await desktop.getByTestId('theme-toggle').click();
      await desktop.evaluate(() => window.scrollTo(0, 0));
      await desktop.screenshot({ path: path.join(outDir, 'case-view-1280-dark.png'), fullPage: true });

      // 3. Desktop 1280x800 Light — break-ui Worst Case
      await desktop.getByTestId('theme-toggle').click();
      await desktop.getByTestId('breakui-worst').click();
      await desktop.evaluate(() => window.scrollTo(0, 0));
      await desktop.screenshot({ path: path.join(outDir, 'case-view-1280-worst.png'), fullPage: true });
      metrics.desktopWorstOverflow = await desktop.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );

      // 4. Mobile 390x844 Light — Case View (Demo fixture)
      const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
      await mobile.goto(baseUrl, { waitUntil: 'networkidle' });
      await mobile.getByRole('button', { name: 'Classify', exact: true }).click();
      await mobile.getByTestId('hts-code').waitFor({ state: 'visible' });
      await mobile.screenshot({ path: path.join(outDir, 'case-view-390-light.png'), fullPage: true });
      metrics.mobileDemoOverflow = await mobile.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );

      // 5. Mobile 390x844 Dark — break-ui Worst Case
      await mobile.getByTestId('breakui-worst').click();
      await mobile.getByTestId('theme-toggle').click();
      await mobile.screenshot({ path: path.join(outDir, 'case-view-390-worst-dark.png'), fullPage: true });
      metrics.mobileWorstOverflow = await mobile.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );

      await fs.writeFile(
        path.join(outDir, 'metrics.json'),
        JSON.stringify({ pass: passName, ...metrics }, null, 2),
        'utf8'
      );
      console.log(`Captured ${passName} evidence in ${outDir}:`, metrics);
    } finally {
      await browser.close();
    }
  } finally {
    server.kill();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
