#!/usr/bin/env python3
"""Inspect the pinned mRemoteNXT DMG on macOS without installing or launching it."""
import argparse
import hashlib
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def recipe():
    text = (ROOT / 'Casks/mremotenxt.rb').read_text(encoding='utf-8')
    result = {}
    for field in ['version', 'sha256', 'url', 'app']:
        match = re.search(r'^\s*' + field + r' "([^"]+)"', text, re.MULTILINE)
        if not match:
            raise ValueError(f'Cask needs a literal {field}')
        result[field] = match[1]
    result['url'] = result['url'].replace('#{version}', result['version'])
    if not result['url'].startswith('https://github.com/cremenescu/mRemoteNXT/releases/download/'):
        raise ValueError('Unexpected upstream download source')
    if not re.fullmatch(r'[a-f0-9]{64}', result['sha256']):
        raise ValueError('A pinned SHA256 is required')
    if result['app'] != 'mRemoteNXT.app':
        raise ValueError('Unexpected application bundle')
    return result


def verify_hash(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(128 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError('DMG SHA256 mismatch')


def run(*arguments):
    result = subprocess.run(arguments, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(f'{arguments[0]} failed: {result.stderr or result.stdout}')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dmg', type=Path, help='Use an already downloaded DMG')
    args = parser.parse_args(argv)
    if sys.platform != 'darwin':
        parser.error('Artifact mounting/signature inspection requires macOS')
    selected = recipe()
    with tempfile.TemporaryDirectory(prefix='workstation-artifact-') as directory:
        root = Path(directory)
        archive = args.dmg or root / 'release.dmg'
        if not args.dmg:
            with urllib.request.urlopen(selected['url'], timeout=30) as response, archive.open('wb') as output:
                total = 0
                for chunk in iter(lambda: response.read(128 * 1024), b''):
                    total += len(chunk)
                    if total > 64 * 1024 * 1024:
                        raise ValueError('Release exceeds the 64 MiB review limit')
                    output.write(chunk)
        verify_hash(archive, selected['sha256'])
        print('DMG SHA256 verified')
        mount = root / 'mount'
        mount.mkdir()
        attached = False
        try:
            run('hdiutil', 'attach', '-readonly', '-nobrowse', '-mountpoint', str(mount), str(archive))
            attached = True
            app = mount / selected['app']
            info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
            if info.get('CFBundleIdentifier') != 'ro.cremenescu.mRemoteNXT':
                raise ValueError('Unexpected bundle identifier')
            if info.get('CFBundleShortVersionString') != selected['version'].split('-')[0]:
                raise ValueError('Bundle version differs from cask version')
            if info.get('LSMinimumSystemVersion') != '14.0':
                raise ValueError('Minimum macOS changed; review the cask requirement')
            architectures = run('lipo', '-archs', str(app / 'Contents/MacOS/mRemoteNXT')).stdout.strip()
            if architectures != 'arm64':
                raise ValueError(f'Unexpected executable architectures: {architectures}')
            run('codesign', '--verify', '--deep', '--strict', str(app))
            identity = run('codesign', '--display', '--verbose=4', str(app)).stderr
            if 'Authority=Developer ID Application:' not in identity or 'TeamIdentifier=not set' in identity:
                raise ValueError('Expected a Developer ID application signature')
            print('Bundle identity/version, macOS 14 minimum, arm64 and code signature verified')
            print('No application was installed, launched or given connection data')
        finally:
            # Attempt detach even after a partially successful attach/timeout.
            cleanup = subprocess.run(['hdiutil', 'detach', str(mount)], capture_output=True, text=True, timeout=60)
            if attached and cleanup.returncode:
                raise RuntimeError(f'Could not detach inspection volume: {cleanup.stderr}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
