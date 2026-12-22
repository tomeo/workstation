#!/usr/bin/env python3
"""Preview and install portable configuration without replacing user profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import sys
import uuid

ROOT = Path(__file__).resolve().parent
START = '# >>> tomeo/workstation >>>'
END = '# <<< tomeo/workstation <<<'
STATE = '.config/workstation/managed-files.json'


def checked_target(home, name):
    target = home / name
    cursor = target
    while cursor != home:
        attributes = cursor.lstat().st_file_attributes if cursor.exists() and sys.platform == 'win32' else 0
        if cursor.is_symlink() or attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0):
            raise ValueError(f'Refusing to change linked path: {cursor}')
        cursor = cursor.parent
    return target


def digest(content):
    return hashlib.sha256(content.encode('utf-8')).hexdigest()


def read_state(target):
    if not target.exists():
        return {}
    data = json.loads(target.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or data.get('version') != 1 or
            not isinstance(data.get('files'), dict) or
            any(not isinstance(value, str) or len(value) != 64 or
                any(c not in '0123456789abcdef' for c in value) for value in data['files'].values())):
        raise ValueError('Invalid managed configuration state; preserve it for review')
    return data['files']


def block(existing, payload, git=False):
    start = '; >>> tomeo/workstation >>>' if git else START
    end = '; <<< tomeo/workstation <<<' if git else END
    if existing.count(start) != existing.count(end) or existing.count(start) > 1:
        raise ValueError('Malformed managed block')
    replacement = f'{start}\n{payload.rstrip()}\n{end}'
    if start in existing:
        before, tail = existing.split(start)
        _, after = tail.split(end)
        return before + replacement + after
    return existing + ('\n' if existing and not existing.endswith('\n') else '') + replacement + '\n'


def desired(home, platform):
    files = {
        '.config/workstation/shell.sh': (ROOT / 'shared/shell.sh').read_text(encoding='utf-8'),
        '.config/workstation/gitconfig': (ROOT / 'shared/gitconfig').read_text(encoding='utf-8')
        + '\n[core]\n\tautocrlf = ' + ('true' if platform == 'windows' else 'input') + '\n',
    }
    source = '[ ! -f "$HOME/.config/workstation/shell.sh" ] || . "$HOME/.config/workstation/shell.sh"'
    profiles = {
        '.bashrc': source,
        '.bash_profile': '[ ! -f "$HOME/.profile" ] || . "$HOME/.profile"\n'
                         '[ ! -f "$HOME/.bashrc" ] || . "$HOME/.bashrc"',
        '.gitconfig': '[include]\n\tpath = ~/.config/workstation/gitconfig',
    }
    if platform == 'macos':
        files['.config/workstation/starship.toml'] = (ROOT / 'shared/starship.toml').read_text(encoding='utf-8')
        profiles['.zshrc'] = source + '''
if command -v starship >/dev/null 2>&1; then
    export STARSHIP_CONFIG="$HOME/.config/workstation/starship.toml"
    eval "$(starship init zsh)"
fi'''
        profiles['.zprofile'] = '''if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
elif [ -x /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
fi'''
    for name, payload in profiles.items():
        target = checked_target(home, name)
        if target.is_symlink():
            raise ValueError(f'Refusing to change symlink: {target}')
        existing = target.read_text(encoding='utf-8') if target.exists() else ''
        files[name] = block(existing, payload, git=name == '.gitconfig')
    return files, set(profiles)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply', 'doctor'])
    parser.add_argument('--home', type=Path, default=Path.home())
    parser.add_argument('--platform', choices=['windows', 'macos'],
                        default='windows' if sys.platform == 'win32' else 'macos' if sys.platform == 'darwin' else None)
    parser.add_argument('--force', action='store_true', help='Back up and replace conflicting managed files')
    args = parser.parse_args(argv)
    if args.platform is None:
        parser.error('Choose --platform windows or macos on this host')
    home = args.home.expanduser().resolve()
    if not home.is_dir():
        parser.error('--home must be an existing directory')
    try:
        files, profiles = desired(home, args.platform)
        state_target = checked_target(home, STATE)
        previous = read_state(state_target)
        changes = []
        conflicts = []
        for name, content in files.items():
            target = checked_target(home, name)
            old = target.read_text(encoding='utf-8') if target.is_file() else None
            if old == content:
                print(f'OK {name}')
                continue
            if target.exists() and not target.is_file():
                raise ValueError(f'Not a regular file: {target}')
            if (old is not None and name not in profiles and not args.force
                    and previous.get(name) != digest(old)):
                conflicts.append(name)
            changes.append((target, content))
            print(f'{"UPDATE" if old is not None else "CREATE"} {name}')
        if conflicts:
            print('Conflicts (use --force to back up and replace): ' + ', '.join(conflicts), file=sys.stderr)
            return 1
        if args.command == 'apply':
            for target, content in changes:
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    backup = target.with_name(target.name + '.workstation-backup-' + uuid.uuid4().hex)
                    shutil.copy2(target, backup)
                    print(f'BACKUP {backup}')
                target.write_text(content, encoding='utf-8', newline='\n')
            state = {'version': 1, 'files': {name: digest(content) for name, content in files.items() if name not in profiles}}
            content = json.dumps(state, indent=2, sort_keys=True) + '\n'
            if not state_target.exists() or state_target.read_text(encoding='utf-8') != content:
                state_target.parent.mkdir(parents=True, exist_ok=True)
                temporary = state_target.with_name(state_target.name + '.tmp-' + uuid.uuid4().hex)
                try:
                    temporary.write_text(content, encoding='utf-8', newline='\n')
                    temporary.replace(state_target)
                finally:
                    if temporary.exists():
                        temporary.unlink()
        return 1 if args.command == 'doctor' and changes else 0
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
