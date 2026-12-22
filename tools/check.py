#!/usr/bin/env python3
"""Run the repository checks locally, as CI does, in an isolated virtual environment.

The tests import Herdr's runtime dependencies (psutil, tomlkit), which CI installs
from shared/herdr/requirements.txt. This creates .venv with them, so the system
Python is never changed, and then runs the same checks as .github/workflows/check.yml.
"""
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / '.venv'
REQUIREMENTS = ROOT / 'shared/herdr/requirements.txt'
STAMP = VENV / 'requirements.txt'


def python() -> Path:
    return VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def ensure_venv() -> None:
    wanted = REQUIREMENTS.read_text(encoding='utf-8')
    if python().is_file() and STAMP.is_file() and STAMP.read_text(encoding='utf-8') == wanted:
        return
    print('==> Preparing .venv with shared/herdr/requirements.txt', flush=True)
    venv.EnvBuilder(with_pip=True, clear=not python().is_file()).create(VENV)
    subprocess.run([str(python()), '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check',
                    '-r', str(REQUIREMENTS)], check=True)
    STAMP.write_text(wanted, encoding='utf-8')


def main() -> int:
    ensure_venv()
    py = str(python())
    checks = [
        [py, '-B', '-m', 'unittest', 'discover', '-s', 'tests'],
        [py, '-B', '-m', 'unittest', 'discover', '-s', 'shared/herdr/plugins/webar'],
        [py, '-B', 'windows/scripts/test-herdr-status.py'],
        [py, 'tools/render_catalog.py', '--check'],
        ['git', 'diff', '--check'],
    ]
    if os.name != 'nt':
        checks.append(['bash', '-n', 'install.sh', 'bootstrap.sh', 'macos/setup.sh',
                       'macos/logging.sh', 'shared/shell.sh'])
    failed = []
    for command in checks:
        label = ' '.join(Path(part).name if part == py else part for part in command)
        print(f'\n==> {label}', flush=True)
        if subprocess.run(command, cwd=ROOT).returncode != 0:
            failed.append(label)
    print()
    if failed:
        print('Failed checks:\n' + '\n'.join(f'  {label}' for label in failed))
        return 1
    print('All local checks passed. Node, PowerShell and the macOS cask checks run in CI.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
