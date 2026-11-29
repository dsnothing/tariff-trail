// Build with the API base in Vite's build environment, then serve that exact bundle.
import { spawn } from 'node:child_process';
const vite = 'node_modules/vite/bin/vite.js';
const build = spawn(process.execPath, [vite, 'build'], {
  stdio: 'inherit', env: { ...process.env, VITE_API_BASE: 'http://127.0.0.1:8769' },
});
build.on('exit', (code) => {
  if (code !== 0) process.exit(code ?? 1);
  const preview = spawn(process.execPath, [vite, 'preview', '--host', '127.0.0.1', '--port', '4173', '--strictPort'], { stdio: 'inherit' });
  preview.on('exit', (status) => process.exit(status ?? 1));
  process.on('SIGTERM', () => preview.kill());
  process.on('SIGINT', () => preview.kill());
});
