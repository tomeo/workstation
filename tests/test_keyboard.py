import importlib.util
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location('keyboard', Path(__file__).resolve().parents[1] / 'macos/keyboard.py')
k = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(k)
OTHER = {k.SRC: 0x700000004, k.DST: 0x700000005}
OLD = {k.SRC: k.CAPS, k.DST: 0x700000029}


class FakeNative:
    def __init__(self, mappings):
        self.current = mappings
        self.active = False
        self.writes = 0

    def mappings(self):
        return k.normalize(self.current)

    def set_mappings(self, mappings):
        self.current = k.normalize(mappings)
        self.writes += 1

    def loaded(self):
        return self.active

    def load(self, agent):
        self.active = True

    def unload(self):
        self.active = False


class KeyboardTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.native = FakeNative([OTHER, OLD])

    def apply(self):
        return k.manage('apply', self.home, self.native)

    def test_preview_has_no_files_or_native_calls(self):
        k.manage('plan', self.home, object())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_apply_and_repeat_preserve_other_keys_and_original_backup(self):
        self.apply()
        helper, agent, state = k.paths(self.home)
        original = state.read_bytes()
        self.assertEqual(self.native.current, [OTHER, k.MAPPING])
        self.assertEqual(json.loads(original)['previous_caps'], [OLD])
        self.assertTrue(helper.exists())
        self.assertEqual(plistlib.loads(agent.read_bytes())['StartInterval'], 30)
        self.apply()
        self.assertEqual(self.native.writes, 1)
        self.assertEqual(state.read_bytes(), original)
        self.assertFalse(list(self.home.rglob('*.backup-*')))
        self.assertEqual(k.manage('doctor', self.home, self.native), 0)

    def test_run_recovers_lost_mapping_and_preserves_new_other_mapping(self):
        self.apply()
        self.native.current = [OTHER]
        k.manage('run', self.home, self.native)
        self.assertEqual(self.native.current, [OTHER, k.MAPPING])
        k.manage('run', self.home, self.native)
        self.assertEqual(self.native.writes, 2)

    def test_restore_keeps_unrelated_changes_and_restores_original_caps(self):
        self.apply()
        extra = {k.SRC: 7, k.DST: 8}
        self.native.current.append(extra)
        k.manage('restore', self.home, self.native)
        self.assertEqual(self.native.current, [OTHER, extra, OLD])
        self.assertFalse(self.native.active)
        self.assertTrue(all(not p.exists() for p in k.paths(self.home)))
        self.assertEqual(len(list(self.home.rglob('*.restored-*'))), 1)

    def test_restore_preserves_new_external_caps_choice(self):
        self.apply()
        self.native.current = [OTHER, OLD]
        k.manage('restore', self.home, self.native)
        self.assertEqual(self.native.current, [OTHER, OLD])

    def test_restore_without_prior_caps_removes_only_managed_mapping(self):
        self.native.current = [OTHER]
        self.apply()
        k.manage('restore', self.home, self.native)
        self.assertEqual(self.native.current, [OTHER])

    def test_refuse_unknown_helper_before_native_write(self):
        helper, _, _ = k.paths(self.home)
        helper.parent.mkdir(parents=True)
        helper.write_text('user data')
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(helper.read_text(), 'user data')
        self.assertEqual(self.native.writes, 0)

    def test_malformed_current_mapping_does_not_create_backup_or_replace_keys(self):
        self.native.current = [{k.SRC: k.CAPS}]
        with self.assertRaises(KeyError):
            self.apply()
        self.assertFalse(k.paths(self.home)[2].exists())
        self.assertEqual(self.native.writes, 0)

    def test_normalize_native_numeric_strings(self):
        self.assertEqual(k.normalize([{k.SRC: hex(k.CAPS), k.DST: str(k.CONTROL)}]), [k.MAPPING])
        with self.assertRaises(ValueError):
            k.normalize([{k.SRC: True, k.DST: 0}])

    def test_native_failure_preserves_command_stdout_stderr_and_exit_code(self):
        result = subprocess.CompletedProcess(['fixture-tool'], 5,
                                             stdout='fixture conversion details\n',
                                             stderr='fixture permission error\n')
        with mock.patch.object(k.subprocess, 'run', return_value=result):
            with self.assertRaises(RuntimeError) as raised:
                k.Native().command('/bin/fixture-tool', 'bootstrap', 'fixture.plist')
            message = str(raised.exception)
            self.assertIn('/bin/fixture-tool bootstrap fixture.plist', message)
            self.assertIn('exit 5', message)
            self.assertIn('fixture conversion details', message)
            self.assertIn('fixture permission error', message)
            self.assertIs(k.Native().command('/bin/fixture-tool', check=False), result)

    def test_doctor_reports_missing_agent(self):
        self.apply()
        k.paths(self.home)[1].unlink()
        self.assertEqual(k.manage('doctor', self.home, self.native), 1)

    def test_conversion_failure_includes_unrecognized_mapping_output(self):
        native = k.Native()
        with mock.patch.object(native, 'command', side_effect=[
                subprocess.CompletedProcess([], 0, stdout='fixture unrecognized native output'),
                RuntimeError('fixture plutil conversion failed')]):
            with self.assertRaises(ValueError) as raised:
                native.mappings()
        self.assertIn('fixture unrecognized native output', str(raised.exception))
        self.assertIn('fixture plutil conversion failed', str(raised.exception))

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires native macOS hidutil')
    def test_native_mapping_readback_without_keyboard_mutation(self):
        self.assertIsInstance(k.Native().mappings(), list)

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires native macOS plutil')
    def test_native_openstep_output_conversion_without_keyboard_mutation(self):
        fixture = f'({{{k.SRC} = {k.CAPS}; {k.DST} = {k.CONTROL};}})'

        class ReadOnlyNative(k.Native):
            def command(self, *args, **kwargs):
                if args == ('/usr/bin/hidutil', 'property', '--get', 'UserKeyMapping'):
                    return subprocess.CompletedProcess(args, 0, stdout=fixture)
                if args[0] != '/usr/bin/plutil':
                    raise AssertionError('Unexpected native operation')
                return super().command(*args, **kwargs)

        self.assertEqual(ReadOnlyNative().mappings(), [k.MAPPING])


if __name__ == '__main__':
    unittest.main()
