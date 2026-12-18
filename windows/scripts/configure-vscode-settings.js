// Compatibility entry point: only merge shared settings, without installing extensions.
try {
  process.exitCode = require('../../tools/vscode/setup.cjs').run('apply', { settingsOnly: true });
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
