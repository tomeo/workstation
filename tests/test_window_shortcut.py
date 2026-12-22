import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('window_shortcut', Path(__file__).resolve().parents[1] / 'macos/window_shortcut.py')
w = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w)
CUSTOM = {'enabled': True, 'value': {'parameters': [96, 50, 1048576], 'type': 'standard'}}
OTHER = {'enabled': False, 'value': {'parameters': [65535, 53, 0], 'type': 'standard'}}


class FakeNative:
    def __init__(self, entry=None):
        self.hotkeys = {'60': OTHER}
        if entry is not None:
            self.hotkeys[w.NEXT_WINDOW] = entry
        self.writes = 0
        self.activations = 0

    def entry(self):
        return self.hotkeys.get(w.NEXT_WINDOW)

    def set_entry(self, entry):
        if entry is None:
            self.hotkeys.pop(w.NEXT_WINDOW, None)
        else:
            self.hotkeys[w.NEXT_WINDOW] = entry
        self.writes += 1

    def activate(self):
        self.activations += 1
        return True


class WindowShortcutTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)

    def test_plan_has_no_files_or_native_calls(self):
        w.manage('plan', self.home, object())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_apply_sets_shortcut_keeps_other_hotkeys_and_repeat_is_noop(self):
        native = FakeNative(CUSTOM)
        self.assertEqual(w.manage('apply', self.home, native), 0)
        self.assertEqual(w.normalize(native.entry()), w.DESIRED)
        self.assertEqual(native.hotkeys['60'], OTHER)
        self.assertEqual(native.activations, 1)
        state = w.state_path(self.home)
        original = state.read_bytes()
        self.assertEqual(json.loads(original)['previous'], CUSTOM)
        self.assertEqual(w.manage('apply', self.home, native), 0)
        self.assertEqual(native.writes, 1)
        self.assertEqual(state.read_bytes(), original)
        self.assertEqual(w.manage('doctor', self.home, native), 0)

    def test_restore_returns_to_macos_default_when_no_entry_existed(self):
        native = FakeNative()
        w.manage('apply', self.home, native)
        self.assertEqual(w.manage('restore', self.home, native), 0)
        self.assertIsNone(native.entry())
        self.assertFalse(w.state_path(self.home).exists())
        self.assertEqual(w.manage('doctor', self.home, native), 1)

    def test_restore_returns_previous_custom_shortcut(self):
        native = FakeNative(CUSTOM)
        w.manage('apply', self.home, native)
        w.manage('restore', self.home, native)
        self.assertEqual(native.entry(), CUSTOM)

    def test_local_change_after_apply_is_preserved_unless_forced(self):
        native = FakeNative()
        w.manage('apply', self.home, native)
        native.hotkeys[w.NEXT_WINDOW] = OTHER
        self.assertEqual(w.manage('apply', self.home, native), 0)
        self.assertEqual(native.entry(), OTHER)
        self.assertEqual(w.manage('restore', self.home, native), 0)
        self.assertEqual(native.entry(), OTHER)
        w.manage('apply', self.home, native)
        native.hotkeys[w.NEXT_WINDOW] = OTHER
        w.manage('apply', self.home, native, force=True)
        self.assertEqual(w.normalize(native.entry()), w.DESIRED)
        # The original backup is kept, so restore still returns to the earlier shortcut.
        self.assertEqual(json.loads(w.state_path(self.home).read_text())['previous'], OTHER)

    def test_unknown_state_and_linked_paths_are_refused(self):
        state = w.state_path(self.home)
        state.parent.mkdir(parents=True)
        state.write_text('{"owner": "someone-else", "version": 1, "previous": null}')
        with self.assertRaises(ValueError):
            w.manage('apply', self.home, FakeNative())
        state.unlink()
        state.parent.rmdir()
        target = self.home / 'elsewhere'
        target.mkdir()
        try:
            state.parent.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest('Symbolic links are not available')
        with self.assertRaises(ValueError):
            w.manage('apply', self.home, FakeNative())

    def test_restore_without_state_changes_nothing(self):
        native = FakeNative(CUSTOM)
        with self.assertRaises(ValueError):
            w.manage('restore', self.home, native)
        self.assertEqual(native.writes, 0)

    def test_native_round_trip_keeps_domain_and_only_changes_hotkey(self):
        domain = {'AppleSymbolicHotKeys': {'60': OTHER}, 'Unrelated': 'kept'}
        calls = []

        class Result:
            def __init__(self, stdout=b''):
                self.stdout, self.stderr, self.returncode = stdout, b'', 0

        class Recording(w.Native):
            def command(self, *args, input=None, check=True):
                calls.append(args)
                if args[1] == 'export':
                    return Result(w.plistlib.dumps(domain))
                domain.clear()
                domain.update(w.plistlib.loads(input))
                return Result()

        Recording().set_entry(w.DESIRED)
        self.assertEqual(domain['Unrelated'], 'kept')
        self.assertEqual(domain['AppleSymbolicHotKeys']['60'], OTHER)
        self.assertEqual(domain['AppleSymbolicHotKeys'][w.NEXT_WINDOW], w.DESIRED)
        self.assertIn(('/usr/bin/defaults', 'import', w.DOMAIN, '-'), calls)


if __name__ == '__main__':
    unittest.main()
