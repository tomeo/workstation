#!/usr/bin/env python3
"""Preview, configure and check shared Claude Code user integrations."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import signal
import shutil
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ('mcp', 'skills', 'plugins')
COMMAND_TIMEOUT = 180
PROGRESS_INTERVAL = 15


def command_output(stdout, stderr):
    # This is local diagnostic output, retained by the platform setup log.
    text = '\n'.join(part.strip() for part in [stdout, stderr] if part and part.strip())
    return '\n'.join(text.splitlines()[-40:]) or 'No output from the command.'


def linked(path):
    try:
        attributes = getattr(path.lstat(), 'st_file_attributes', 0)
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def load_catalog():
    data = json.loads((ROOT / 'catalog/claude-code.json').read_text(encoding='utf-8'))
    if data['version'] != 1:
        raise ValueError('Unsupported Claude Code catalog version')
    for name in [data['mcp']['name'], data['skill']['name'], data['marketplace']['name'], *data['plugins']]:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name):
            raise ValueError('Invalid integration name')
    if len(set(data['plugins'])) != len(data['plugins']):
        raise ValueError('Duplicate Claude Code plugin')
    if not re.fullmatch(r'[a-z0-9-]+@(?:latest|[0-9.]+)', data['mcp']['package']):
        raise ValueError('Invalid MCP package')
    for entry in ['skill', 'marketplace']:
        if not re.fullmatch(r'(?:git@github\.com:|https://github\.com/)[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git', data[entry]['repository']):
            raise ValueError('GitHub integration repositories must use HTTPS or SSH')
    return data


def safe_path(target, home):
    if not target.is_relative_to(home):
        raise ValueError('Configuration path is outside the selected home')
    for item in [target, *target.parents]:
        if item == home:
            break
        if linked(item):
            raise ValueError(f'Refusing linked configuration path: {item}')
        if item.exists() and item != target and not item.is_dir():
            raise ValueError(f'Configuration parent is not a directory: {item}')


def read_object(target):
    if not target.exists():
        return {}
    value = json.loads(target.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError('Expected a configuration object')
    return value


def git_environment(env):
    result = dict(env)
    count = int(result.get('GIT_CONFIG_COUNT', '0'))
    # These installation sources are public; fresh machines need no SSH key.
    for repository in ['herdrdev/herdr', 'anthropics/claude-plugins-official', 'MicrosoftDocs/mcp']:
        result[f'GIT_CONFIG_KEY_{count}'] = f'url.https://github.com/{repository}.git.insteadOf'
        result[f'GIT_CONFIG_VALUE_{count}'] = f'git@github.com:{repository}.git'
        count += 1
    result['GIT_CONFIG_COUNT'] = str(count)
    result['GIT_TERMINAL_PROMPT'] = '0'
    result['GCM_INTERACTIVE'] = 'never'
    result.setdefault('GIT_SSH_COMMAND', 'ssh -o BatchMode=yes')
    return result


class Native:
    def __init__(self, home, platform, env):
        self.home, self.platform, self.env = home, platform, git_environment(env)

    def executable(self, name):
        candidates = [name + '.exe', name + '.cmd', name] if self.platform == 'windows' else [name]
        return next((found for c in candidates if (found := shutil.which(c, path=self.env.get('PATH')))), None)

    def available(self, name):
        return self.executable(name) is not None

    def call(self, name, args):
        executable = self.executable(name)
        if not executable:
            raise ValueError(f'{name} is missing; install the platform development tools first')
        description = shlex.join([name, *args])
        started = time.monotonic()
        process = subprocess.Popen([executable, *args], cwd=self.home, env=self.env,
                                   encoding='utf-8', errors='replace', stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                   start_new_session=os.name != 'nt')

        def stop():
            if os.name == 'nt':
                process.kill()
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        try:
            while True:
                remaining = COMMAND_TIMEOUT - (time.monotonic() - started)
                try:
                    stdout, stderr = process.communicate(timeout=max(0, min(PROGRESS_INTERVAL, remaining)))
                    break
                except subprocess.TimeoutExpired:
                    elapsed = time.monotonic() - started
                    if elapsed >= COMMAND_TIMEOUT:
                        stop()
                        stdout, stderr = process.communicate()
                        raise RuntimeError(f'{description} timed out after {COMMAND_TIMEOUT} seconds:\n'
                                           + command_output(stdout, stderr))
                    print(f'Still running ({int(elapsed)}s): {description}', flush=True)
        finally:
            if process.poll() is None:
                stop()
            process.wait()
            process.stdout.close()
            process.stderr.close()
        if process.returncode:
            raise RuntimeError(f'{description} failed (exit {process.returncode}):\n'
                               + command_output(stdout, stderr))
        return stdout

    def listing(self, args):
        data = json.loads(self.call('claude', args + ['--json']))
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError('Unrecognized Claude Code listing format')
        return data


def mcp_matches(entry, data, platform):
    if not isinstance(entry, dict) or set(entry) - {'type', 'command', 'args', 'env'}:
        return False
    if entry.get('type', 'stdio') != 'stdio' or entry.get('env', {}) != {}:
        return False
    args = ['-y', data['mcp']['package']]
    return ((entry.get('command') in ['npx', 'npx.cmd'] and entry.get('args') == args) or
            (platform == 'windows' and entry.get('command') == 'cmd' and entry.get('args') == ['/c', 'npx', *args]))


def marketplace_matches(market, repository):
    short = repository.removeprefix('git@github.com:').removeprefix('https://github.com/').removesuffix('.git')
    remotes = {'https://github.com/' + short, 'https://github.com/' + short + '.git',
               'git@github.com:' + short, 'git@github.com:' + short + '.git',
               'ssh://git@github.com/' + short, 'ssh://git@github.com/' + short + '.git'}
    source = market.get('source', 'github')
    if source == 'github':
        value = market.get('repo')
        allowed = remotes | {short, short + '.git'}
    elif source == 'git':
        value = market.get('url')
        allowed = remotes
    else:
        return False
    return isinstance(value, str) and value.rstrip('/').lower() in {item.lower() for item in allowed}


def inspect(home, platform, native, components, data):
    config = home / '.claude'
    paths = [home / '.claude.json', config / 'settings.json', config / 'plugins/known_marketplaces.json',
             config / 'plugins/installed_plugins.json']
    for target in paths:
        safe_path(target, home)
        if target.exists() and not target.is_file():
            raise ValueError('Expected a regular Claude configuration file')
    state = {}
    if 'mcp' in components:
        servers = read_object(home / '.claude.json').get('mcpServers', {})
        if not isinstance(servers, dict):
            raise ValueError('Invalid user MCP configuration')
        entry = servers.get(data['mcp']['name'])
        if data['mcp']['name'] in servers and not mcp_matches(entry, data, platform):
            raise ValueError('Existing chrome-devtools configuration differs; review manually before applying')
        state['mcp'] = entry is not None
    if 'skills' in components:
        folder = config / 'skills' / data['skill']['name']
        paths += [folder, home / '.agents/.skill-lock.json', home / '.agents/skills' / data['skill']['name']]
        for target in paths[-3:]:
            safe_path(target, home)
        marker = folder / 'SKILL.md'
        safe_path(marker, home)
        if folder.exists() and (not folder.is_dir() or not marker.is_file()):
            raise ValueError('Existing skill path is not a valid installed skill; review manually')
        state['skills'] = marker.is_file()
    if 'plugins' in components:
        print('Checking installed Claude Code plugins...', flush=True)
        installed = native.listing(['plugin', 'list'])
        if any(not isinstance(p.get('id'), str) or not isinstance(p.get('scope'), str) or
               not isinstance(p.get('enabled'), bool) for p in installed):
            raise ValueError('Unrecognized plugin state; no changes made')
        state['plugins'] = {p['id']: p for p in installed if p['scope'] == 'user'}
        print('Checking Claude Code marketplaces...', flush=True)
        markets = native.listing(['plugin', 'marketplace', 'list'])
        if any(not isinstance(m.get('name'), str) for m in markets):
            raise ValueError('Unrecognized marketplace state; no changes made')
        market = next((m for m in markets if m.get('name') == data['marketplace']['name']), None)
        if market and not marketplace_matches(market, data['marketplace']['repository']):
            raise ValueError('Official marketplace name points to a different source; review manually')
        state['marketplace'] = market is not None
    return state, paths


def snapshot(home, paths):
    root = home / '.claude/workstation-backups'
    safe_path(root, home)
    # Refuse links inside a skill directory before copying it.
    for target in paths:
        if target.is_dir() and any(linked(item) for item in target.rglob('*')):
            raise ValueError('Refusing to back up linked skill content')
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    destination = root / uuid.uuid4().hex
    destination.mkdir(mode=0o700)
    manifest = []
    for target in paths:
        relative = target.relative_to(home)
        manifest.append({'path': relative.as_posix(), 'existed': target.exists()})
        if target.exists():
            output = destination / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            if target.is_dir():
                shutil.copytree(target, output)
            else:
                shutil.copy2(target, output)
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Local backup: {destination}', flush=True)


def manage(command, home, platform, components=COMPONENTS, update_skills=False, native=None, env=None):
    if command not in ['plan', 'apply', 'doctor', 'remove'] or not components or set(components) - set(COMPONENTS):
        raise ValueError('Invalid Claude Code setup operation')
    data = load_catalog()
    env = dict(os.environ if env is None else env)
    if platform not in ['windows', 'macos']:
        raise ValueError('Choose macOS or Windows')
    if env.get('CLAUDE_CONFIG_DIR') and Path(env['CLAUDE_CONFIG_DIR']).expanduser().resolve() != home / '.claude':
        raise ValueError('Custom CLAUDE_CONFIG_DIR is not supported by this shared skills flow; no changes made')
    if command == 'plan':
        choices = {'mcp': 'Chrome DevTools MCP', 'skills': 'Herdr skill', 'plugins': ', '.join(data['plugins'])}
        print(f'Claude Code user setup ({platform}): ' + '; '.join(choices[item] for item in components))
        print('Apply installs missing items with local backups; existing skills/disabled plugins are preserved.')
        print('Private instructions and sign-in stay in the private workbench/account setup.')
        return 0
    native = native or Native(home, platform, env)
    required = (['claude'] if set(components) & {'mcp', 'plugins'} else [])
    if command == 'apply':
        required += ['npx', 'git']
    elif command == 'remove' and 'skills' in components:
        required += ['npx']
    for executable in required:
        if not native.available(executable):
            raise ValueError(f'{executable} is missing; install development tools first')
    state, paths = inspect(home, platform, native, components, data)
    actions = []
    removing = command == 'remove'
    if 'mcp' in components and state['mcp'] == removing:
        if removing:
            args = ['mcp', 'remove', data['mcp']['name'], '--scope', 'user']
        else:
            launch = ['cmd', '/c', 'npx'] if platform == 'windows' else ['npx']
            args = ['mcp', 'add', '--scope', 'user', '--transport', 'stdio', data['mcp']['name'], '--', *launch, '-y', data['mcp']['package']]
        actions.append(('claude', args))
    if 'skills' in components and ((removing and state['skills']) or (not removing and (not state['skills'] or update_skills))):
        operation = ['remove', data['skill']['name']] if removing else ['add', data['skill']['repository'], '--skill', data['skill']['name'], '--copy']
        actions.append(('npx', ['-y', 'skills@latest', *operation, '--global', '--agent', 'claude-code', '--yes']))
    disabled = []
    if 'plugins' in components:
        if not removing and not state['marketplace']:
            actions.append(('claude', ['plugin', 'marketplace', 'add', data['marketplace']['repository'], '--scope', 'user']))
        for plugin in data['plugins']:
            ident = plugin + '@' + data['marketplace']['name']
            installed = state['plugins'].get(ident)
            if installed and not installed['enabled']:
                disabled.append(plugin)
            if bool(installed) == removing:
                actions.append(('claude', ['plugin', 'uninstall' if removing else 'install', ident, '--scope', 'user']))
        if not removing:
            for server in ['pyright-langserver', 'typescript-language-server']:
                if not native.available(server):
                    if command == 'doctor':
                        print(f'Missing language server: {server}')
                        disabled.append(server)
                    else:
                        raise ValueError(f'{server} is missing; install platform development tools first')
    if command == 'doctor':
        print(f'Claude Code: {len(actions)} missing integration(s); {len(disabled)} disabled/missing dependency item(s).')
        return 1 if actions or disabled else 0
    if actions:
        snapshot(home, paths)
        for index, (executable, args) in enumerate(actions, 1):
            print(f'Configure [{index}/{len(actions)}]: {shlex.join([executable, *args])}', flush=True)
            native.call(executable, args)
        print('Verifying Claude Code integrations...', flush=True)
        after, _ = inspect(home, platform, native, components, data)
        if 'mcp' in components and after['mcp'] == removing:
            raise RuntimeError('MCP registration readback failed')
        if 'skills' in components and after['skills'] == removing:
            raise RuntimeError('Skill installation readback failed')
        if 'plugins' in components:
            ids = {p + '@' + data['marketplace']['name'] for p in data['plugins']}
            if (not removing and (not ids.issubset(after['plugins']) or not after['marketplace'])) or (removing and ids.intersection(after['plugins'])):
                raise RuntimeError('Plugin installation readback failed')
    if disabled and not removing:
        print('Existing disabled plugins preserved: ' + ', '.join(disabled))
    print('Claude Code user setup checked. Start a new Claude Code session to load changes.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'apply', 'doctor', 'remove'], nargs='?', default='plan')
    parser.add_argument('--component', choices=COMPONENTS, action='append')
    parser.add_argument('--update-skills', action='store_true', help='Explicitly refresh the selected skill, with a backup')
    args = parser.parse_args(argv)
    if args.update_skills and (args.command != 'apply' or args.component not in [None, ['skills']]):
        parser.error('--update-skills requires apply, optionally with --component skills')
    try:
        return manage(args.command, Path.home().resolve(), 'windows' if sys.platform == 'win32' else 'macos' if sys.platform == 'darwin' else 'unsupported',
                      components=args.component or COMPONENTS, update_skills=args.update_skills)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'Claude Code setup failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
