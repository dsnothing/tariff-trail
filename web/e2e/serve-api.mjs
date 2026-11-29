import { spawn } from 'node:child_process';
import { resolve } from 'node:path';
const python = resolve('../.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const child = spawn(python, ['../tests/integration/test_review_api.py'], { stdio: 'inherit' });
child.on('exit', code => process.exit(code ?? 1));
process.on('SIGTERM', () => child.kill());
process.on('SIGINT', () => child.kill());
