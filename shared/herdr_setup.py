#!/usr/bin/env python3
"""Install the portable Herdr configuration, status providers and webar plugin."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import uuid

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'shared/herdr'
OWNER = 'tomeo/workstation-herdr'
PLUGIN = 'tomeo.webar'
PROVIDERS = ('agenterna', 'trycket', 'inkorgen')
spec = importlib.util.spec_from_file_location('workstation_cli_files', ROOT / 'shared/cli_tools.py')
files = importlib.util.module_from_spec(spec)
spec.loader.exec_module(files)


class Native:
    def run(self, args, check=True):
        stream = '-m' in args and any(value in args for value in ['venv', 'pip'])
        options = {} if stream else dict(capture_output=True, text=True, errors='replace')
        executable = shutil.which(str(args[0])) or str(args[0])
        result = subprocess.run([executable, *[str(arg) for arg in args[1:]]], stdin=subprocess.DEVNULL,
                                timeout=600 if stream else 30, **options)
        if check and result.returncode:
            details = 'See the command output above.' if stream else (result.stderr or result.stdout)
            raise RuntimeError(f'{Path(str(args[0])).name} failed (exit {result.returncode}): {details}')
        return result


def owned_root(home):
    root = home / '.local/share/workstation/herdr'
    marker = root / '.owner.json'
    files.safe_path(marker, home)
    if root.exists():
        saved = json.loads(marker.read_text(encoding='utf-8')) if marker.is_file() else None
        if not isinstance(saved, dict) or saved.get('owner') != OWNER:
            raise ValueError('Existing Herdr setup directory is not managed by Workstation; preserving it')
    else:
        root.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix='herdr-', dir=root.parent))
        try:
            files.save_state(staging / marker.name, {'owner': OWNER})
            staging.rename(root)
        finally:
            if staging.exists():
                (staging / marker.name).unlink(missing_ok=True)
                staging.rmdir()
    return root


def prepare_runtime(home, platform, native):
    root = owned_root(home)
    runtime = root / 'runtime'
    python = runtime / ('Scripts/python.exe' if platform == 'windows' else 'bin/python')
    marker = root / '.requirements.json'
    files.safe_path(runtime, home)
    files.safe_path(marker, home)
    requirements = SOURCE / 'requirements.txt'
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    recorded = json.loads(marker.read_text(encoding='utf-8')) if marker.is_file() else {}
    if not isinstance(recorded, dict):
        raise ValueError('Invalid Herdr runtime receipt; preserving the existing runtime')
    healthy = python.is_file() and native.run([str(python), '-c', 'import psutil, tomlkit'], check=False).returncode == 0
    if not healthy:
        print('Preparing isolated Herdr provider runtime...', flush=True)
        native.run([sys.executable, '-m', 'venv', str(runtime)])
    if not healthy or recorded.get('requirements') != fingerprint:
        args = [str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '-r', str(requirements)]
        if not healthy:
            args.append('--force-reinstall')
        native.run(args)
        native.run([str(python), '-c', 'import psutil, tomlkit'])
        files.save_state(marker, {'requirements': fingerprint})
    return python


def write(path, content, home):
    files.safe_path(path, home)
    if path.is_file() and path.read_bytes() == content:
        return False
    if path.exists() and not path.is_file():
        raise ValueError(f'Expected a regular Herdr setup file: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + '.workstation-backup-' + uuid.uuid4().hex))
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return True


def command(args, platform):
    return 'call ' + subprocess.list2cmdline(args) if platform == 'windows' else shlex.join(args)


def render_config(existing, python, root, platform):
    import tomlkit
    document = tomlkit.parse(existing)
    desired = tomlkit.parse((SOURCE / 'config.toml').read_text(encoding='utf-8'))
    ui = document.get('ui', {})
    if not isinstance(ui, dict):
        raise ValueError('Existing Herdr ui setting must be a table')
    current = ui.get('tab_bar_right', [])
    if not isinstance(current, list):
        raise ValueError('Existing Herdr status row has an unexpected format')
    def owned_status(entry):
        line = str(entry.get('command', '')) if isinstance(entry, dict) else ''
        if re.search(r'\bgritten\b', line):
            return True
        if 'status-entry' in line and re.search(r'\b(agenterna|trycket|inkorgen)\b', line):
            return True
        return bool(re.search(r'[/\\]bin[/\\](agenterna|trycket|inkorgen)(?:\.py)?(?:[\s\'"]|$)', line))
    unrelated = [entry for entry in current if not owned_status(entry)]

    def merge(target, values):
        for key, value in values.items():
            if isinstance(value, dict):
                if key not in target:
                    target[key] = tomlkit.table()
                if not isinstance(target[key], dict):
                    raise ValueError(f'Existing Herdr setting conflicts with a table: {key}')
                merge(target[key], value)
            else:
                target[key] = value

    merge(document, desired)
    document['ui']['tab_bar_right'] = [
        dict(type='command', command=command([str(python), str(root / 'bin/status-entry'), name], platform),
             interval_seconds=60 if name == 'inkorgen' else 30, timeout_seconds=20)
        for name in PROVIDERS] + unrelated
    rendered = tomlkit.dumps(document)
    tomllib.loads(rendered)
    return rendered.encode('utf-8')


def plugin_manifest(python, plugin):
    import tomlkit
    document = tomlkit.parse((SOURCE / 'plugins/webar/herdr-plugin.toml').read_text(encoding='utf-8'))
    for group in ['panes', 'startup', 'events', 'actions']:
        for entry in document.get(group, []):
            args = list(entry['command'])
            if args[0] != 'python':
                raise ValueError('Unexpected webar runtime command')
            entry['command'] = [str(python), str(plugin / 'launch.py'), *args[1:]]
    return tomlkit.dumps(document).encode('utf-8')


def configure_account(directory, home, native):
    path = directory / 'settings.json'
    files.safe_path(path, home)
    data = json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError('Existing webar settings must be an object; preserving them')
    if data.get('account'):
        return
    try:
        result = native.run(['wsg', 'graph', 'status', '--json'], check=False)
    except (OSError, subprocess.SubprocessError):
        result = subprocess.CompletedProcess([], 1, stdout='')
    try:
        user = json.loads(result.stdout)['user'] if result.returncode == 0 else None
    except (ValueError, KeyError, TypeError):
        user = None
    if isinstance(user, str) and '@' in user and not any(c in user for c in '\r\n'):
        data['account'] = user
        write(path, (json.dumps(data, indent=2) + '\n').encode('utf-8'), home)
        print('Configured webar for the existing local wsg Graph account.', flush=True)
    else:
        print('WARNING: webar calendar needs an account. Run wsg graph login, then run setup again.', flush=True)


def manage(home, platform, native=None, python=None):
    native = native or Native()
    root = owned_root(home)
    python = python or Path(sys.executable)
    config = (Path(os.environ.get('APPDATA', str(home / 'AppData/Roaming'))) / 'herdr/config.toml'
              if platform == 'windows' else home / '.config/herdr/config.toml')
    files.safe_path(config, home)
    original = config.read_text(encoding='utf-8-sig') if config.is_file() else ''
    rendered = render_config(original, python, root, platform)
    plugin = root / 'webar'
    changed = False
    for source in sorted((SOURCE / 'plugins/webar').iterdir()):
        if source.suffix in {'.py', '.ps1'} and not source.name.startswith('test_'):
            changed = write(plugin / source.name, source.read_bytes(), home) or changed
    icon_directory = Path('icons/tabler')
    for source in sorted((SOURCE / 'plugins/webar' / icon_directory).iterdir()):
        if source.is_file():
            changed = write(plugin / icon_directory / source.name, source.read_bytes(), home) or changed
    changed = write(plugin / 'herdr-plugin.toml', plugin_manifest(python, plugin), home) or changed
    for name in ['status-entry', *PROVIDERS]:
        write(root / 'bin' / name, (SOURCE / 'bin' / name).read_bytes(), home)
    config_changed = write(config, rendered, home)
    print('Herdr theme, keybindings and status row configured.', flush=True)
    listing = native.run(['herdr', 'plugin', 'list', '--json'], check=False)
    if listing.returncode:
        print(f'WARNING: cannot access the current Herdr server. From an authorized terminal, run herdr plugin link "{plugin}".', flush=True)
        print('Reload Herdr configuration there when ready; setup did not stop or restart its server.', flush=True)
        return 0
    payload = json.loads(listing.stdout)
    result = payload.get('result', payload) if isinstance(payload, dict) else payload
    plugins = result.get('plugins') if isinstance(result, dict) else result
    if not isinstance(plugins, list) or any(not isinstance(p, dict) for p in plugins):
        raise ValueError('Unrecognized Herdr plugin listing format')
    current = next((p for p in plugins if p.get('plugin_id') == PLUGIN), None)
    if current and (type(current.get('enabled')) is not bool or not isinstance(current.get('plugin_root'), str)):
        raise ValueError('Unrecognized webar registration; preserving its current state')
    disabled = current and current.get('enabled') is False
    if disabled:
        print('WARNING: webar was disabled locally; its disabled state is preserved.', flush=True)
    elif changed or not current or Path(current.get('plugin_root', '')).resolve() != plugin.resolve():
        if current:
            write(root / ('previous-webar-' + uuid.uuid4().hex + '.json'),
                  (json.dumps(current, indent=2) + '\n').encode('utf-8'), home)
        native.run(['herdr', 'plugin', 'link', str(plugin)])
    if not disabled:
        directory = Path(native.run(['herdr', 'plugin', 'config-dir', PLUGIN]).stdout.strip()).expanduser()
        if not directory.is_absolute() or not directory.is_relative_to(home):
            raise ValueError('Herdr returned a plugin config path outside the selected home')
        configure_account(directory, home, native)
    if config_changed:
        result = native.run(['herdr', 'server', 'reload-config'], check=False)
        if result.returncode:
            print('Herdr settings will be read when its server next starts.', flush=True)
    print('webar remains disabled.' if disabled else
          'webar is linked. Its panels follow workspace focus and appear at the next Herdr startup.', flush=True)
    return 0


def main():
    try:
        if sys.platform not in ['win32', 'darwin']:
            raise ValueError('Herdr setup requires macOS or Windows')
        home, platform = Path.home().resolve(), 'windows' if sys.platform == 'win32' else 'macos'
        native = Native()
        if '--prepared' not in sys.argv:
            python = prepare_runtime(home, platform, native)
            return native.run([str(python), str(Path(__file__)), '--prepared']).returncode
        return manage(home, platform, native)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'Herdr configuration failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
