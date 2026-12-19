// Check the installed dependency tree against npm's committed and installed locks.
const fs = require('node:fs');
const path = require('node:path');

function current(root = __dirname) {
  try {
    const read = name => JSON.parse(fs.readFileSync(path.join(root, name), 'utf8'));
    const desired = read('package-lock.json');
    const installed = read('node_modules/.package-lock.json');
    const manifest = read('package.json');
    for (const field of ['dependencies', 'devDependencies', 'optionalDependencies']) {
      if (JSON.stringify(manifest[field] || {}) !== JSON.stringify(desired.packages[''][field] || {})) return false;
    }
    for (const [location, entry] of Object.entries(desired.packages)) {
      if (!location) continue;
      // These repository-local dependencies use registry packages, not links.
      if (!location.startsWith('node_modules/') || location.split('/').includes('..') || entry.link) return false;
      const actual = installed.packages[location];
      if (!actual || ['version', 'resolved', 'integrity'].some(field => actual[field] !== entry[field])) return false;
      if (read(path.join(location, 'package.json')).version !== entry.version) return false;
      if (!fs.statSync(path.join(root, location)).isDirectory()) return false;
    }
    return true;
  } catch {
    return false;
  }
}

if (require.main === module) {
  const ready = current();
  console.log(ready ? 'VS Code setup dependencies are already installed.' : 'Installing missing or changed VS Code setup dependencies.');
  process.exitCode = ready ? 0 : 1;
}

module.exports = { current };
