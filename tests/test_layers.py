import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('layers', Path(__file__).resolve().parents[1] / 'shared/layers.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


class Fake:
    def __init__(self, target, item):
        self.target, self.item = target, item
        self.head = item['revision']
        self.origin = item['repository']
        self.dirty = ''
        self.calls = []
        self.streams = []
        self.auth_failure = False
        self.newer = False

    def run(self, args, allowed=()):
        self.calls.append(args)
        if args[:2] == ['gh', 'auth']:
            if self.auth_failure:
                raise RuntimeError('No authentication')
        elif args[1] == 'clone':
            self.target.mkdir(parents=True)
        elif '--show-toplevel' in args:
            return self.target.as_posix()
        elif args[-1] == 'origin':
            return self.origin
        elif '--porcelain' in args:
            return self.dirty
        elif args[-1] == 'HEAD':
            return self.head
        elif 'checkout' in args or 'merge' in args:
            if not self.newer:
                self.head = args[-1]
        return ''

    def stream(self, args):
        self.streams.append(args)


class LayerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.data = m.load()
        self.item = copy.deepcopy(self.data['shared'])
        self.target = self.home / self.item['directory']
        self.native = Fake(self.target, self.item)

    def test_preview_has_no_commands_or_writes(self):
        for layer in ['shared', 'personal']:
            m.manage(layer, 'plan', self.home, self.native, self.data)
        self.assertEqual(self.native.calls, [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_new_clone_uses_ssh_and_exact_pin(self):
        m.manage('shared', 'apply', self.home, self.native, self.data)
        self.assertIn(['git', 'clone', '--no-checkout', self.item['repository'], str(self.target)], self.native.calls)
        self.assertEqual(self.native.streams[0][1:3], [str(self.target / 'scripts/integrate.py'), 'apply'])
        self.assertEqual(self.native.streams[0][-2:], ['--root', str(self.home / 'code/wesports')])

    def test_dirty_checkout_stops_before_upstream_execution(self):
        self.target.mkdir(parents=True)
        self.native.dirty = ' M local-file'
        with self.assertRaisesRegex(ValueError, 'local changes'):
            m.manage('shared', 'apply', self.home, self.native, self.data)
        self.assertEqual(self.native.streams, [])
        self.assertFalse(any('fetch' in args for args in self.native.calls))

    def test_wrong_origin_is_preserved(self):
        self.target.mkdir(parents=True)
        self.native.origin = 'git@github.com:someone/else.git'
        with self.assertRaisesRegex(ValueError, 'different origin'):
            m.prepare(self.item, self.home, self.native)
        self.assertEqual(self.native.streams, [])

    def test_old_clean_checkout_is_only_fast_forwarded(self):
        self.target.mkdir(parents=True)
        self.native.head = 'a' * 40
        m.prepare(self.item, self.home, self.native)
        self.assertIn(['git', '-C', str(self.target), 'merge', '--ff-only', self.item['revision']], self.native.calls)
        self.assertFalse(any('reset' in args or 'checkout' in args for args in self.native.calls))

    def test_newer_checkout_is_not_reset(self):
        self.target.mkdir(parents=True)
        self.native.head = 'b' * 40
        self.native.newer = True
        with self.assertRaisesRegex(ValueError, 'differs from'):
            m.prepare(self.item, self.home, self.native)
        self.assertEqual(self.native.head, 'b' * 40)

    def test_auth_failure_does_not_clone(self):
        self.native.auth_failure = True
        with self.assertRaisesRegex(RuntimeError, 'authentication'):
            m.manage('shared', 'apply', self.home, self.native, self.data)
        self.assertEqual(self.native.calls, [['gh', 'auth', 'status']])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_personal_layer_uses_conflict_preserving_shared_mode(self):
        item = self.data['personal']
        native = Fake(self.home / item['directory'], item)
        m.manage('personal', 'apply', self.home, native, self.data)
        self.assertEqual(native.streams[0][-2:], ['apply', '--after-shared'])
        self.assertNotIn('--replace', native.streams[0])


if __name__ == '__main__':
    unittest.main()
