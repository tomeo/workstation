#!/usr/bin/env python3
"""Merge portable Codex and Claude Code user defaults (Python 3.11+)."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib
import uuid

ROOT = Path(__file__).resolve().parents[1]
START = '# >>> tomeo/workstation agent defaults >>>\n'
END = '# <<< tomeo/workstation agent defaults <<<\n'
STATE = '.config/workstation/agent-config.json'
spec = importlib.util.spec_from_file_location('workstation_files', ROOT / 'setup.py')
files = importlib.util.module_from_spec(spec)
spec.loader.exec_module(files)


def read(home, name):
    path = files.checked_target(home, name)
    if path.exists() and not path.is_file():
        raise ValueError(f'Expected a regular file: {name}')
    return path.read_text(encoding='utf-8-sig') if path.exists() else None


def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def json_object(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON configuration key; preserving the file')
            result[key] = value
        return result
    result = json.loads(text, object_pairs_hook=unique)
    if not isinstance(result, dict):
        raise ValueError('Configuration must be an object')
    return result


def defaults():
    codex = tomllib.loads((ROOT / 'shared/codex/config.toml').read_text(encoding='utf-8'))
    claude = json_object((ROOT / 'shared/claude/settings.json').read_text(encoding='utf-8'))
    validate_defaults(codex, tables=True)
    if 'default_permissions' in codex or 'permissions' in codex:
        raise ValueError('Workstation Codex defaults must use legacy sandbox settings only')
    validate_defaults(claude)
    return codex, claude


def validate_defaults(data, tables=False):
    if not isinstance(data, dict) or not data:
        raise ValueError('Agent defaults must be a nonempty object')
    for key, value in data.items():
        if not key.isascii() or not key.replace('_', '').isalnum():
            raise ValueError('Agent defaults require simple ASCII keys')
        if tables and isinstance(value, dict):
            validate_defaults(value, tables=True)
        elif type(value) not in (str, bool, int):
            raise ValueError('Agent defaults require string, boolean or integer values')


def toml_value(value):
    # Inline tables keep the following user's root keys in their original scope.
    if isinstance(value, dict):
        return '{ ' + ', '.join(f'{key} = {toml_value(item)}' for key, item in value.items()) + ' }'
    return json.dumps(value, ensure_ascii=False)


def legacy_permissions(text, desired):
    """Retire only the built-in workspace selector; retain its text as comments."""
    if not {'sandbox_mode', 'sandbox_workspace_write'} & desired.keys():
        return text
    data = tomllib.loads(text)
    profiles = data.get('profiles', {})
    if ('permissions' in data or (isinstance(profiles, dict) and any(
            isinstance(profile, dict) and {'default_permissions', 'permissions'} & profile.keys()
            for profile in profiles.values()))):
        raise ValueError('Custom or named Codex permission profiles need manual migration; no files changed')
    if 'default_permissions' not in data:
        return text
    if data['default_permissions'] != ':workspace':
        raise ValueError('Only default_permissions = ":workspace" can be migrated automatically; no files changed')
    expected = {key: value for key, value in data.items() if key != 'default_permissions'}
    lines = text.splitlines(keepends=True)
    key = re.compile(r'''^[ \t]*(?:default_permissions|"default_permissions"|'default_permissions')[ \t]*=''')
    for start, line in enumerate(lines):
        if not key.match(line):
            continue
        # Check the parsed result rather than assuming a match is outside a table
        # or multiline string. Multiline TOML string assignments are also valid.
        for end in range(start + 1, len(lines) + 1):
            retired = ''.join('# ' + part for part in lines[start:end])
            if not retired.endswith('\n'):
                retired += '\n'
            replacement = '# Workstation: replaced workspace profile selection with sandbox settings.\n' + retired
            candidate = ''.join(lines[:start]) + replacement + ''.join(lines[end:])
            try:
                matches = tomllib.loads(candidate) == expected
            except tomllib.TOMLDecodeError:
                matches = False
            if matches:
                print('MIGRATE .codex/config.toml: retire default_permissions in favor of sandbox settings')
                return candidate
    raise ValueError('Unsupported default_permissions syntax; migrate it manually; no files changed')


def codex_config(original, desired, baseline):
    text = original or ''
    tomllib.loads(text)
    old_block = ''
    if START in text or END in text:
        if not text.startswith(START) or text.count(START) != 1 or text.count(END) != 1:
            raise ValueError('Malformed Codex managed block; preserving configuration')
        body, text = text[len(START):].split(END)
        old_block = START + body + END
    previous_text = text
    text = legacy_permissions(text, desired)
    existing = tomllib.loads(text)
    # Values in an older managed block are still installed configuration. Count
    # them when deciding which required values need to be appended below.
    configured = tomllib.loads(original) if old_block else existing
    selected = {key: value for key, value in desired.items() if key not in configured}
    for key in desired.keys() & existing.keys():
        print(f'KEEP .codex/config.toml: existing {key}')
    block = ''
    if selected:
        body = ''.join(f'{key} = {toml_value(value)}\n' for key, value in selected.items())
        block = START + body + END
    # A matching block can be adopted after an interrupted apply before state was saved.
    if old_block and old_block != block:
        block_edited = baseline is not None and fingerprint(old_block) != baseline
        if (text != previous_text and block_edited) or {'permissions'} & tomllib.loads(original).keys():
            raise ValueError('Cannot migrate permission selection with an edited Codex managed block; no files changed')
        # Keep existing model and reasoning values, while adding newly required
        # sandbox values. The managed block is policy, not a model preference.
        print('KEEP .codex/config.toml: preserve local preferences; merge required sandbox values')
        body = block[len(START):-len(END)] if block else ''
        block = old_block[:-len(END)] + body + END
        return block + text, fingerprint(block), False
    if old_block:
        return old_block + text, fingerprint(old_block), False
    result = block + text
    parsed = tomllib.loads(result)
    if ({'sandbox_mode', 'sandbox_workspace_write'} & parsed.keys() and
            {'default_permissions', 'permissions'} & parsed.keys()):
        raise ValueError('Mixed Codex permission systems are not supported; no files changed')
    if any(parsed.get(key) != value for key, value in existing.items()):
        raise ValueError('Codex merge would change unrelated configuration')
    return result, fingerprint(block) if block else None, False


def claude_config(original, desired, baseline):
    data = json_object(original) if original is not None else {}
    saved = {}
    changed = False
    drift = False
    # Removed defaults are relinquished; existing user values are never deleted.
    for key, value in desired.items():
        if key not in data or (key in baseline and data[key] == baseline[key]):
            changed |= key not in data or data[key] != value
            data[key] = value
            saved[key] = value
        elif data[key] == value:
            saved[key] = value
        else:
            print(f'KEEP .claude/settings.json: existing {key}')
            if key in baseline:
                saved[key] = baseline[key]
                drift = True
    result = json.dumps(data, ensure_ascii=False, indent=2) + '\n' if changed or original is None else original
    return result, saved, drift


def write(home, name, text):
    path = files.checked_target(home, name)
    if path.exists():
        backup = path.with_name(path.name + '.workstation-backup-' + uuid.uuid4().hex)
        shutil.copy2(path, backup)
        print(f'BACKUP {backup}')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_text(text, encoding='utf-8', newline='\n')
        temporary.replace(path)
        if path.read_text(encoding='utf-8') != text:
            raise OSError(f'Configuration readback failed: {name}')
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply', 'doctor'], nargs='?', default='plan')
    parser.add_argument('--home', type=Path, default=Path.home())
    args = parser.parse_args(argv)
    try:
        if os.environ.get('CODEX_HOME') or os.environ.get('CLAUDE_CONFIG_DIR'):
            raise ValueError('Custom CODEX_HOME/CLAUDE_CONFIG_DIR is not supported; no configuration changed')
        home = args.home.expanduser().resolve()
        if not home.is_dir():
            raise ValueError('--home must be an existing directory')
        codex, claude = defaults()
        raw_state = read(home, STATE)
        state = json_object(raw_state) if raw_state is not None else {'version': 1, 'codex_block': None, 'claude': {}}
        if (state.get('version') != 1 or 'codex_block' not in state or
                not isinstance(state.get('claude'), dict) or
                (state.get('codex_block') is not None and
                 (not isinstance(state['codex_block'], str) or len(state['codex_block']) != 64 or
                  any(c not in '0123456789abcdef' for c in state['codex_block'])))):
            raise ValueError('Invalid agent configuration baseline; preserving files')
        # Preflight both files and state before making any changes.
        old_codex = read(home, '.codex/config.toml')
        old_claude = read(home, '.claude/settings.json')
        new_codex, block_hash, codex_drift = codex_config(old_codex, codex, state['codex_block'])
        new_claude, saved, claude_drift = claude_config(old_claude, claude, state['claude'])
        changes = []
        for name, old, new in [('.codex/config.toml', old_codex, new_codex),
                               ('.claude/settings.json', old_claude, new_claude)]:
            print(f'{"OK" if old == new else "UPDATE" if old is not None else "CREATE"} {name}')
            if old != new:
                changes.append((name, new))
        new_state = json.dumps({'version': 1, 'codex_block': block_hash, 'claude': saved}, indent=2) + '\n'
        if args.command == 'apply':
            for name, content in changes:
                write(home, name, content)
            if raw_state != new_state:
                write(home, STATE, new_state)
        return int(args.command == 'doctor' and bool(changes or codex_drift or claude_drift))
    except (OSError, ValueError) as error:
        # Parser errors may contain private configuration values. Do not echo them.
        if isinstance(error, (tomllib.TOMLDecodeError, json.JSONDecodeError)):
            print('Invalid agent configuration syntax; preserving files', file=sys.stderr)
        else:
            print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
