import copy
import importlib.util
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest import mock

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
            self.markets.append({'name': 'claude-plugins-official', 'url': args[3], 'source': 'git'})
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

    def test_existing_official_github_and_git_url_sources_are_equivalent_and_preserved(self):
        self.run_setup(components=['plugins'])
        cases = [
            {'source': 'github', 'repo': 'anthropics/claude-plugins-official'},
            {'source': 'git', 'url': 'https://github.com/anthropics/claude-plugins-official.git'},
            {'source': 'git', 'url': 'https://github.com/anthropics/claude-plugins-official'},
            {'source': 'git', 'url': 'git@github.com:anthropics/claude-plugins-official.git'},
            {'source': 'git', 'url': 'ssh://git@github.com/anthropics/claude-plugins-official.git'},
        ]
        for source in cases:
            with self.subTest(source=source):
                original = {'name': 'claude-plugins-official', **source}
                self.native.markets = [copy.deepcopy(original)]
                self.native.calls.clear()
                self.run_setup(components=['plugins'])
                self.assertEqual(self.native.calls, [])
                self.assertEqual(self.native.markets, [original])

    def test_other_marketplace_sources_are_refused_before_any_changes(self):
        cases = [
            {'source': 'git', 'url': 'https://github.com/someone/claude-plugins-official.git'},
            {'source': 'git', 'url': 'https://example.test/anthropics/claude-plugins-official.git'},
            {'source': 'git', 'url': 'https://github.com/anthropics/claude-plugins-official.git.extra'},
            {'source': 'git', 'url': 'https://github.com/anthropics/claude-plugins-official.git?other=1'},
            {'source': 'git', 'repo': 'anthropics/claude-plugins-official', 'url': 'https://example.test/other.git'},
            {'source': 'git', 'repo': 'anthropics/claude-plugins-official'},
            {'source': 'url', 'url': 'https://github.com/anthropics/claude-plugins-official.git'},
            {'source': 'directory', 'repo': 'anthropics/claude-plugins-official'},
        ]
        for source in cases:
            with self.subTest(source=source):
                self.native.markets = [{'name': 'claude-plugins-official', **source}]
                with self.assertRaisesRegex(ValueError, 'different source'):
                    self.run_setup(components=['plugins'])
                self.assertEqual(self.native.calls, [])
                self.assertFalse((self.home / '.claude/workstation-backups').exists())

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

    def test_progress_names_each_plugin_instead_of_repeating_generic_operation(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.run_setup(components=['plugins'])
        text = output.getvalue()
        self.assertIn('Configure [1/4]: claude plugin marketplace add', text)
        self.assertIn('Configure [2/4]: claude plugin install pyright-lsp@', text)
        self.assertIn('Configure [3/4]: claude plugin install typescript-lsp@', text)
        self.assertIn('Configure [4/4]: claude plugin install microsoft-docs@', text)
        self.assertIn('Verifying Claude Code integrations', text)

    def test_failed_last_plugin_is_the_only_install_retried(self):
        original_call = self.native.call

        def fail_last(name, args):
            if args[:3] == ['plugin', 'install', 'microsoft-docs@claude-plugins-official']:
                raise RuntimeError('Fixture last-plugin failure')
            return original_call(name, args)

        with mock.patch.object(self.native, 'call', side_effect=fail_last):
            with self.assertRaisesRegex(RuntimeError, 'last-plugin failure'):
                self.run_setup(components=['plugins'])
        before = len(self.native.calls)
        self.run_setup(components=['plugins'])
        self.assertEqual(self.native.calls[before:], [
            ('claude', ['plugin', 'install', 'microsoft-docs@claude-plugins-official', '--scope', 'user'])])

    def fixture_native(self):
        native = c.Native(self.home, 'windows' if os.name == 'nt' else 'macos', dict(os.environ))
        native.executable = lambda name: sys.executable
        return native

    def test_native_failure_includes_original_error_and_full_plugin_identifier(self):
        native = self.fixture_native()
        with self.assertRaises(RuntimeError) as raised:
            native.call('claude', ['-c', 'import sys; print("fixture details"); print("fixture clone failed", file=sys.stderr); sys.exit(7)',
                                   'microsoft-docs@claude-plugins-official'])
        message = str(raised.exception)
        self.assertIn('microsoft-docs@claude-plugins-official', message)
        self.assertIn('exit 7', message)
        self.assertIn('fixture clone failed', message)
        self.assertIn('fixture details', message)

    def test_native_wait_progress_does_not_pollute_returned_json(self):
        native = self.fixture_native()
        progress = io.StringIO()
        with mock.patch.object(c, 'PROGRESS_INTERVAL', 0.02), contextlib.redirect_stdout(progress):
            result = native.call('claude', ['-c', 'import time; time.sleep(0.15); print("[]")'])
        self.assertEqual(json.loads(result), [])
        self.assertIn('Still running (', progress.getvalue())

    def test_native_timeout_includes_partial_output_and_command(self):
        native = self.fixture_native()
        with mock.patch.object(c, 'COMMAND_TIMEOUT', 2), mock.patch.object(c, 'PROGRESS_INTERVAL', 0.2):
            with self.assertRaises(RuntimeError) as raised:
                native.call('claude', ['-c', 'import time; print("fixture waiting for clone", flush=True); time.sleep(30)',
                                       'fixture-plugin'])
        self.assertIn('fixture-plugin', str(raised.exception))
        self.assertIn('timed out after', str(raised.exception))
        self.assertIn('fixture waiting for clone', str(raised.exception))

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
