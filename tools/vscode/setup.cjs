#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { isDeepStrictEqual } = require('node:util');
const ROOT = path.resolve(__dirname, '../..');

function safeTarget(target) {
  for (let item = target; ; item = path.dirname(item)) {
    let stat;
    try { stat = fs.lstatSync(item); } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    if (stat && (stat.isSymbolicLink() || (item === target ? !stat.isFile() : !stat.isDirectory()))) {
      throw new Error(`Refusing linked or invalid settings path: ${item}`);
    }
    if (path.dirname(item) === item) break;
  }
}

function settingsPath(platform, home, env = process.env) {
  if (platform === 'darwin') return path.join(home, 'Library/Application Support/Code/User/settings.json');
  if (platform !== 'win32') throw new Error('VS Code setup supports macOS and Windows only');
  const scoop = env.SCOOP || path.join(home, 'scoop');
  const portable = path.join(scoop, 'apps/vscode/current/data');
  // Scoop intentionally uses junctions for current/persisted data. Resolve that
  // provider-owned root, then reject links beneath it before editing settings.
  if (fs.existsSync(portable)) return path.join(fs.realpathSync(portable), 'user-data/User/settings.json');
  return path.join(env.APPDATA || path.join(home, 'AppData/Roaming'), 'Code/User/settings.json');
}

function mergeSettings(original, desired) {
  if (original.startsWith('\uFEFF')) return '\uFEFF' + mergeSettings(original.slice(1), desired);
  const { parseTree, getNodeValue, modify, applyEdits } = require('jsonc-parser');
  const errors = [];
  const input = original.trim() ? original : '{}\n';
  const tree = parseTree(input, errors, { allowTrailingComma: true });
  if (errors.length || !tree || tree.type !== 'object') throw new Error('Invalid settings JSONC; no settings changed');
  const keys = tree.children.map(property => property.children[0].value);
  if (new Set(keys).size !== keys.length) throw new Error('Duplicate settings keys; resolve before applying');
  const current = getNodeValue(tree);
  let result = input;
  for (const [key, value] of Object.entries(desired)) {
    if (Object.hasOwn(current, key) && isDeepStrictEqual(current[key], value)) continue;
    result = applyEdits(result, modify(result, [key], value, {
      formattingOptions: { insertSpaces: true, tabSize: 2, eol: input.includes('\r\n') ? '\r\n' : '\n' }
    }));
  }
  return result;
}

function codeCommand(platform) {
  const candidates = platform === 'darwin' ? [
    '/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code',
    path.join(os.homedir(), 'Applications/Visual Studio Code.app/Contents/Resources/app/bin/code')
  ] : [];
  return candidates.find(candidate => fs.existsSync(candidate)) || 'code';
}

function nativeCode(args) {
  const result = spawnSync(codeCommand(process.platform), args, {
    encoding: 'utf8', timeout: 180000, shell: process.platform === 'win32', windowsHide: true
  });
  if (result.error || result.status !== 0) throw new Error(`VS Code CLI failed (${args[0]}): ${result.error?.message || result.stderr || result.status}`);
  return result.stdout;
}

function run(command, options = {}) {
  if (!['plan', 'apply', 'doctor'].includes(command)) throw new Error('Usage: node tools/vscode/setup.cjs [plan|apply|doctor]');
  const platform = options.platform || process.platform;
  const home = options.home || os.homedir();
  const target = settingsPath(platform, home, options.env);
  const desired = JSON.parse(fs.readFileSync(path.join(ROOT, 'shared/vscode-settings.json'), 'utf8'));
  const catalog = JSON.parse(fs.readFileSync(path.join(ROOT, 'catalog/vscode-extensions.json'), 'utf8'));
  if (catalog.version !== 1 || !catalog.platforms.includes(platform === 'darwin' ? 'macos' : 'windows') ||
      new Set(catalog.extensions).size !== catalog.extensions.length ||
      catalog.extensions.some(id => !/^[a-z0-9][a-z0-9-]*\.[a-z0-9][a-z0-9._-]*$/i.test(id))) {
    throw new Error('Invalid extension catalog');
  }
  console.log(`VS Code settings: ${target}`);
  if (command === 'plan') {
    console.log(`Preview: merge ${Object.keys(desired).length} shared settings; install missing entries from ${catalog.extensions.length} extensions.`);
    console.log('Existing unrelated settings/extensions are preserved; modified settings receive a backup.');
    return 0;
  }
  safeTarget(target);
  const original = fs.existsSync(target) ? fs.readFileSync(target, 'utf8') : '';
  const merged = mergeSettings(original, desired);
  const code = options.code || nativeCode;
  const installed = options.settingsOnly ? [] : code(['--list-extensions']).trim().split(/\r?\n/).map(id => id.trim().toLowerCase());
  const missing = options.settingsOnly ? [] : catalog.extensions.filter(id => !installed.includes(id.toLowerCase()));
  if (command === 'doctor') {
    console.log(`Settings: ${original === merged ? 'OK' : 'drift'}; missing extensions: ${missing.length}`);
    return original === merged && missing.length === 0 ? 0 : 1;
  }
  for (const id of missing) {
    console.log(`Install extension: ${id}`);
    code(['--install-extension', id]);
  }
  if (missing.length) {
    const after = code(['--list-extensions']).trim().split(/\r?\n/).map(id => id.trim().toLowerCase());
    if (missing.some(id => !after.includes(id.toLowerCase()))) throw new Error('Extension installation readback failed');
  }
  if (original !== merged) {
    // Detect edits while extension installation was running before touching settings.
    safeTarget(target);
    if ((fs.existsSync(target) ? fs.readFileSync(target, 'utf8') : '') !== original) throw new Error('Settings changed during setup; retry after reviewing');
    fs.mkdirSync(path.dirname(target), { recursive: true });
    if (fs.existsSync(target)) {
      const backup = `${target}.workstation-backup-${crypto.randomUUID()}`;
      fs.copyFileSync(target, backup, fs.constants.COPYFILE_EXCL);
      console.log(`Backup: ${backup}`);
    }
    const temporary = `${target}.tmp-${crypto.randomUUID()}`;
    try {
      const mode = fs.existsSync(target) ? fs.statSync(target).mode & 0o777 : 0o600;
      fs.writeFileSync(temporary, merged, { flag: 'wx', mode });
      fs.renameSync(temporary, target);
    } finally {
      if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
    }
  }
  console.log('VS Code configuration applied.');
  return 0;
}

module.exports = { run, mergeSettings, settingsPath, safeTarget };
if (require.main === module) {
  try { process.exitCode = run(process.argv[2] || 'plan'); }
  catch (error) { console.error(error.message); process.exitCode = 1; }
}
