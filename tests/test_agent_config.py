import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('agent_config', ROOT / 'shared/agent_config.py')
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


class AgentSettingsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        environment = mock.patch.dict(os.environ, {'CODEX_HOME': '', 'CLAUDE_CONFIG_DIR': ''})
        environment.start()
        self.addCleanup(environment.stop)
        self.codex = self.home / '.codex/config.toml'
        self.claude = self.home / '.claude/settings.json'

    def run_config(self, command='apply'):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return config.main([command, '--home', str(self.home)])

    def put(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def snapshot(self):
        return {str(p.relative_to(self.home)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.home.rglob('*') if p.is_file()}

    def test_preview_fresh_apply_repeat_and_doctor(self):
        self.assertEqual(self.run_config('plan'), 0)
        self.assertEqual(self.run_config('doctor'), 1)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(self.run_config(), 0)
        codex, claude = config.defaults()
        self.assertEqual(tomllib.loads(self.codex.read_text()), codex)
        self.assertEqual(json.loads(self.claude.read_text()), claude)
        before = self.snapshot()
        self.assertEqual(self.run_config(), 0)
        self.assertEqual(self.run_config('doctor'), 0)
        self.assertEqual(before, self.snapshot())

    def test_preserves_existing_preferences_integrations_and_comments(self):
        original = '# Local comment\nmodel = "local"\n[mcp_servers.example]\ncommand = "example"\n'
        self.put(self.codex, original)
        old = {'model': 'local', 'permissions': {'deny': ['Read(.env)']},
               'enabledPlugins': {'local@example': False}, 'hooks': {'Stop': []}}
        self.put(self.claude, json.dumps(old))
        self.assertEqual(self.run_config(), 0)
        self.assertTrue(self.codex.read_text().endswith(original))
        self.assertEqual(tomllib.loads(self.codex.read_text())['model'], 'local')
        new = json.loads(self.claude.read_text())
        self.assertEqual({key: new[key] for key in old}, old)
        self.assertEqual(next(self.codex.parent.glob('config.toml.workstation-backup-*')).read_text(), original)
        self.assertEqual(json.loads(next(self.claude.parent.glob('settings.json.workstation-backup-*')).read_text()), old)
        self.assertEqual(self.run_config('doctor'), 0)

    def test_repository_updates_and_local_edits(self):
        self.assertEqual(self.run_config(), 0)
        codex, claude = config.defaults()
        self.put(self.claude, json.dumps({**claude, 'autoUpdatesChannel': 'stable', 'local': True}))
        changed_codex = {**codex, 'model_reasoning_effort': 'high', 'web_search': 'cached'}
        changed_claude = {**claude, 'model': 'sonnet', 'autoUpdatesChannel': 'latest'}
        with mock.patch.object(config, 'defaults', return_value=(changed_codex, changed_claude)):
            self.assertEqual(self.run_config('doctor'), 1)
            self.assertEqual(self.run_config(), 0)
            self.assertEqual(tomllib.loads(self.codex.read_text()), changed_codex)
            self.assertEqual(json.loads(self.claude.read_text()),
                             {'model': 'sonnet', 'autoUpdatesChannel': 'stable', 'local': True})
            before = self.snapshot()
            self.assertEqual(self.run_config(), 0)
            self.assertEqual(before, self.snapshot())

    def test_locally_changed_managed_toml_block_is_retained_and_reported(self):
        self.assertEqual(self.run_config(), 0)
        self.put(self.codex, self.codex.read_text().replace('medium', 'high'))
        before = self.snapshot()
        self.assertEqual(self.run_config(), 0)
        self.assertEqual(self.run_config('doctor'), 1)
        self.assertEqual(before, self.snapshot())

    def test_malformed_configuration_prevents_all_writes(self):
        for path, text in [(self.claude, '{broken'), (self.codex, '[broken'),
                           (self.claude, '[]'), (self.claude, '{"model":"a","model":"b"}')]:
            with self.subTest(text=text):
                self.put(path, text)
                before = self.snapshot()
                self.assertEqual(self.run_config(), 1)
                self.assertEqual(before, self.snapshot())
                path.unlink()

    def test_interrupted_apply_can_adopt_matching_block(self):
        self.assertEqual(self.run_config(), 0)
        (self.home / config.STATE).unlink()
        before = self.codex.read_bytes(), self.claude.read_bytes()
        self.assertEqual(self.run_config(), 0)
        self.assertEqual(before, (self.codex.read_bytes(), self.claude.read_bytes()))
        self.assertEqual(self.run_config('doctor'), 0)

    def test_preexisting_tables_multiline_strings_and_dotted_keys_are_preserved(self):
        original = 'notes = """\nmodel = "inside a string"\n"""\ntui.theme = "dark"\n'
        self.put(self.codex, original)
        self.assertEqual(self.run_config(), 0)
        data = tomllib.loads(self.codex.read_text())
        self.assertEqual(data['tui'], {'theme': 'dark'})
        self.assertEqual(data['notes'], tomllib.loads(original)['notes'])
        self.assertTrue(self.codex.read_text().endswith(original))

    def test_network_default_is_enabled_without_changing_user_root_key_scope(self):
        original = 'local_preference = "kept"\n[mcp_servers.example]\ncommand = "example"\n'
        self.put(self.codex, original)
        self.assertEqual(self.run_config(), 0)
        data = tomllib.loads(self.codex.read_text())
        self.assertEqual(data['sandbox_mode'], 'workspace-write')
        self.assertIs(data['sandbox_workspace_write']['network_access'], True)
        self.assertEqual(data['local_preference'], 'kept')
        self.assertEqual(data['mcp_servers'], {'example': {'command': 'example'}})
        self.assertTrue(self.codex.read_text().endswith(original))

    def test_existing_network_table_and_sandbox_choice_take_precedence(self):
        original = ('sandbox_mode = "read-only"\n[sandbox_workspace_write]\n'
                    'network_access = false\nwritable_roots = ["/custom"]\n')
        self.put(self.codex, original)
        self.assertEqual(self.run_config(), 0)
        data = tomllib.loads(self.codex.read_text())
        self.assertEqual(data['sandbox_mode'], 'read-only')
        self.assertEqual(data['sandbox_workspace_write'],
                         {'network_access': False, 'writable_roots': ['/custom']})
        self.assertTrue(self.codex.read_text().endswith(original))
        self.assertEqual(self.run_config('doctor'), 0)

    def test_existing_partial_network_table_is_preserved_as_a_local_override(self):
        original = '[sandbox_workspace_write]\nexclude_slash_tmp = true\n'
        self.put(self.codex, original)
        self.assertEqual(self.run_config(), 0)
        self.assertEqual(tomllib.loads(self.codex.read_text())['sandbox_workspace_write'],
                         {'exclude_slash_tmp': True})

    def test_previous_scalar_only_install_receives_new_network_defaults(self):
        previous = {'model': 'gpt-6.1-sol', 'model_reasoning_effort': 'medium'}
        _, claude = config.defaults()
        with mock.patch.object(config, 'defaults', return_value=(previous, claude)):
            self.assertEqual(self.run_config(), 0)
        self.assertEqual(self.run_config(), 0)
        self.assertIs(tomllib.loads(self.codex.read_text())['sandbox_workspace_write']['network_access'], True)
        self.assertEqual(self.run_config('doctor'), 0)

    def test_invalid_baseline_directory_and_custom_roots_are_rejected(self):
        self.put(self.home / config.STATE, '{"version": 2}')
        before = self.snapshot()
        self.assertEqual(self.run_config(), 1)
        self.assertEqual(before, self.snapshot())
        (self.home / config.STATE).unlink()
        self.codex.mkdir(parents=True)
        self.assertEqual(self.run_config(), 1)
        self.assertFalse(self.claude.exists())
        self.codex.rmdir()
        with mock.patch.dict(os.environ, {'CODEX_HOME': str(self.home / 'custom')}):
            self.assertEqual(self.run_config(), 1)
        self.assertFalse(self.claude.exists())

    def test_linked_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            try:
                (self.home / '.codex').symlink_to(directory, target_is_directory=True)
            except OSError:
                self.skipTest('Host does not permit symlinks')
            self.assertEqual(self.run_config(), 1)
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertFalse(self.claude.exists())


if __name__ == '__main__':
    unittest.main()
