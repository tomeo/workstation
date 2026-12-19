import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == 'nt', 'Requires POSIX executable fixtures')
class OneCommandInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.commands = self.home / 'commands'
        self.commands.mkdir()
        self.target = self.home / 'code/tomeo/workstation'
        self.log = self.home / 'calls.log'
        self.brew_target = self.home / 'homebrew/bin/brew'
        source = (ROOT / 'install.sh').read_text()
        source = source.replace('/opt/homebrew/bin/brew', str(self.brew_target)).replace('/usr/local/bin/brew', str(self.home / 'unused-brew'))
        self.script = self.home / 'install.sh'
        self.script.write_text(source)
        self.env = dict(os.environ, HOME=str(self.home), PATH=str(self.commands) + ':/usr/bin:/bin',
                        TARGET=str(self.target), CALL_LOG=str(self.log), ORIGIN='https://github.com/tomeo/workstation.git',
                        BRANCH='main', DIRTY='', FAIL_FETCH='', BREW_TARGET=str(self.brew_target),
                        READY_BREW=str(self.home / 'ready-brew'), INSTALLER=str(self.script),
                        BOOTSTRAP=str(self.home / 'bootstrap-fixture'), BREW_INSTALLER=str(self.home / 'brew-installer'))
        self.executable(self.commands / 'uname', '#!/bin/sh\necho Darwin\n')
        brew = '#!/bin/sh\ncase "$1" in shellenv) exit 0 ;; *) exit 8 ;; esac\n'
        self.executable(self.commands / 'brew', brew)
        self.executable(self.home / 'ready-brew', brew)
        (self.home / 'bootstrap-fixture').write_text('#!/bin/sh\necho complete-bootstrap >> "$CALL_LOG"\n')
        self.executable(self.commands / 'sudo', '''#!/bin/sh
test "$1" = -v || exit 9
echo sudo-authenticated >> "$CALL_LOG"
exit "${FAIL_SUDO:-0}"
''')
        self.env.pop('FAIL_SUDO', None)
        (self.home / 'brew-installer').write_text('''test "${NONINTERACTIVE:-}" = 1 || exit 9
test "$(tail -n 1 "$CALL_LOG")" = sudo-authenticated || exit 9
echo homebrew-installed >> "$CALL_LOG"
mkdir -p "$(dirname "$BREW_TARGET")"
cp "$READY_BREW" "$BREW_TARGET"
chmod +x "$BREW_TARGET"
''')
        self.executable(self.commands / 'curl', '''#!/bin/sh
for url in "$@"; do :; done
case "$url" in
  *tomeo/workstation/main/install.sh) cat "$INSTALLER" ;;
  *Homebrew/install/HEAD/install.sh) cat "$BREW_INSTALLER" ;;
  *) exit 9 ;;
esac
''')
        self.executable(self.commands / 'git', '''#!/bin/sh
echo "$*" >> "$CALL_LOG"
case "$*" in
  *"clone --branch main"*) mkdir -p "$TARGET"; cp "$BOOTSTRAP" "$TARGET/bootstrap.sh" ;;
  *--show-toplevel) echo "$TARGET" ;;
  *"remote get-url origin") echo "$ORIGIN" ;;
  *"status --porcelain") printf '%s' "$DIRTY" ;;
  *"symbolic-ref --quiet --short HEAD") echo "$BRANCH" ;;
  *"fetch https://github.com/tomeo/workstation.git main") test "$FAIL_FETCH" != 1 ;;
  *"merge --ff-only FETCH_HEAD") exit 0 ;;
  *) exit 8 ;;
esac
''')

    def executable(self, path, source):
        path.write_text(source)
        path.chmod(0o755)

    def existing(self):
        self.target.mkdir(parents=True)
        shutil.copyfile(self.home / 'bootstrap-fixture', self.target / 'bootstrap.sh')

    def run_installer(self):
        # Exercise the downloaded-script invocation used in the one-line command.
        command = '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/tomeo/workstation/main/install.sh)"'
        return subprocess.run(['/bin/bash', '-c', command], env=self.env, text=True, capture_output=True)

    def test_one_line_download_clones_public_repo_and_runs_full_bootstrap(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.log.read_text()
        self.assertIn('clone --branch main https://github.com/tomeo/workstation.git', calls)
        self.assertTrue(calls.rstrip().endswith('complete-bootstrap'))
        self.assertIn('finished successfully', result.stdout)

    def test_missing_homebrew_uses_official_installer_then_continues(self):
        (self.commands / 'brew').unlink()
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('homebrew-installed', self.log.read_text())
        self.assertIn('complete-bootstrap', self.log.read_text())

    def test_failed_sudo_authentication_stops_before_homebrew_installation(self):
        (self.commands / 'brew').unlink()
        self.env['FAIL_SUDO'] = '1'
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Installation stopped while Installing Homebrew', result.stderr)
        self.assertNotIn('homebrew-installed', self.log.read_text())
        self.assertNotIn('complete-bootstrap', self.log.read_text())

    def test_existing_checkout_fetches_https_and_only_fast_forwards(self):
        self.existing()
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.log.read_text()
        self.assertIn('fetch https://github.com/tomeo/workstation.git main', calls)
        self.assertIn('merge --ff-only FETCH_HEAD', calls)
        self.assertNotIn('reset', calls)

    def test_one_line_command_can_be_repeated_without_reinstalling_homebrew_or_recloning(self):
        (self.commands / 'brew').unlink()
        for _ in range(2):
            result = self.run_installer()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.log.read_text().splitlines()
        self.assertEqual(calls.count('homebrew-installed'), 1)
        self.assertEqual(sum('clone --branch main' in line for line in calls), 1)
        self.assertEqual(sum('fetch https://github.com/tomeo/workstation.git main' in line for line in calls), 1)
        self.assertEqual(calls.count('complete-bootstrap'), 2)

    def test_failed_bootstrap_can_be_retried_from_existing_checkout(self):
        (self.home / 'bootstrap-fixture').write_text('''#!/bin/sh
if [ ! -f "$HOME/completed-stage" ]; then
    echo completed-stage >> "$CALL_LOG"
    touch "$HOME/completed-stage"
fi
if [ "${FAIL_BOOTSTRAP:-0}" != 0 ]; then
    echo 'SETUP FAILED: fixture package download error' >&2
    exit 12
fi
echo complete-bootstrap >> "$CALL_LOG"
''')
        self.env['FAIL_BOOTSTRAP'] = '1'
        result = self.run_installer()
        self.assertEqual(result.returncode, 12)
        self.assertEqual(result.stderr.count('SETUP FAILED:'), 1)
        self.assertNotIn('Installation stopped while Installing all workstation', result.stderr)
        self.env['FAIL_BOOTSTRAP'] = '0'
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.log.read_text().splitlines()
        self.assertEqual(calls.count('completed-stage'), 1)
        self.assertEqual(calls.count('complete-bootstrap'), 1)
        self.assertEqual(sum('clone --branch main' in line for line in calls), 1)

    def test_dirty_checkout_stops_without_fetch_or_installation(self):
        self.existing()
        self.env['DIRTY'] = ' M local-file'
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('local changes', result.stderr)
        self.assertNotIn('fetch', self.log.read_text())
        self.assertNotIn('complete-bootstrap', self.log.read_text())

    def test_other_repository_is_preserved(self):
        self.existing()
        self.env['ORIGIN'] = 'https://github.com/someone/other.git'
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('different origin', result.stderr)
        self.assertNotIn('complete-bootstrap', self.log.read_text())

    def test_fetch_failure_is_visible_and_does_not_run_bootstrap(self):
        self.existing()
        self.env['FAIL_FETCH'] = '1'
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Installation stopped while Fetching', result.stderr)
        self.assertNotIn('complete-bootstrap', self.log.read_text())


if __name__ == '__main__':
    unittest.main()
