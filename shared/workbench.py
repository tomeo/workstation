#!/usr/bin/env python3
"""Preview or apply the private Workbench setup that both bootstraps always install."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Private sources are fetched over HTTPS with the GitHub CLI's sign-in, so no SSH key is needed.
CREDENTIALS = ['-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential']


class AccessError(RuntimeError):
    """GitHub sign-in or repository access is missing; the rest of setup continues."""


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
    data = json.loads((ROOT / 'catalog/workbench.json').read_text(encoding='utf-8'))
    if data['version'] != 1:
        raise ValueError('Unsupported layer catalog')
    item = data
    if not re.fullmatch(r'git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git', item['repository']):
        raise ValueError('Setup sources must use GitHub SSH')
    if not re.fullmatch(r'[0-9a-f]{40}', item['revision']) or set(item['revision']) == {'0'}:
        raise ValueError('Setup sources must pin a reviewed commit')
    directory = Path(item['directory'])
    if directory.is_absolute() or '..' in directory.parts:
        raise ValueError('Setup checkout must be relative to home')
    return data


def slug(repository):
    match = re.fullmatch(r'(?:git@github\.com:|ssh://git@github\.com/|https://github\.com/)'
                         r'([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?', repository)
    return match.group(1).casefold() if match else None


def https(repository):
    return f'https://github.com/{slug(repository)}.git'


def network(native, args):
    try:
        return native.run(args)
    except RuntimeError as error:
        raise AccessError(str(error)) from error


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
        network(native, ['git', *CREDENTIALS, 'clone', '--no-checkout', https(repo), str(target)])
        native.run(['git', '-C', str(target), 'checkout', '--detach', revision])
    else:
        if native.run(['git', '-C', str(target), 'rev-parse', '--show-toplevel']).replace('\\', '/').casefold() != target.as_posix().casefold():
            raise ValueError('Existing path is not the expected checkout')
        origin = native.run(['git', '-C', str(target), 'remote', 'get-url', 'origin'])
        if slug(origin) != slug(repo):
            raise ValueError('Existing setup checkout has a different origin; preserving it')
        if native.run(['git', '-C', str(target), 'status', '--porcelain']):
            raise ValueError('Setup checkout has local changes; preserving it')
        current = native.run(['git', '-C', str(target), 'rev-parse', 'HEAD'])
        if current != revision:
            network(native, ['git', *CREDENTIALS, '-C', str(target), 'fetch', https(repo), revision])
            # Only fast-forward; never reset, switch an existing branch or move a checkout.
            native.run(['git', '-C', str(target), 'merge', '--ff-only', revision])
    if native.run(['git', '-C', str(target), 'rev-parse', 'HEAD']) != revision:
        raise ValueError('Setup source differs from the reviewed revision; preserving newer/local work')
    return target


def manage(command, home, native=None, data=None):
    item = data or load()
    target = home / item['directory']
    print(f'Private Workbench: {item["repository"]} at {item["revision"][:12]}')
    print(f'Checkout: {target}; local conflicts stop without --replace.')
    args = [sys.executable, str(target / 'bootstrap.py'), command]
    if command == 'plan':
        print('Preview only: no clone, fetch, authentication, upstream preview or installer is executed.')
        return 0
    native = native or Native()
    try:
        network(native, ['gh', 'auth', 'status'])
        prepare(item, home, native)
    except AccessError as error:
        print(f'WARNING: skipped private Workbench; GitHub access to {item["repository"]} could not be verified ({error}).', flush=True)
        print('Sign in to GitHub with: gh auth login', flush=True)
        print('Sign-in URL: https://github.com/login/device', flush=True)
        print('Then run setup again.', flush=True)
        return 0
    native.stream(args)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply'], nargs='?', default='plan')
    args = parser.parse_args()
    try:
        return manage(args.command, Path.home().resolve())
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print(f'Layer setup stopped: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
