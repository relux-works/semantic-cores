// Stand-in for the installed Gemini CLI settings loader (dist/src/config/settings.js) used by the fake
// package in tests/test_pilot_t1.py. Same contract: system settings (GEMINI_CLI_SYSTEM_SETTINGS_PATH) merge
// last over user settings (~/.gemini/settings.json). The real loader is exercised by the installed-CLI test.
import fs from 'node:fs';
import path from 'node:path';

const read = (file) => { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return {}; } };

export function loadSettings() {
  const user = read(path.join(process.env.HOME, '.gemini', 'settings.json'));
  const system = process.env.GEMINI_CLI_SYSTEM_SETTINGS_PATH ? read(process.env.GEMINI_CLI_SYSTEM_SETTINGS_PATH) : {};
  return { merged: { ...user, ...system, experimental: { ...(user.experimental || {}), ...(system.experimental || {}) } } };
}
