// Build the UI pointing at REC_API (default http://127.0.0.1:8792), then serve on port 4182.
import { spawn } from 'node:child_process';

const apiBase = process.env.REC_API || 'http://127.0.0.1:8792';
const uiPort = process.env.REC_UI_PORT || '4182';
const vite = 'node_modules/vite/bin/vite.js';

const build = spawn(process.execPath, [vite, 'build'], {
  stdio: 'inherit',
  env: { ...process.env, VITE_API_BASE: apiBase },
});

build.on('exit', (code) => {
  if (code !== 0) process.exit(code ?? 1);
  const preview = spawn(
    process.execPath,
    [vite, 'preview', '--host', '127.0.0.1', '--port', uiPort, '--strictPort'],
    { stdio: 'inherit' }
  );
  preview.on('exit', (status) => process.exit(status ?? 1));
  process.on('SIGTERM', () => preview.kill());
  process.on('SIGINT', () => preview.kill());
});
