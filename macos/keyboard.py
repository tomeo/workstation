#!/usr/bin/env python3
# Workstation managed Caps Lock to Control.
"""Manage Caps Lock -> left Control using native hidutil and a user LaunchAgent."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import uuid

LABEL = 'dev.tomeo.workstation.caps-control'
OWNER = 'tomeo/workstation-caps-control'
SRC = 'HIDKeyboardModifierMappingSrc'
DST = 'HIDKeyboardModifierMappingDst'
CAPS = 0x700000039
CONTROL = 0x7000000E0
MAPPING = {SRC: CAPS, DST: CONTROL}
MARKER = '# Workstation managed Caps Lock to Control.'
KEYBOARDS = '{"PrimaryUsagePage":1,"PrimaryUsage":6}'


def normalize(value):
    if not isinstance(value, list):
        raise ValueError('Expected an array of key mappings')
    result = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError('Invalid key mapping')
        converted = dict(item)
        for field in [SRC, DST]:
            number = item[field]
            if isinstance(number, str):
                number = int(number, 16 if number.startswith('0x') else 10)
            if type(number) is not int:
                raise ValueError('Invalid key usage')
            converted[field] = number
        result.append(converted)
    return result


def caps_only(mappings):
    return [dict(m) for m in mappings if m[SRC] == CAPS]


def merge(mappings, caps):
    return [dict(m) for m in mappings if m[SRC] != CAPS] + caps


class Native:
    def __init__(self, allow_partial_caps=False):
        self.allow_partial_caps = allow_partial_caps
        self.partial_caps = False

    def command(self, *args, input=None, check=True):
        result = subprocess.run(args, input=input, text=True, capture_output=True,
                                check=False, timeout=15)
        if check and result.returncode:
            details = '\n'.join(output.strip() for output in [result.stdout, result.stderr] if output and output.strip())
            raise RuntimeError(f'{shlex.join(args)} failed (exit {result.returncode})'
                               + (f':\n{details}' if details else ': no output from the command'))
        return result

    def parse_mapping(self, raw):
        raw = raw.strip()
        if raw in ['(null)', 'null']:
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # hidutil prints an OpenStep property list, not necessarily JSON.
            try:
                converted = self.command('/usr/bin/plutil', '-convert', 'json', '-o', '-', '--', '-', input=raw).stdout
                data = json.loads(converted)
            except (RuntimeError, ValueError) as error:
                raise ValueError(f'Could not parse hidutil UserKeyMapping output {raw!r}:\n{error}') from error
        return normalize(data)

    def mappings(self):
        self.partial_caps = False
        raw = self.command('/usr/bin/hidutil', 'property', '--matching', KEYBOARDS,
                           '--get', 'UserKeyMapping').stdout.strip()
        lines = raw.splitlines()
        if not lines or not re.fullmatch(r'RegistryID\s+Key\s+Value', lines[0].strip()):
            return self.parse_mapping(raw)
        # Recent hidutil versions print a service table, with multiline plist values.
        values = []
        current = None
        for line in lines[1:]:
            row = re.fullmatch(r'\s*(?:0x)?[0-9a-fA-F]+\s+UserKeyMapping\s*(.*)', line)
            if row:
                if current is not None:
                    values.append(self.parse_mapping('\n'.join(current)))
                current = [row.group(1)]
            elif current is not None:
                current.append(line)
            elif line.strip():
                raise ValueError(f'Unrecognized hidutil keyboard service row: {line!r}')
        if current is not None:
            values.append(self.parse_mapping('\n'.join(current)))
        if not values:
            return []
        if any(value != values[0] for value in values[1:]):
            # An owned agent may encounter a newly connected, unmapped keyboard.
            # Reapply only when the other mappings agree and Caps is empty or ours.
            common = merge(values[0], [])
            if (self.allow_partial_caps and all(merge(value, []) == common and
                    caps_only(value) in [[], [MAPPING]] for value in values)):
                self.partial_caps = True
                return common + [MAPPING]
            raise ValueError('Keyboards have different UserKeyMapping values; existing device-specific mappings were preserved')
        return values[0]

    def set_mappings(self, mappings):
        self.command('/usr/bin/hidutil', 'property', '--matching', KEYBOARDS,
                     '--set', json.dumps({'UserKeyMapping': mappings}))
        if self.mappings() != mappings or self.partial_caps:
            raise RuntimeError('hidutil readback did not match; keyboard behavior is not verified')

    def loaded(self):
        return self.command('/bin/launchctl', 'print', f'gui/{os.getuid()}/{LABEL}', check=False).returncode == 0

    def unload(self):
        self.command('/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}')

    def load(self, agent):
        self.command('/bin/launchctl', 'bootstrap', f'gui/{os.getuid()}', str(agent))
        if not self.loaded():
            raise RuntimeError('LaunchAgent was not registered in the current GUI session')


def paths(home):
    support = home / 'Library/Application Support/Workstation'
    return support / 'caps-control.py', home / f'Library/LaunchAgents/{LABEL}.plist', support / 'caps-control-state.json'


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


def agent_data(home, helper):
    return plistlib.dumps({
        'Label': LABEL,
        'ProgramArguments': ['/usr/bin/env', 'python3', str(helper), 'run'],
        'EnvironmentVariables': {'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin'},
        'RunAtLoad': True,
        'StartInterval': 30,
        'ProcessType': 'Background',
        'StandardErrorPath': str(home / f'Library/Logs/{LABEL}.log'),
    }, sort_keys=True)


def validate_owned(home):
    helper, agent, state = paths(home)
    for path in [helper, agent, state]:
        safe_path(path, home)
    if helper.exists() and MARKER not in helper.read_text(encoding='utf-8'):
        raise ValueError('Existing helper is not managed by Workstation')
    if agent.exists():
        existing = plistlib.loads(agent.read_bytes())
        if existing.get('Label') != LABEL or existing.get('ProgramArguments') != ['/usr/bin/env', 'python3', str(helper), 'run']:
            raise ValueError('Existing LaunchAgent is not managed by Workstation')
    if state.exists():
        saved = json.loads(state.read_text(encoding='utf-8'))
        if saved.get('owner') != OWNER or saved.get('version') != 1:
            raise ValueError('Unrecognized keyboard backup state')
        previous = normalize(saved['previous_caps'])
        if any(m[SRC] != CAPS for m in previous):
            raise ValueError('Keyboard backup contains unrelated mappings')
        return previous
    return None


def write(path, content):
    if path.exists() and path.read_bytes() == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + '.backup-' + uuid.uuid4().hex))
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_bytes(content)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return True


def manage(command, home, native=None):
    helper, agent, state = paths(home)
    if command == 'plan':
        print('Caps Lock -> left Control; user LaunchAgent reapplies at login and every 30 seconds.')
        print(f'Agent: {agent}')
        print('Other active hidutil mappings are preserved. Restore with: python3 macos/keyboard.py restore')
        return 0
    previous = validate_owned(home)
    native = native or Native(allow_partial_caps=previous is not None)
    if command in ['run', 'doctor']:
        if previous is None:
            raise ValueError('No saved keyboard state; run apply first')
        current = native.mappings()
        if command == 'doctor':
            valid = (caps_only(current) == [MAPPING] and not getattr(native, 'partial_caps', False)
                     and native.loaded() and agent.exists() and agent.read_bytes() == agent_data(home, helper))
            print('Caps Lock -> Control is configured' if valid else 'Keyboard mapping/LaunchAgent needs attention')
            return 0 if valid else 1
        desired = merge(current, [MAPPING])
        if current != desired or getattr(native, 'partial_caps', False):
            native.set_mappings(desired)
        return 0
    if command == 'restore':
        if previous is None:
            raise ValueError('No saved keyboard state; nothing was changed')
        if native.loaded():
            native.unload()
        current = native.mappings()
        if caps_only(current) == [MAPPING]:
            native.set_mappings(merge(current, previous))
        else:
            print('Current Caps Lock mapping differs; preserving the newer mapping.')
        for path in [agent, helper]:
            if path.exists():
                path.unlink()
        state.rename(state.with_name(state.name + '.restored-' + uuid.uuid4().hex))
        print('Workstation keyboard agent removed; unrelated mappings preserved.')
        return 0
    log = home / f'Library/Logs/{LABEL}.log'
    safe_path(log, home)
    current = native.mappings()
    if previous is None:
        if helper.exists() or agent.exists():
            raise ValueError('Managed files exist without backup state; investigate before replacing')
        previous = caps_only(current)
        saved = {'owner': OWNER, 'version': 1, 'previous_caps': previous}
        write(state, (json.dumps(saved, indent=2) + '\n').encode('utf-8'))
    source = Path(__file__).read_bytes()
    changed = write(helper, source)
    changed = write(agent, agent_data(home, helper)) or changed
    log.parent.mkdir(parents=True, exist_ok=True)
    desired = merge(current, [MAPPING])
    if desired != current or getattr(native, 'partial_caps', False):
        native.set_mappings(desired)
    loaded = native.loaded()
    if changed and loaded:
        native.unload()
        loaded = False
    if not loaded:
        native.load(agent)
    print('Caps Lock -> Control applied and user LaunchAgent registered.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply', 'restore', 'run', 'doctor'])
    args = parser.parse_args(argv)
    if args.command != 'plan' and (sys.platform != 'darwin' or os.geteuid() == 0):
        parser.error('Run as the signed-in macOS user, without sudo')
    try:
        return manage(args.command, Path.home().resolve())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RuntimeError) as error:
        print(f'Keyboard configuration failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
