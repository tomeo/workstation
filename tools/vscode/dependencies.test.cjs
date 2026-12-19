const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { current } = require('./dependencies.cjs');

test('dependency check reuses matching locks and detects missing or changed packages', t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'workstation-dependencies-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const write = (name, value) => {
    const target = path.join(root, name);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, JSON.stringify(value));
  };
  const manifest = { dependencies: { example: '1.0.0' } };
  const entry = { version: '1.0.0', resolved: 'https://example.test/1.tgz', integrity: 'fixture' };
  const lock = { packages: { '': manifest, 'node_modules/example': entry } };
  write('package.json', manifest);
  write('package-lock.json', lock);
  assert.equal(current(root), false);
  write('node_modules/.package-lock.json', lock);
  write('node_modules/example/package.json', { version: '1.0.0' });
  const before = fs.statSync(path.join(root, 'node_modules/example/package.json')).mtimeMs;
  assert.equal(current(root), true);
  assert.equal(current(root), true);
  assert.equal(fs.statSync(path.join(root, 'node_modules/example/package.json')).mtimeMs, before);
  write('node_modules/example/package.json', { version: '0.9.0' });
  assert.equal(current(root), false);
  write('node_modules/example/package.json', { version: '1.0.0' });
  lock.packages['node_modules/example'] = { ...entry, integrity: 'new-fixture' };
  write('package-lock.json', lock);
  assert.equal(current(root), false);
  write('node_modules/.package-lock.json', lock);
  assert.equal(current(root), true);
  write('package.json', { dependencies: { example: '2.0.0' } });
  assert.equal(current(root), false);
});
