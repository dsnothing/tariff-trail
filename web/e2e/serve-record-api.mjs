import { spawn } from 'node:child_process';
import { resolve } from 'node:path';

const python = resolve('../.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const child = spawn(python, ['e2e/record_api_server.py'], {
  stdio: 'inherit',
  env: { ...process.env, TT_RECORD_API_PORT: '8792' },
});

child.on('exit', (code) => process.exit(code ?? 1));
process.on('SIGTERM', () => child.kill());
process.on('SIGINT', () => child.kill());
