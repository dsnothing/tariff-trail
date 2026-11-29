import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testMatch: 'real-api.spec.ts',
  timeout: 30_000,
  workers: 1,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:4173', ...devices['Desktop Chrome'] },
  webServer: [
    { command: 'node e2e/serve-api.mjs', url: 'http://127.0.0.1:8769/openapi.json', reuseExistingServer: false },
    { command: 'node e2e/serve-real.mjs', url: 'http://127.0.0.1:4173', reuseExistingServer: false, timeout: 60_000 },
  ],
});
