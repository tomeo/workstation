import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cli_tools', ROOT / 'shared/cli_tools.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class FakeNative:
    def __init__(self, home, platform='macos'):
        self.home, self.platform = home, platform
        self.calls, self.downloads = [], []
        self.commands = {'gh': 'gh', 'npm': 'npm', 'npm.cmd': 'npm'}
        self.versions = {}
        self.denied = set()
        self.fail_pip = False
        self.fail_download = False

    def which(self, command):
        wrapper = self.home / 'bin' / (command + '.cmd' if self.platform == 'windows' else command)
        return str(wrapper) if wrapper.is_file() else self.commands.get(command)

    def run(self, args):
        args = [str(arg) for arg in args]
        self.calls.append(args)
        if args[:2] == ['gh', 'api']:
            if args[2].removeprefix('repos/') in self.denied:
                raise RuntimeError('Fixture access denied')
            return 'main'
        if args[-1] == '--version':
            return self.versions[args[0]]
        if args[0] == 'npm':
            name, version = args[-1].rsplit('@', 1)
            command = 'codex' if name == '@openai/codex' else name
            self.commands[command] = command
            self.versions[command] = '0.1.0' if version == 'latest' else version + '.15.0'
            return ''
        if args[1:3] == ['-m', 'venv']:
            root = Path(args[3])
            scripts = root / ('Scripts' if self.platform == 'windows' else 'bin')
            scripts.mkdir(parents=True, exist_ok=True)
            (scripts / ('python.exe' if self.platform == 'windows' else 'python')).write_text('fixture')
            return ''
        if args[1:4] == ['-m', 'pip', 'install']:
            if self.fail_pip:
                raise RuntimeError('Fixture pip failure')
            scripts = Path(args[0]).parent
            command = {'wsg-cli': 'wsg', 'wa-cli': 'wa', 'fb-cli': 'fb'}[scripts.parent.name]
            entry = scripts / (command + '.exe' if self.platform == 'windows' else command)
            entry.write_text('#!/bin/sh\necho fixture-command\n')
            entry.chmod(0o755)
            return ''
        raise AssertionError(args)

    def archive(self, repository, path):
        self.downloads.append(repository)
        if self.fail_download:
            raise RuntimeError('Fixture archive failure')
        path.write_bytes(b'fixture archive; never executed')


class CliToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.native = FakeNative(self.home)
        self.programs = [p for p in c.catalog.load()[0]['programs'] if p['id'] in ['wsg-cli', 'wa-cli', 'fb-cli', 'codex', 'pnpm']]

    def run_setup(self):
        return c.manage(self.home, self.native.platform, self.native, self.programs)

    def test_install_all_and_repeat_without_downloads_or_reinstallation(self):
        self.assertEqual(self.run_setup(), 0)
        before = len(self.native.calls), list(self.native.downloads)
        state = self.home / '.local/share/workstation/python-tools/wa-cli/.workstation.json'
        previous = state.read_bytes(), state.stat().st_mtime_ns
        self.assertEqual(self.native.versions['pnpm'].split('.')[0], '9')
        self.assertEqual(self.run_setup(), 0)
        self.assertEqual(self.native.downloads, before[1])
        self.assertEqual(state.read_bytes(), previous[0])
        self.assertEqual(state.stat().st_mtime_ns, previous[1])
        self.assertEqual(self.native.calls[before[0]:], [['pnpm', '--version']])
        self.assertEqual(self.native.downloads, ['tomeo/wa-cli', 'tomeo/fb-cli'])
        if os.name != 'nt':
            result = subprocess.run([str(self.home / 'bin/wa'), '--help'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertIn('fixture-command', result.stdout)

    def test_missing_access_warns_continues_and_authentication_retry_installs_missing(self):
        self.native.denied = {'tomeo/wa-cli', 'tomeo/fb-cli'}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(self.run_setup(), 0)
        text = output.getvalue()
        self.assertIn('WARNING: not installed: wa-cli, fb-cli', text)
        self.assertIn('gh auth login', text)
        self.assertIn('https://github.com/login/device', text)
        self.assertIn('run the same installer again', text)
        self.assertTrue((self.home / 'bin/wsg').exists())
        self.assertFalse((self.home / 'bin/wa').exists())
        self.assertEqual(self.native.downloads, [])
        self.native.denied.clear()
        self.run_setup()
        self.assertEqual(self.native.downloads, ['tomeo/wa-cli', 'tomeo/fb-cli'])
        installs = [args for args in self.native.calls if args[1:4] == ['-m', 'pip', 'install']]
        self.assertEqual(len(installs), 3)

    def test_failed_install_keeps_owned_state_and_can_be_retried(self):
        self.native.fail_pip = True
        with self.assertRaisesRegex(RuntimeError, 'pip failure'):
            self.run_setup()
        self.assertFalse((self.home / 'bin/wsg').exists())
        self.native.fail_pip = False
        self.assertEqual(self.run_setup(), 0)
        self.assertTrue((self.home / 'bin/wsg').exists())

    def test_download_access_failure_warns_and_can_be_retried(self):
        self.native.fail_download = True
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(self.run_setup(), 0)
        self.assertIn('WARNING: not installed: wa-cli, fb-cli', output.getvalue())
        self.native.fail_download = False
        self.assertEqual(self.run_setup(), 0)

    def test_existing_unmanaged_commands_and_directories_are_preserved(self):
        self.native.commands.update(wsg='existing-wsg', wa='existing-wa', fb='existing-fb')
        self.run_setup()
        self.assertEqual(self.native.downloads, [])
        self.assertFalse((self.home / '.local').exists())
        self.native.commands.pop('wsg')
        root = self.home / '.local/share/workstation/python-tools/wsg-cli'
        root.mkdir(parents=True)
        (root / 'personal-file').write_text('keep')
        with self.assertRaisesRegex(ValueError, 'not managed'):
            self.run_setup()
        self.assertEqual((root / 'personal-file').read_text(), 'keep')

    def test_windows_wrappers_are_relative_to_their_own_directory(self):
        self.native.platform = 'windows'
        self.run_setup()
        wrapper = (self.home / 'bin/wa.cmd').read_text()
        self.assertIn('%~dp0..\\.local\\share\\workstation\\python-tools\\wa-cli\\Scripts\\wa.exe', wrapper)
        self.assertIn('%*', wrapper)
        before = list(self.native.downloads)
        self.run_setup()
        self.assertEqual(self.native.downloads, before)

    def test_wrong_pnpm_major_is_changed_to_nine_once(self):
        self.native.commands['pnpm'] = 'pnpm'
        self.native.versions['pnpm'] = '12.1.0'
        self.run_setup()
        self.run_setup()
        self.assertEqual(sum(args == ['npm', 'install', '--global', 'pnpm@9'] for args in self.native.calls), 1)

    def test_missing_managed_entry_is_repaired_without_reinstalling_other_tools(self):
        self.run_setup()
        entry = self.home / '.local/share/workstation/python-tools/wa-cli/bin/wa'
        entry.unlink()
        before = len(self.native.calls)
        self.run_setup()
        self.assertTrue(entry.is_file())
        installs = [args for args in self.native.calls[before:] if args[1:4] == ['-m', 'pip', 'install']]
        self.assertEqual(len(installs), 1)
        self.assertIn('--force-reinstall', installs[0])
        self.assertEqual(self.native.downloads, ['tomeo/wa-cli', 'tomeo/fb-cli', 'tomeo/wa-cli'])

    def test_linked_installation_parent_is_preserved(self):
        outside = self.home / 'outside'
        outside.mkdir()
        try:
            (self.home / '.local').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('Host does not permit symlinks')
        target = next(p for p in self.programs if p['id'] == 'wsg-cli')['platforms']['macos']
        with self.assertRaisesRegex(ValueError, 'linked CLI path'):
            c.install_python(target, self.home, 'macos', self.native)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(self.native.calls, [])


if __name__ == '__main__':
    unittest.main()
