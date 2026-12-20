#!/usr/bin/env python3
"""Install the catalog's isolated Python CLIs and managed npm channels."""
import json
import importlib.util
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workstation_catalog', ROOT / 'tools/render_catalog.py')
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)

MARKER = 'Workstation Python CLI'
OWNER = 'tomeo/workstation-cli'


def save_text(path, content, executable=False):
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_text(content, encoding='utf-8', newline='\n')
        if executable:
            temporary.chmod(0o755)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def save_state(path, data):
    save_text(path, json.dumps(data) + '\n')


def safe_path(path, home):
    for candidate in [path, *path.parents]:
        if candidate == home:
            break
        attributes = getattr(candidate.lstat(), 'st_file_attributes', 0) if candidate.exists() else 0
        if candidate.is_symlink() or attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0):
            raise ValueError(f'Refusing linked CLI path: {candidate}')


class Native:
    def which(self, command):
        return shutil.which(command)

    def run(self, args):
        capture = '--version' in args or (len(args) > 1 and args[0] == 'gh' and args[1] == 'api')
        options = dict(capture_output=True, text=True, errors='replace') if capture else {}
        result = subprocess.run([str(arg) for arg in args], stdin=subprocess.DEVNULL,
                                timeout=30 if capture else 600, **options)
        if result.returncode:
            details = ('\n'.join((result.stdout + '\n' + result.stderr).splitlines()[-30:])
                       if capture else 'See the command output above for the original error.')
            raise RuntimeError(f'{Path(str(args[0])).name} failed (exit {result.returncode}):\n{details}')
        return result.stdout.strip() if capture else ''

    def archive(self, repository, path):
        with path.open('wb') as stream:
            result = subprocess.run(['gh', 'api', f'repos/{repository}/zipball'], stdout=stream,
                                    stderr=subprocess.PIPE, timeout=180)
        if result.returncode:
            raise RuntimeError('Authenticated GitHub archive download failed; log in and run setup again')


def install_npm(target, native):
    command, version = target['command'], target['version']
    existing = native.which(command)
    if existing:
        if version == 'latest' or native.run([existing, '--version']).split('.')[0] == version:
            print(f'Already installed: {command}', flush=True)
            return
    npm = native.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not npm:
        raise ValueError('npm is missing; install Node.js first')
    print(f"Installing {target['package']}@{version}", flush=True)
    native.run([npm, 'install', '--global', target['package'] + '@' + version])
    installed = native.which(command)
    if not installed or (version != 'latest' and native.run([installed, '--version']).split('.')[0] != version):
        raise RuntimeError(f'{command} installation readback failed; review command availability on PATH')


def install_python(target, home, platform, native):
    package, command = target['package'], target['command']
    root = home / '.local/share/workstation/python-tools' / package
    state = root / '.workstation.json'
    scripts = root / ('Scripts' if platform == 'windows' else 'bin')
    entry = scripts / (command + '.exe' if platform == 'windows' else command)
    wrapper = home / 'bin' / (command + '.cmd' if platform == 'windows' else command)
    for path in [root, state, entry, wrapper]:
        safe_path(path, home)
    owned_wrapper = False
    if wrapper.is_file():
        with wrapper.open('rb') as stream:
            owned_wrapper = MARKER.encode() in stream.read(256)
    existing = native.which(command)
    if existing and not owned_wrapper:
        print(f'Already available: {command}; keeping its existing installation', flush=True)
        return True
    expected = {'owner': OWNER, 'package': package, 'repository': target['repository']}
    saved = json.loads(state.read_text(encoding='utf-8')) if state.is_file() else None
    if root.exists() and (not isinstance(saved, dict) or any(saved.get(key) != value for key, value in expected.items())):
        raise ValueError(f'Existing {package} directory is not managed by this installer; preserving it')
    if wrapper.exists() and not owned_wrapper:
        raise ValueError(f'Existing command wrapper is not managed by this installer: {wrapper}')
    ready = saved and saved.get('installed') and entry.is_file()
    if not ready:
        if target['private']:
            print(f'Checking GitHub access for {package}...', flush=True)
            try:
                if not native.which('gh'):
                    raise ValueError('GitHub CLI is not available')
                native.run(['gh', 'api', 'repos/' + target['repository'], '--jq', '.default_branch'])
            except (OSError, RuntimeError, subprocess.SubprocessError, ValueError):
                print(f"WARNING: skipped {package}; GitHub access to {target['repository']} could not be verified.", flush=True)
                return False
        if not root.exists():
            root.parent.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=package + '-', dir=root.parent))
            try:
                save_state(staging / state.name, {**expected, 'installed': False})
                staging.rename(root)
            finally:
                if staging.exists():
                    (staging / state.name).unlink(missing_ok=True)
                    staging.rmdir()
        save_state(state, {**expected, 'installed': False})
        print(f'Installing isolated Python CLI: {package}', flush=True)
        native.run([sys.executable, '-m', 'venv', str(root)])
        python = scripts / ('python.exe' if platform == 'windows' else 'python')
        with tempfile.TemporaryDirectory(prefix='workstation-cli-') as directory:
            if target['private']:
                source = Path(directory) / (package + '.zip')
                try:
                    native.archive(target['repository'], source)
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    print(f'WARNING: skipped {package}; its private source could not be downloaded.', flush=True)
                    return False
            else:
                source = 'https://github.com/' + target['repository'] + '/archive/refs/heads/main.zip'
            native.run([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '--force-reinstall', str(source)])
        if not entry.is_file():
            raise RuntimeError(f'{package} installation did not provide the expected {command} command')
        save_state(state, {**expected, 'installed': True})
    if platform == 'windows':
        relative = os.path.relpath(entry, wrapper.parent).replace('/', '\\')
        content = f'@echo off\n:: {MARKER}\nsetlocal DisableDelayedExpansion\n"%~dp0{relative}" %*\n'
    else:
        content = f'#!/bin/sh\n# {MARKER}\nexec {shlex.quote(str(entry))} "$@"\n'
    if not wrapper.exists() or wrapper.read_text(encoding='utf-8') != content:
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        if wrapper.exists():
            shutil.copy2(wrapper, wrapper.with_name(wrapper.name + '.workstation-backup-' + uuid.uuid4().hex))
        save_text(wrapper, content, executable=True)
    print(f'Available: {command}', flush=True)
    return True


def manage(home, platform, native=None, programs=None):
    programs = programs if programs is not None else catalog.load()[0]['programs']
    native = native or Native()
    skipped = []
    for program in programs:
        target = program['platforms'][platform]
        if target.get('manager') == 'npm' and target.get('version'):
            install_npm(target, native)
        elif target.get('manager') == 'python':
            if not install_python(target, home, platform, native):
                skipped.append(target['package'])
    if skipped:
        print('\nWARNING: not installed: ' + ', '.join(skipped), flush=True)
        print('Sign in to GitHub with: gh auth login', flush=True)
        print('Sign-in URL: https://github.com/login/device', flush=True)
        print('Make sure that account can access the repositories, then run the same installer again.', flush=True)
    return 0


def main():
    try:
        if sys.platform not in ['win32', 'darwin']:
            raise ValueError('Run the CLI tools installer on macOS or Windows')
        return manage(Path.home().resolve(), 'windows' if sys.platform == 'win32' else 'macos')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'CLI tools setup failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
