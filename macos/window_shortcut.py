#!/usr/bin/env python3
"""Manage Cmd+< as the macOS shortcut that cycles windows of the frontmost app.

The shortcut is macOS's own "Move focus to next window" (symbolic hotkey 27).
Holding Shift as well cycles backwards. No extra app or administrator access is used.
"""
import argparse
import json
import os
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import uuid

DOMAIN = 'com.apple.symbolichotkeys'
HOTKEYS = 'AppleSymbolicHotKeys'
NEXT_WINDOW = '27'
OWNER = 'tomeo/workstation-window-shortcut'
COMMAND = 1 << 20
# '<' is character 60. On ISO keyboards, such as Swedish Apple keyboards, the
# '<' key left of Z sends virtual key code 50 (kVK_ANSI_Grave).
DESIRED = {'enabled': True, 'value': {'parameters': [60, 50, COMMAND], 'type': 'standard'}}
ACTIVATE = '/System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings'


def normalize(entry):
    """Return a comparable form of a hotkey entry, or None when macOS uses its default."""
    if entry is None:
        return None
    if not isinstance(entry, dict):
        raise ValueError('Unrecognized symbolic hotkey entry')
    value = entry.get('value', {})
    if not isinstance(value, dict):
        raise ValueError('Unrecognized symbolic hotkey value')
    parameters = value.get('parameters', [])
    if not isinstance(parameters, list) or not all(type(item) is int for item in parameters):
        raise ValueError('Unrecognized symbolic hotkey parameters')
    return {'enabled': bool(entry.get('enabled')),
            'value': {'parameters': parameters, 'type': value.get('type')}}


class Native:
    def command(self, *args, input=None, check=True):
        result = subprocess.run(args, input=input, capture_output=True, check=False, timeout=15)
        if check and result.returncode:
            details = '\n'.join(output.decode('utf-8', 'replace').strip()
                                for output in [result.stdout, result.stderr] if output and output.strip())
            raise RuntimeError(f'{shlex.join(args)} failed (exit {result.returncode})'
                               + (f':\n{details}' if details else ': no output from the command'))
        return result

    def domain(self):
        raw = self.command('/usr/bin/defaults', 'export', DOMAIN, '-').stdout
        data = plistlib.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict) or not isinstance(data.get(HOTKEYS, {}), dict):
            raise ValueError(f'Unrecognized {DOMAIN} preferences; nothing was changed')
        return data

    def entry(self):
        return self.domain().get(HOTKEYS, {}).get(NEXT_WINDOW)

    def set_entry(self, entry):
        data = self.domain()
        hotkeys = dict(data.get(HOTKEYS, {}))
        if entry is None:
            hotkeys.pop(NEXT_WINDOW, None)
        else:
            hotkeys[NEXT_WINDOW] = entry
        data[HOTKEYS] = hotkeys
        self.command('/usr/bin/defaults', 'import', DOMAIN, '-', input=plistlib.dumps(data))
        if normalize(self.entry()) != normalize(entry):
            raise RuntimeError('Shortcut readback did not match; window cycling is not verified')

    def activate(self):
        # Applies changed keyboard shortcuts to the current session without logging out.
        if not os.path.isfile(ACTIVATE):
            return False
        return self.command(ACTIVATE, '-u', check=False).returncode == 0


def state_path(home):
    return home / 'Library/Application Support/Workstation/window-shortcut-state.json'


def safe_path(path, home):
    for candidate in [path, *path.parents]:
        if candidate == home:
            break
        if candidate.is_symlink():
            raise ValueError(f'Refusing linked path: {candidate}')
        if candidate.exists() and candidate != path and not candidate.is_dir():
            raise ValueError(f'Parent is not a directory: {candidate}')
    if path.exists() and not path.is_file():
        raise ValueError(f'Not a regular file: {path}')


def load_state(home):
    path = state_path(home)
    safe_path(path, home)
    if not path.exists():
        return None
    saved = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(saved, dict) or saved.get('owner') != OWNER or saved.get('version') != 1 or 'previous' not in saved:
        raise ValueError('Unrecognized window shortcut backup state')
    normalize(saved['previous'])
    return saved


def save_state(home, previous):
    path = state_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_text(json.dumps({'owner': OWNER, 'version': 1, 'previous': previous}, indent=2) + '\n',
                             encoding='utf-8')
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def change(native, entry):
    native.set_entry(entry)
    if not native.activate():
        print('WARNING: Could not activate the shortcut in this session; log out and in to use it.')


def manage(command, home, native=None, force=False):
    if command == 'plan':
        print('Cmd+< -> Move focus to next window (Shift+Cmd+< cycles backwards).')
        print(f'Backup: {state_path(home)}. Restore with: python3 macos/window_shortcut.py restore')
        return 0
    saved = load_state(home)
    native = native or Native()
    current = native.entry()
    if command == 'doctor':
        valid = normalize(current) == DESIRED
        print('Cmd+< cycles windows of the frontmost app' if valid else 'Window shortcut needs attention')
        return 0 if valid else 1
    if command == 'restore':
        if saved is None:
            raise ValueError('No saved window shortcut state; nothing was changed')
        if normalize(current) == DESIRED:
            change(native, saved['previous'])
            print('Previous window shortcut restored.')
        else:
            print('The window shortcut was changed after setup; preserving the newer shortcut.')
        path = state_path(home)
        path.rename(path.with_name(path.name + '.restored-' + uuid.uuid4().hex))
        return 0
    if normalize(current) == DESIRED:
        if saved is None:
            save_state(home, current)
        print('Cmd+< already cycles windows of the frontmost app.')
        return 0
    if saved is not None and not force:
        print('WARNING: The window shortcut was changed after setup; preserving the local shortcut. '
              'Run python3 macos/window_shortcut.py apply --force to use Cmd+< again.')
        return 0
    if saved is None:
        save_state(home, current)
    change(native, DESIRED)
    print('Cmd+< now cycles windows of the frontmost app.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply', 'doctor', 'restore'])
    parser.add_argument('--force', action='store_true', help='Replace a shortcut changed after setup')
    args = parser.parse_args(argv)
    if args.command != 'plan' and (sys.platform != 'darwin' or os.geteuid() == 0):
        parser.error('Run as the signed-in macOS user, without sudo')
    try:
        return manage(args.command, Path.home().resolve(), force=args.force)
    except (OSError, ValueError, subprocess.SubprocessError, RuntimeError, plistlib.InvalidFileException) as error:
        print(f'Window shortcut configuration failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
