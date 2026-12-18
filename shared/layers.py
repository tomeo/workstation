#!/usr/bin/env python3
"""Run pinned shared/private setup layers after explicit apply, never during preview."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


class Native:
    def run(self, args, allowed=()):
        env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GH_PROMPT_DISABLED='1')
        env.setdefault('GIT_SSH_COMMAND', 'ssh -o BatchMode=yes')
        result = subprocess.run(args, encoding='utf-8', capture_output=True, env=env)
        if result.returncode not in (0, *allowed):
            raise RuntimeError(f'{Path(str(args[0])).name} failed ({result.returncode}); subsequent layers were not run')
        return result.stdout.strip()

    def stream(self, args):
        env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GH_PROMPT_DISABLED='1')
        env.setdefault('GIT_SSH_COMMAND', 'ssh -o BatchMode=yes')
        result = subprocess.run(args, env=env)
        if result.returncode:
            raise RuntimeError('Setup layer failed; subsequent personal configuration was not run')


def load():
    data = json.loads((ROOT / 'catalog/layers.json').read_text(encoding='utf-8'))
    if data['version'] != 1:
        raise ValueError('Unsupported layer catalog')
    for key in ['shared', 'personal']:
        item = data[key]
        if not re.fullmatch(r'git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git', item['repository']):
            raise ValueError('Setup sources must use GitHub SSH')
        if not re.fullmatch(r'[0-9a-f]{40}', item['revision']) or set(item['revision']) == {'0'}:
            raise ValueError('Setup sources must pin a reviewed commit')
        directory = Path(item['directory'])
        if directory.is_absolute() or '..' in directory.parts:
            raise ValueError('Setup checkout must be relative to home')
    return data


def prepare(item, home, native):
    target = home / item['directory']
    for path in [target, *target.parents]:
        if path == home:
            break
        if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
            raise ValueError('Refusing linked setup checkout')
    repo, revision = item['repository'], item['revision']
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        native.run(['git', 'clone', '--no-checkout', repo, str(target)])
        native.run(['git', '-C', str(target), 'checkout', '--detach', revision])
    else:
        if native.run(['git', '-C', str(target), 'rev-parse', '--show-toplevel']).replace('\\', '/').casefold() != target.as_posix().casefold():
            raise ValueError('Existing path is not the expected checkout')
        origin = native.run(['git', '-C', str(target), 'remote', 'get-url', 'origin'])
        if origin.removesuffix('.git') != repo.removesuffix('.git'):
            raise ValueError('Existing setup checkout has a different origin; preserving it')
        if native.run(['git', '-C', str(target), 'status', '--porcelain']):
            raise ValueError('Setup checkout has local changes; preserving it')
        current = native.run(['git', '-C', str(target), 'rev-parse', 'HEAD'])
        if current != revision:
            native.run(['git', '-C', str(target), 'fetch', repo, revision])
            # Only fast-forward; never reset, switch an existing branch or move a checkout.
            native.run(['git', '-C', str(target), 'merge', '--ff-only', revision])
    if native.run(['git', '-C', str(target), 'rev-parse', 'HEAD']) != revision:
        raise ValueError('Setup source differs from the reviewed revision; preserving newer/local work')
    return target


def manage(layer, command, home, native=None, data=None):
    data = data or load()
    item = data[layer]
    target = home / item['directory']
    print(f'{layer.title()} layer: {item["repository"]} at {item["revision"][:12]}')
    print(f'Checkout: {target}')
    if layer == 'shared':
        print('Installs/reuses shared apps and tools, clones declared repositories, synchronizes shared agent instructions/skills.')
        print('Requires existing GitHub/SSH authentication. Saved personal layers are ignored.')
        args = [sys.executable, str(target / 'scripts/integrate.py'), command]
        saved = home / '.ws-dev-env.json'
        config = json.loads(saved.read_text(encoding='utf-8-sig')) if saved.exists() else {}
        if not config.get('root'):
            args += ['--root', str(home / 'code/wesports')]
    else:
        print('Applies private Workbench files after shared instructions; conflicts stop without --replace.')
        args = [sys.executable, str(target / 'bootstrap.py'), command, '--after-shared']
    if command == 'plan':
        print('Preview only: no clone, fetch, authentication, upstream preview or installer is executed.')
        return 0
    native = native or Native()
    native.run(['gh', 'auth', 'status'])
    prepare(item, home, native)
    native.stream(args)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('layer', choices=['shared', 'personal'])
    parser.add_argument('command', choices=['plan', 'apply'], nargs='?', default='plan')
    args = parser.parse_args()
    try:
        return manage(args.layer, args.command, Path.home().resolve())
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print(f'Layer setup stopped: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
