import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dotfiles_setup', ROOT / 'setup.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)

    def run_setup(self, command, platform='macos', *extra):
        return setup.main([command, '--home', str(self.home), '--platform', platform, *extra])

    def snapshot(self):
        return {str(p.relative_to(self.home)): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.home.rglob('*') if p.is_file()}

    def test_preview_writes_nothing(self):
        self.assertEqual(self.run_setup('plan'), 0)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(self.run_setup('doctor'), 1)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_apply_is_idempotent_for_both_platforms(self):
        for platform in ['windows', 'macos']:
            with self.subTest(platform=platform):
                self.home = Path(self.temp.name) / platform
                self.home.mkdir()
                self.assertEqual(self.run_setup('apply', platform), 0)
                before = self.snapshot()
                self.assertEqual(self.run_setup('apply', platform), 0)
                self.assertEqual(self.snapshot(), before)
                self.assertEqual(self.run_setup('doctor', platform), 0)

    def test_preserves_profiles_identity_and_backups(self):
        original = '# Local preferences\nalias mine="echo hello"\n'
        (self.home / '.zshrc').write_text(original, encoding='utf-8')
        identity = '[user]\n\tname = Current User\n\temail = current@example.com\n'
        (self.home / '.gitconfig').write_text(identity, encoding='utf-8')
        self.assertEqual(self.run_setup('apply'), 0)
        self.assertTrue((self.home / '.zshrc').read_text().startswith(original))
        self.assertTrue((self.home / '.gitconfig').read_text().startswith(identity))
        backups = list(self.home.glob('.zshrc.workstation-backup-*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), original)

    def test_conflict_prevents_partial_apply(self):
        target = self.home / '.config/workstation/shell.sh'
        target.parent.mkdir(parents=True)
        target.write_text('custom', encoding='utf-8')
        before = self.snapshot()
        self.assertEqual(self.run_setup('apply'), 1)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.run_setup('apply', 'macos', '--force'), 0)
        self.assertEqual(next(target.parent.glob('shell.sh.workstation-backup-*')).read_text(), 'custom')

    def test_malformed_block_prevents_writes(self):
        (self.home / '.zshrc').write_text(setup.START, encoding='utf-8')
        before = self.snapshot()
        self.assertEqual(self.run_setup('apply'), 1)
        self.assertEqual(self.snapshot(), before)

    def test_managed_block_update_preserves_surroundings(self):
        text = f'before\n{setup.START}\nold\n{setup.END}\nafter\n'
        self.assertEqual(setup.block(text, 'new'),
                         f'before\n{setup.START}\nnew\n{setup.END}\nafter\n')

    def test_directory_conflict_prevents_writes(self):
        (self.home / '.config/workstation/shell.sh').mkdir(parents=True)
        self.assertEqual(self.run_setup('apply'), 1)
        self.assertFalse((self.home / '.bashrc').exists())

    def test_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'profile'
            target.write_text('untouched', encoding='utf-8')
            try:
                (self.home / '.zshrc').symlink_to(target)
            except OSError:
                self.skipTest('Host does not permit symlinks')
            self.assertEqual(self.run_setup('apply'), 1)
            self.assertEqual(target.read_text(), 'untouched')

    def test_linked_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            try:
                (self.home / '.config').symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest('Host does not permit symlinks')
            self.assertEqual(self.run_setup('apply'), 1)
            self.assertEqual(list(Path(outside).iterdir()), [])
            self.assertFalse((self.home / '.bashrc').exists())

    def test_available_shells_can_load_shared_config(self):
        if os.name == 'nt':
            # Windows' generic bash.exe may be a WSL launcher, not Git Bash.
            git = shutil.which('git')
            bash = Path(git).parent.parent / 'bin/bash.exe' if git else None
            shells = [str(bash)] if bash and bash.is_file() else []
        else:
            shells = [shell for shell in ['bash', 'zsh'] if shutil.which(shell)]
        if not shells:
            self.skipTest('Bash/Zsh is not on PATH')
        self.assertEqual(self.run_setup('apply'), 0)
        for shell in shells:
            command = '. "$HOME/.config/workstation/shell.sh"; alias ll; before="$PATH"; '
            command += '. "$HOME/.config/workstation/shell.sh"; test "$PATH" = "$before"'
            result = subprocess.run([shell, '-c', command], cwd=self.home,
                                    env=dict(os.environ, HOME=str(self.home)), capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f'{shell}: {result.stdout} {result.stderr}')
            self.assertIn('ls -l', result.stdout)

    @unittest.skipUnless(shutil.which('git'), 'Git is required for include validation')
    def test_git_resolves_include_and_keeps_identity(self):
        (self.home / '.gitconfig').write_text('[user]\nname = Current User\n', encoding='utf-8')
        self.assertEqual(self.run_setup('apply'), 0)
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                   GIT_CONFIG_GLOBAL=str(self.home / '.gitconfig'), GIT_CONFIG_NOSYSTEM='1')
        for key, expected in [('user.name', 'Current User'), ('alias.co', 'checkout'),
                              ('core.autocrlf', 'input')]:
            result = subprocess.run(['git', 'config', '--includes', '--global', '--get', key],
                                    env=env, cwd=self.home, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), expected)


if __name__ == '__main__':
    unittest.main()
