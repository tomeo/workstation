'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { parse } = require('jsonc-parser');
const { run, mergeSettings, settingsPath } = require('./setup.cjs');
const catalog = require('../../catalog/vscode-extensions.json');

function fixture(t) {
  const home = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'workstation-vscode-')));
  t.after(() => {
    assert.ok(home.startsWith(fs.realpathSync(os.tmpdir()) + path.sep));
    assert.ok(path.basename(home).startsWith('workstation-vscode-'));
    fs.rmSync(home, { recursive: true, force: true });
  });
  const target = settingsPath('darwin', home);
  const installed = new Set(['custom.keep-me']);
  const calls = [];
  const options = { home, platform: 'darwin', code(args) {
    calls.push(args);
    if (args[0] === '--list-extensions') return [...installed].join('\n');
    assert.equal(args[0], '--install-extension');
    installed.add(args[1]);
    return '';
  } };
  return { home, target, installed, calls, options };
}

test('JSONC edits retain comments, custom values, trailing commas and BOM', () => {
  const input = '\uFEFF{\r\n // Keep this comment\r\n "custom": {"nested": true,},\r\n "editor.fontSize": 20,\r\n}\r\n';
  const output = mergeSettings(input, { 'editor.fontSize': 11, 'files.eol': '\n' });
  assert.ok(output.startsWith('\uFEFF'));
  assert.ok(output.includes('// Keep this comment'));
  assert.ok(output.includes('"custom": {"nested": true,}'));
  assert.equal(parse(output.slice(1))['editor.fontSize'], 11);
  assert.equal(mergeSettings(output, { 'editor.fontSize': 11, 'files.eol': '\n' }), output);
});

test('invalid, nonobject and duplicate JSONC are refused', () => {
  for (const input of ['{"broken":', '[]', '{"x":1,"x":2}', '{"x":wrong}']) {
    assert.throws(() => mergeSettings(input, { x: 3 }));
  }
});

test('Windows uses Scoop portable/custom roots and otherwise standard AppData', t => {
  const f = fixture(t);
  const env = { APPDATA: path.join(f.home, 'roaming'), SCOOP: path.join(f.home, 'custom-scoop') };
  assert.equal(settingsPath('win32', f.home, env), path.join(env.APPDATA, 'Code/User/settings.json'));
  const data = path.join(env.SCOOP, 'apps/vscode/current/data');
  fs.mkdirSync(data, { recursive: true });
  assert.equal(settingsPath('win32', f.home, env), path.join(fs.realpathSync(data), 'user-data/User/settings.json'));
});

test('plan creates no files and never calls VS Code', t => {
  const f = fixture(t);
  run('plan', f.options);
  assert.deepEqual(fs.readdirSync(f.home), []);
  assert.deepEqual(f.calls, []);
});

test('apply backs up exact input; repeat skips writes and installed extensions; doctor detects drift', t => {
  const f = fixture(t);
  fs.mkdirSync(path.dirname(f.target), { recursive: true });
  const original = '{\n// User preference\n"custom.keep": true, "editor.fontSize": 30,\n}\n';
  fs.writeFileSync(f.target, original);
  run('apply', f.options);
  assert.ok(f.installed.has('custom.keep-me'));
  assert.equal(f.calls.filter(c => c[0] === '--install-extension').length, catalog.extensions.length);
  const backups = () => fs.readdirSync(path.dirname(f.target)).filter(n => n.includes('workstation-backup'));
  assert.equal(backups().length, 1);
  assert.equal(fs.readFileSync(path.join(path.dirname(f.target), backups()[0]), 'utf8'), original);
  const saved = fs.readFileSync(f.target, 'utf8');
  assert.ok(saved.includes('// User preference'));
  assert.equal(parse(saved)['custom.keep'], true);
  f.calls.length = 0;
  run('apply', f.options);
  assert.equal(backups().length, 1);
  assert.equal(fs.readFileSync(f.target, 'utf8'), saved);
  assert.equal(f.calls.filter(c => c[0] === '--install-extension').length, 0);
  assert.equal(run('doctor', f.options), 0);
  f.installed.delete(catalog.extensions[0]);
  assert.equal(run('doctor', f.options), 1);
});

test('malformed settings stop before extension installation', t => {
  const f = fixture(t);
  fs.mkdirSync(path.dirname(f.target), { recursive: true });
  fs.writeFileSync(f.target, '{bad');
  assert.throws(() => run('apply', f.options));
  assert.deepEqual(f.calls, []);
  assert.equal(fs.readFileSync(f.target, 'utf8'), '{bad');
});

test('CLI installation failure leaves settings intact', t => {
  const f = fixture(t);
  f.options.code = args => { if (args[0] === '--list-extensions') return ''; throw new Error('test failure'); };
  assert.throws(() => run('apply', f.options), /test failure/);
  assert.equal(fs.existsSync(f.target), false);
});

test('missing extension after successful install is reported', t => {
  const f = fixture(t);
  f.options.code = () => '';
  assert.throws(() => run('apply', f.options), /readback failed/);
  assert.equal(fs.existsSync(f.target), false);
});

test('concurrent settings edit is preserved', t => {
  const f = fixture(t);
  const originalCode = f.options.code;
  f.options.code = args => {
    if (args[0] === '--install-extension') {
      fs.mkdirSync(path.dirname(f.target), { recursive: true });
      fs.writeFileSync(f.target, '{"external":true}');
    }
    return originalCode(args);
  };
  assert.throws(() => run('apply', f.options), /Settings changed/);
  assert.equal(fs.readFileSync(f.target, 'utf8'), '{"external":true}');
});

test('linked settings directory is refused', t => {
  const f = fixture(t);
  const external = path.join(f.home, 'external');
  fs.mkdirSync(external);
  fs.mkdirSync(path.dirname(path.dirname(f.target)), { recursive: true });
  try { fs.symlinkSync(external, path.dirname(f.target), 'junction'); }
  catch (error) { if (error.code === 'EPERM') return t.skip('Host disallows links'); throw error; }
  assert.throws(() => run('apply', f.options), /Refusing linked/);
  assert.deepEqual(f.calls, []);
  assert.deepEqual(fs.readdirSync(external), []);
});
