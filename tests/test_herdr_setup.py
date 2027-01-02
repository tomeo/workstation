import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('herdr_setup', ROOT / 'shared/herdr_setup.py')
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


class FakeNative:
    def __init__(self, home):
        self.home, self.calls, self.plugins = home, [], []
        self.account, self.denied = 'example@example.test', False

    def run(self, args, check=True):
        args = [str(arg) for arg in args]
        self.calls.append(args)
        code, output = 0, ''
        if args[:3] == ['herdr', 'plugin', 'list']:
            code = 1 if self.denied else 0
            output = json.dumps({'result': {'plugins': self.plugins}})
        elif args[:3] == ['herdr', 'plugin', 'link']:
            self.plugins = [{'plugin_id': h.PLUGIN, 'enabled': True, 'plugin_root': args[3]}]
        elif args[:3] == ['herdr', 'plugin', 'config-dir']:
            output = str(self.home / '.config/herdr/plugin-config/webar')
        elif args[:3] == ['wsg', 'graph', 'status']:
            code = 0 if self.account else 2
            output = json.dumps({'user': self.account})
        elif args[:3] != ['herdr', 'server', 'reload-config']:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, code, stdout=output, stderr='')


class HerdrSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve() / 'home with spaces'
        self.home.mkdir()
        self.native = FakeNative(self.home)
        self.python = self.home / 'runtime/python'
        patcher = mock.patch.dict(os.environ, APPDATA=str(self.home / 'AppData/Roaming'))
        patcher.start()
        self.addCleanup(patcher.stop)

    def apply(self, platform='macos'):
        return h.manage(self.home, platform, self.native, self.python)

    def snapshot(self):
        return {str(p.relative_to(self.home)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.home.rglob('*') if p.is_file()}

    def test_apply_and_repeat_merge_config_and_preserve_local_settings(self):
        config = self.home / '.config/herdr/config.toml'
        config.parent.mkdir(parents=True)
        original = ('# Personal config\n[terminal]\ndefault_shell = "zsh"\n[ui]\ncustom_value = 7\n'
                    'tab_bar_right = [{type="text", text="keep"}, '
                    '{type="command", command="python /legacy/bin/status-entry inkorgen"}, '
                    '{type="command", command="/legacy/bin/inkorgen"}]\n')
        config.write_text(original)
        self.assertEqual(self.apply(), 0)
        data = tomllib.loads(config.read_text())
        self.assertEqual(data['terminal']['default_shell'], 'zsh')
        self.assertEqual(data['ui']['custom_value'], 7)
        self.assertEqual(data['theme']['name'], 'solarized')
        entries = data['ui']['tab_bar_right']
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[-1]['text'], 'keep')
        self.assertTrue(all(str(self.python) in row['command'] for row in entries[:2]))
        self.assertNotIn('inkorgen', config.read_text())
        self.assertNotIn('gritten', config.read_text())
        self.assertEqual(next(config.parent.glob('config.toml.workstation-backup-*')).read_text(), original)
        before, calls = self.snapshot(), len(self.native.calls)
        self.assertEqual(self.apply(), 0)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(any(args[:3] == ['herdr', 'plugin', 'link'] for args in self.native.calls[calls:]))

    def test_runtime_manifest_uses_absolute_interpreter_for_every_hook_and_pane(self):
        self.apply()
        plugin = self.home / '.local/share/workstation/herdr/webar'
        manifest = tomllib.loads((plugin / 'herdr-plugin.toml').read_text())
        self.assertIn('macos', manifest['platforms'])
        self.assertIn('windows', manifest['platforms'])
        for group in ['panes', 'startup', 'events', 'actions']:
            for entry in manifest[group]:
                self.assertEqual(entry['command'][0], str(self.python))
                self.assertEqual(entry['command'][1], str(plugin / 'launch.py'))
        self.assertFalse(list(plugin.glob('test_*')))
        self.assertEqual(sorted(p.name for p in (plugin.parent / 'bin').iterdir()),
                         sorted(['status-entry', *h.PROVIDERS]))

    def test_windows_uses_appdata_and_quoted_runtime_paths(self):
        self.apply('windows')
        config = self.home / 'AppData/Roaming/herdr/config.toml'
        for row in tomllib.loads(config.read_text())['ui']['tab_bar_right']:
            self.assertTrue(row['command'].startswith('call '))
            self.assertIn('"', row['command'])
            self.assertNotIn('%USERPROFILE%', row['command'])

    def test_missing_signin_warns_without_starting_login_or_copying_sessions(self):
        self.native.account = None
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(self.apply(), 0)
        self.assertIn('wsg graph login', output.getvalue())
        self.assertFalse(any('login' in args for args in self.native.calls))
        self.assertFalse((self.home / '.config/herdr/plugin-config/webar/settings.json').exists())

    def test_existing_personal_plugin_settings_are_kept_exactly(self):
        settings = self.home / '.config/herdr/plugin-config/webar/settings.json'
        settings.parent.mkdir(parents=True)
        content = '{"account":"chosen@example.test","todo":"~/my-tasks.md","other":true}\n'
        settings.write_text(content)
        self.apply()
        self.assertEqual(settings.read_text(), content)
        self.assertFalse(any(args[:2] == ['wsg', 'graph'] for args in self.native.calls))

    def test_server_access_denial_warns_without_stopping_or_changing_access_policy(self):
        self.native.denied = True
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(self.apply(), 0)
        self.assertIn('authorized terminal', output.getvalue())
        self.assertFalse(any(args[:3] == ['herdr', 'plugin', 'link'] for args in self.native.calls))
        self.assertFalse(any('stop' in args or 'restart' in args or '--allow-unelevated-clients' in args for args in self.native.calls))

    def test_disabled_plugin_is_not_reenabled(self):
        self.native.plugins = [{'plugin_id': h.PLUGIN, 'enabled': False, 'plugin_root': '/old/plugin'}]
        self.apply()
        self.assertFalse(any(args[:3] == ['herdr', 'plugin', 'link'] for args in self.native.calls))

    def test_invalid_config_is_preserved(self):
        config = self.home / '.config/herdr/config.toml'
        config.parent.mkdir(parents=True)
        config.write_text('[broken')
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(config.read_text(), '[broken')
        self.assertEqual(self.native.calls, [])

    def test_runtime_reuses_healthy_environment_and_repairs_failed_install(self):
        calls = []
        python = self.home / '.local/share/workstation/herdr/runtime/bin/python'
        healthy = False
        def run(args, check=True):
            nonlocal healthy
            calls.append(args)
            if 'venv' in args:
                python.parent.mkdir(parents=True, exist_ok=True)
                python.touch()
            if 'pip' in args:
                healthy = True
            return subprocess.CompletedProcess(args, 0 if healthy or '-c' not in args else 1)
        native = mock.Mock(run=run)
        self.assertEqual(h.prepare_runtime(self.home, 'macos', native), python)
        self.assertTrue(any('pip' in args for args in calls))
        calls.clear()
        h.prepare_runtime(self.home, 'macos', native)
        self.assertEqual(len(calls), 1)
        self.assertIn('-c', calls[0])
        healthy = False
        calls.clear()
        h.prepare_runtime(self.home, 'macos', native)
        self.assertTrue(any('--force-reinstall' in args for args in calls))

    def test_native_resolves_command_wrappers_on_path(self):
        directory = self.home / 'fake bin'
        directory.mkdir()
        script = directory / ('workstation-herdr-check.cmd' if os.name == 'nt' else 'workstation-herdr-check')
        script.write_text('@echo off\necho worked\n' if os.name == 'nt' else '#!/bin/sh\necho worked\n')
        script.chmod(0o700)
        with mock.patch.dict(os.environ, PATH=str(directory) + os.pathsep + os.environ.get('PATH', '')):
            self.assertEqual(h.Native().run(['workstation-herdr-check']).stdout.strip(), 'worked')

    def test_mac_metrics_use_available_memory_and_real_swap_in_counters(self):
        metrics = runpy.run_path(str(ROOT / 'shared/herdr/bin/trycket'))
        virtual = type('Memory', (), {'total': 100, 'available': 30})()
        cpu = type('Cpu', (tuple,), {'idle': 4})((3, 4, 3))
        psutil = type('Psutil', (), {'virtual_memory': lambda self: virtual,
                                    'cpu_times': lambda self: cpu,
                                    'swap_memory': lambda self: type('Swap', (), {'sin': 8192})()})()
        with mock.patch.dict(sys.modules, psutil=psutil), mock.patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(metrics['memory'](), (70, 100, 30))
            self.assertEqual(metrics['cpu_ticks'](), (6, 10))
            self.assertEqual(metrics['pages_in'](), 8192 / metrics['PAGE_BYTES'])


if __name__ == '__main__':
    unittest.main()
