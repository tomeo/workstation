import contextlib
import copy
import io
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('workbench_setup', Path(__file__).resolve().parents[1] / 'shared/workbench.py')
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
        self.clone_failure = False
        self.newer = False

    def run(self, args, allowed=()):
        self.calls.append(args)
        if args[:2] == ['gh', 'auth']:
            if self.auth_failure:
                raise RuntimeError('No authentication')
        elif 'clone' in args:
            if self.clone_failure:
                raise RuntimeError('git failed (128)')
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


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.data = m.load()
        self.item = copy.deepcopy(self.data)
        self.target = self.home / self.item['directory']
        self.native = Fake(self.target, self.item)

    def test_preview_has_no_commands_or_writes(self):
        m.manage('plan', self.home, self.native, self.data)
        self.assertEqual(self.native.calls, [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_new_clone_uses_github_cli_sign_in_and_exact_pin(self):
        m.manage('apply', self.home, self.native, self.data)
        self.assertIn(['git', *m.CREDENTIALS, 'clone', '--no-checkout', 'https://github.com/tomeo/workbench.git',
                       str(self.target)], self.native.calls)
        self.assertIn(['git', '-C', str(self.target), 'checkout', '--detach', self.item['revision']], self.native.calls)
        self.assertEqual(self.native.streams[0][1:3], [str(self.target / 'bootstrap.py'), 'apply'])
        self.assertNotIn('--replace', self.native.streams[0])

    def test_dirty_checkout_stops_before_upstream_execution(self):
        self.target.mkdir(parents=True)
        self.native.dirty = ' M local-file'
        with self.assertRaisesRegex(ValueError, 'local changes'):
            m.manage('apply', self.home, self.native, self.data)
        self.assertEqual(self.native.streams, [])
        self.assertFalse(any('fetch' in args for args in self.native.calls))

    def test_https_origin_of_same_repository_is_accepted(self):
        self.target.mkdir(parents=True)
        self.native.origin = 'https://github.com/tomeo/workbench'
        self.assertEqual(m.prepare(self.item, self.home, self.native), self.target)

    def test_checkout_lives_beside_workstation(self):
        self.assertEqual(self.data['directory'], 'code/tomeo/workbench')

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
        self.assertIn(['git', *m.CREDENTIALS, '-C', str(self.target), 'fetch', 'https://github.com/tomeo/workbench.git',
                       self.item['revision']], self.native.calls)
        self.assertIn(['git', '-C', str(self.target), 'merge', '--ff-only', self.item['revision']], self.native.calls)
        self.assertFalse(any('reset' in args or 'checkout' in args for args in self.native.calls))

    def test_newer_checkout_is_not_reset(self):
        self.target.mkdir(parents=True)
        self.native.head = 'b' * 40
        self.native.newer = True
        with self.assertRaisesRegex(ValueError, 'differs from'):
            m.prepare(self.item, self.home, self.native)
        self.assertEqual(self.native.head, 'b' * 40)

    def test_missing_sign_in_warns_and_continues_without_cloning(self):
        self.native.auth_failure = True
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(m.manage('apply', self.home, self.native, self.data), 0)
        self.assertIn('gh auth login', output.getvalue())
        self.assertEqual(self.native.calls, [['gh', 'auth', 'status']])
        self.assertEqual(self.native.streams, [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_missing_repository_access_warns_and_continues(self):
        self.native.clone_failure = True
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(m.manage('apply', self.home, self.native, self.data), 0)
        self.assertIn('WARNING: skipped private Workbench', output.getvalue())
        self.assertEqual(self.native.streams, [])

    def test_apply_does_not_force_private_file_replacement(self):
        m.manage('apply', self.home, self.native, self.data)
        self.assertEqual(self.native.streams[0][-1], 'apply')
        self.assertNotIn('--replace', self.native.streams[0])


if __name__ == '__main__':
    unittest.main()
