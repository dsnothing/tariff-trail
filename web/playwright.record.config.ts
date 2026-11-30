import { defineConfig, devices } from '@playwright/test';

const externalServers = Boolean(process.env.REC_API && process.env.REC_UI);
const recApi = (process.env.REC_API || 'http://127.0.0.1:8792').replace(/\/+$/, '');
const recUi = (process.env.REC_UI || 'http://127.0.0.1:4182').replace(/\/+$/, '');

process.env.REC_API = recApi;
process.env.REC_UI = recUi;

export default defineConfig({
  testDir: './e2e',
  testMatch: 'record-workflow.spec.ts',
  timeout: 300_000,
  workers: 1,
  reporter: 'list',
  outputDir: './test-results-record',
  use: {
    baseURL: recUi,
    ...devices['Desktop Chrome'],
    viewport: { width: 1280, height: 800 },
    actionTimeout: 15_000,
    video: {
      mode: 'on',
      size: { width: 1280, height: 800 },
    },
    launchOptions: {
      slowMo: 350,
    },
  },
  ...(externalServers
    ? {}
    : {
        webServer: [
          {
            command: 'node e2e/serve-record-api.mjs',
            url: `${recApi}/openapi.json`,
            reuseExistingServer: false,
            timeout: 30_000,
          },
          {
            command: 'node e2e/serve-record-ui.mjs',
            url: recUi,
            reuseExistingServer: false,
            timeout: 60_000,
          },
        ],
      }),
});
