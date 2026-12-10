// Run a repository Python script with the platform's Python launcher.
// Windows installs `python` (and `py`), not `python3`, so npm scripts that
// hard-code `python3` fail there.
import { spawnSync } from 'node:child_process';
import process from 'node:process';

const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const result = spawnSync(python, process.argv.slice(2), { stdio: 'inherit' });
if (result.error) {
  console.error(`Could not start ${python}: ${result.error.message}`);
  process.exit(1);
}
process.exit(result.status ?? 1);
