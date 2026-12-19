import copy
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('claude_setup', Path(__file__).resolve().parents[1] / 'shared/claude_code.py')
c = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(c)


class FakeNative:
    def __init__(self, home):
        self.home = home
        self.plugins = []
        self.markets = []
        self.calls = []
        self.missing = set()
        self.fail = False
        self.noop = False

    def available(self, name):
        return name not in self.missing

    def listing(self, args):
        return copy.deepcopy(self.markets if 'marketplace' in args else self.plugins)

    def call(self, name, args):
        self.calls.append((name, args))
        if self.fail:
            raise RuntimeError('Simulated CLI failure')
        if self.noop:
            return ''
        if name == 'npx':
            marker = self.home / '.claude/skills/herdr/SKILL.md'
            if 'add' in args:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text('Updated upstream skill', encoding='utf-8')
            else:
                marker.unlink()
                marker.parent.rmdir()
        elif args[0] == 'mcp':
            file = self.home / '.claude.json'
            data = c.read_object(file)
            servers = data.setdefault('mcpServers', {})
            if args[1] == 'add':
                command = args[args.index('--') + 1:]
                servers['chrome-devtools'] = {'type': 'stdio', 'command': command[0], 'args': command[1:], 'env': {}}
            else:
                del servers['chrome-devtools']
            file.write_text(json.dumps(data), encoding='utf-8')
        elif 'marketplace' in args:
            self.markets.append({'name': 'claude-plugins-official', 'repo': 'anthropics/claude-plugins-official', 'source': 'github'})
        elif args[1] == 'install':
            self.plugins.append({'id': args[2], 'scope': 'user', 'enabled': True})
        elif args[1] == 'uninstall':
            self.plugins = [p for p in self.plugins if not (p['id'] == args[2] and p['scope'] == 'user')]
        return ''


class ClaudeSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.native = FakeNative(self.home)

    def run_setup(self, command='apply', platform='macos', **options):
        return c.manage(command, self.home, platform, native=self.native, env={}, **options)

    def test_preview_writes_nothing_and_calls_no_cli(self):
        self.run_setup('plan')
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(self.native.calls, [])

    def test_apply_and_repeat_preserve_unrelated_state_and_backup(self):
        original = {'privatePreference': 'retain', 'mcpServers': {'other': {'command': 'custom'}}}
        (self.home / '.claude.json').write_text(json.dumps(original))
        self.native.plugins = [{'id': 'custom@private', 'scope': 'user', 'enabled': True}]
        self.run_setup()
        data = c.read_object(self.home / '.claude.json')
        self.assertEqual(data['privatePreference'], 'retain')
        self.assertEqual(data['mcpServers']['other'], original['mcpServers']['other'])
        backups = list((self.home / '.claude/workstation-backups').iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual(c.read_object(backups[0] / '.claude.json'), original)
        self.assertEqual(self.native.plugins[0]['id'], 'custom@private')
        self.assertEqual(self.run_setup('doctor'), 0)
        calls = len(self.native.calls)
        self.run_setup()
        self.assertEqual(len(self.native.calls), calls)
        self.assertEqual(len(list((self.home / '.claude/workstation-backups').iterdir())), 1)

    def test_windows_uses_cmd_for_new_npx_server_and_explicit_user_scopes(self):
        self.run_setup(platform='windows')
        mapping = c.read_object(self.home / '.claude.json')['mcpServers']['chrome-devtools']
        self.assertEqual(mapping['command'], 'cmd')
        self.assertEqual(mapping['args'][:2], ['/c', 'npx'])
        for executable, args in self.native.calls:
            if executable == 'claude':
                self.assertEqual(args[args.index('--scope') + 1], 'user')
        skills = next(args for exe, args in self.native.calls if exe == 'npx')
        self.assertIn('--copy', skills)
        self.assertIn('https://github.com/herdrdev/herdr.git', skills)

    def test_conflicting_mcp_stops_before_any_changes(self):
        file = self.home / '.claude.json'
        file.write_text(json.dumps({'mcpServers': {'chrome-devtools': {'command': 'custom'}}}))
        before = file.read_bytes()
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.run_setup()
        self.assertEqual(file.read_bytes(), before)
        self.assertEqual(self.native.calls, [])
        self.assertFalse((self.home / '.claude/workstation-backups').exists())

    def test_wrong_marketplace_source_stops_before_any_changes(self):
        self.native.markets = [{'name': 'claude-plugins-official', 'repo': 'someone/else'}]
        with self.assertRaisesRegex(ValueError, 'different source'):
            self.run_setup()
        self.assertEqual(self.native.calls, [])

    def test_disabled_plugin_is_preserved_and_reported_by_doctor(self):
        self.run_setup()
        self.native.plugins[0]['enabled'] = False
        self.native.calls.clear()
        self.run_setup()
        self.assertEqual(self.native.calls, [])
        self.assertEqual(self.run_setup('doctor'), 1)

    def test_explicit_skill_update_backs_up_existing_content(self):
        self.run_setup(components=['skills'])
        marker = self.home / '.claude/skills/herdr/SKILL.md'
        marker.write_text('Local edits')
        self.run_setup(components=['skills'], update_skills=True)
        copies = list((self.home / '.claude/workstation-backups').glob('*/.claude/skills/herdr/SKILL.md'))
        self.assertEqual([p.read_text() for p in copies], ['Local edits'])
        self.assertEqual(marker.read_text(), 'Updated upstream skill')

    def test_remove_preserves_other_and_project_plugins_and_marketplace(self):
        self.run_setup()
        project = {'id': self.native.plugins[0]['id'], 'scope': 'project', 'enabled': True}
        self.native.plugins.append(project)
        self.run_setup('remove')
        self.assertEqual(self.native.plugins, [project])
        self.assertEqual(len(self.native.markets), 1)
        self.assertEqual(c.read_object(self.home / '.claude.json')['mcpServers'], {})
        self.assertFalse((self.home / '.claude/skills/herdr/SKILL.md').exists())

    def test_project_plugin_does_not_replace_user_installation(self):
        self.native.plugins = [{'id': 'pyright-lsp@claude-plugins-official', 'scope': 'project', 'enabled': True}]
        self.run_setup(components=['plugins'])
        self.assertEqual(len([p for p in self.native.plugins if p['id'].startswith('pyright-lsp@')]), 2)

    def test_missing_dependency_stops_before_changes(self):
        self.native.missing.add('pyright-langserver')
        with self.assertRaisesRegex(ValueError, 'pyright-langserver'):
            self.run_setup()
        self.assertEqual(self.native.calls, [])

    def test_reported_success_without_state_change_fails_readback(self):
        self.native.noop = True
        with self.assertRaisesRegex(RuntimeError, 'readback failed'):
            self.run_setup()

    def test_cli_failure_retains_backup_and_stops(self):
        self.native.fail = True
        with self.assertRaisesRegex(RuntimeError, 'Simulated'):
            self.run_setup()
        self.assertEqual(len(self.native.calls), 1)
        self.assertEqual(len(list((self.home / '.claude/workstation-backups').iterdir())), 1)

    def test_custom_config_directory_is_rejected_without_writing(self):
        with self.assertRaisesRegex(ValueError, 'CLAUDE_CONFIG_DIR'):
            c.manage('apply', self.home, 'macos', native=self.native, env={'CLAUDE_CONFIG_DIR': str(self.home / 'custom')})
        self.assertEqual(list(self.home.iterdir()), [])

    def test_native_argument_forwarding_with_spaces_in_executable_path(self):
        commands = self.home / 'fake commands'
        commands.mkdir()
        program = commands / ('claude.cmd' if os.name == 'nt' else 'claude')
        program.write_text('@echo off\necho %*\n' if os.name == 'nt' else '#!/bin/sh\nprintf "%s " "$@"\n')
        program.chmod(0o755)
        native = c.Native(self.home, 'windows' if os.name == 'nt' else 'macos', dict(os.environ, PATH=str(commands)))
        output = native.call('claude', ['mcp', 'add', '--scope', 'user', 'chrome-devtools', '--', 'npx', '-y', 'chrome-devtools-mcp@latest'])
        self.assertIn('--scope user', output)
        self.assertIn('-- npx -y chrome-devtools-mcp@latest', output)

    def test_malformed_marketplace_listing_stops_before_mutation(self):
        self.native.markets = [{'unexpected': True}]
        with self.assertRaisesRegex(ValueError, 'Unrecognized marketplace'):
            self.run_setup()
        self.assertEqual(self.native.calls, [])

    def test_linked_skill_parent_is_refused(self):
        outside = self.home / 'other'
        outside.mkdir()
        (self.home / '.claude').mkdir()
        try:
            (self.home / '.claude/skills').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('Host disallows symlinks')
        with self.assertRaisesRegex(ValueError, 'linked'):
            self.run_setup()
        self.assertEqual(self.native.calls, [])

    def test_git_transport_rewrite_is_process_scoped_and_preserves_existing_entries(self):
        original = {'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'some.key', 'GIT_CONFIG_VALUE_0': 'keep'}
        result = c.git_environment(original)
        self.assertEqual(original['GIT_CONFIG_COUNT'], '1')
        self.assertEqual(result['GIT_CONFIG_COUNT'], '4')
        self.assertEqual(result['GIT_CONFIG_VALUE_0'], 'keep')
        self.assertEqual(result['GIT_CONFIG_VALUE_1'], 'git@github.com:herdrdev/herdr.git')
        self.assertEqual(result['GIT_CONFIG_KEY_1'], 'url.https://github.com/herdrdev/herdr.git.insteadOf')
        git = shutil.which('git')
        if git:
            env = dict(os.environ, **result, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
            public = subprocess.run([git, 'ls-remote', '--get-url', 'git@github.com:herdrdev/herdr.git'], env=env, cwd=self.home,
                                    capture_output=True, text=True, check=True)
            self.assertEqual(public.stdout.strip(), 'https://github.com/herdrdev/herdr.git')
            private = subprocess.run([git, 'ls-remote', '--get-url', 'git@github.com:private/untouched.git'], env=env, cwd=self.home,
                                     capture_output=True, text=True, check=True)
            self.assertEqual(private.stdout.strip(), 'git@github.com:private/untouched.git')



if __name__ == '__main__':
    unittest.main()
