import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == 'nt', 'POSIX executable fixtures require a Unix host')
class MacBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.root = self.home / 'checkout'
        self.commands = self.home / 'commands'
        self.commands.mkdir()
        (self.root / 'macos').mkdir(parents=True)
        shutil.copyfile(ROOT / 'bootstrap.sh', self.root / 'bootstrap.sh')
        shutil.copyfile(ROOT / 'macos/setup.sh', self.root / 'macos/setup.sh')
        shutil.copyfile(ROOT / 'macos/logging.sh', self.root / 'macos/logging.sh')
        for name in ['Brewfile', 'Brewfile.apps', 'Brewfile.dev']:
            shutil.copyfile(ROOT / 'macos' / name, self.root / 'macos' / name)
        self.log = self.home / 'calls'
        self.state = self.home / 'brew-state'
        self.state.mkdir()
        node_prefix = self.home / 'node'
        (node_prefix / 'bin').mkdir(parents=True)
        scripts = {
            'uname': '#!/bin/sh\necho Darwin\n',
            'python3': '''#!/bin/sh
case "$*" in
  *workbench.py\\ apply) echo personal-apply >> "$CALL_LOG" ;;
  */macos/keyboard.py*) echo keyboard-apply >> "$CALL_LOG" ;;
  */macos/window_shortcut.py\\ apply) echo window-shortcut-apply >> "$CALL_LOG" ;;
  */shared/claude_code.py*) echo claude-apply >> "$CALL_LOG" ;;
  */shared/cli_tools.py*) echo cli-tools-apply >> "$CALL_LOG" ;;
  */shared/agent_config.py*) echo agent-settings-apply >> "$CALL_LOG" ;;
  */shared/herdr_setup.py*) echo herdr-apply >> "$CALL_LOG" ;;
  *) echo config-apply >> "$CALL_LOG" ;;
esac
''',
            'npm': '#!/bin/sh\necho vscode-dependencies >> "$CALL_LOG"\ntouch "$DEPS_READY"\n',
            'node': '''#!/bin/sh
case "$*" in
  *tools/vscode/dependencies.cjs) test -f "$DEPS_READY" ;;
  *tools/vscode/setup.cjs\\ apply) echo vscode-apply >> "$CALL_LOG" ;;
  *) exit 7 ;;
esac
''',
            'brew': '''#!/bin/sh
case "$1" in
  shellenv) exit 0 ;;
  --prefix) echo "$FAKE_NODE_PREFIX" ;;
  bundle)
    echo "$*" >> "$CALL_LOG"
    operation="$2"
    for arg in "$@"; do case "$arg" in --file=*) file="${arg#--file=}" ;; esac; done
    stamp="$BREW_STATE/$(basename "$file")"
    case "$operation" in
      check) test -f "$stamp" && test "$(cat "$stamp")" = "$(cksum "$file")" ;;
      install)
        if [ "${FAIL_GROUP:-}" = "$(basename "$file")" ]; then
            echo 'Installing example-dev-tool has failed!' >&2
            echo 'Error: fixture download was refused' >&2
            exit 32
        fi
        cksum "$file" > "$stamp"
        ;;
      *) exit 8 ;;
    esac
    ;;
  *) exit 8 ;;
esac
''',
        }
        scripts['../node/bin/python3.12'] = scripts['python3']
        for name, content in scripts.items():
            target = self.commands / name
            target.write_text(content, encoding='utf-8')
            target.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home), CALL_LOG=str(self.log),
                        FAKE_NODE_PREFIX=str(node_prefix), BREW_STATE=str(self.state),
                        DEPS_READY=str(self.home / 'dependencies-ready'), FAIL_GROUP='',
                        PATH=str(self.commands) + ':/usr/bin:/bin')

    def run_bootstrap(self, *args):
        return subprocess.run(['/bin/bash', str(self.root / 'bootstrap.sh'), *args],
                              env=self.env, text=True, capture_output=True)

    def installations(self):
        return [line for line in self.log.read_text().splitlines() if line.startswith('bundle install')]

    def test_bare_bootstrap_installs_all_groups_then_repeat_skips_installers(self):
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        installs = self.installations()
        self.assertEqual(len(installs), 3)
        self.assertTrue(installs[0].endswith('/macos/Brewfile'))
        self.assertTrue(installs[1].endswith('/macos/Brewfile.apps'))
        self.assertTrue(installs[2].endswith('/macos/Brewfile.dev'))
        self.assertTrue(all('--no-upgrade' in line for line in installs))
        self.assertIn('vscode-dependencies', self.log.read_text())
        self.assertIn('finished', result.stdout)
        self.assertFalse((self.home / '.gitconfig').exists())
        self.log.unlink()
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.installations(), [])
        self.assertNotIn('vscode-dependencies', self.log.read_text())
        self.assertIn('config-apply', self.log.read_text())
        self.assertIn('keyboard-apply', self.log.read_text())
        self.assertIn('window-shortcut-apply', self.log.read_text())
        self.assertIn('claude-apply', self.log.read_text())
        self.assertIn('cli-tools-apply', self.log.read_text())
        self.assertIn('agent-settings-apply', self.log.read_text())
        self.assertEqual(self.log.read_text().splitlines()[-1], 'personal-apply')

    def test_changed_catalog_only_installs_the_changed_group(self):
        self.assertEqual(self.run_bootstrap().returncode, 0)
        self.log.unlink()
        with (self.root / 'macos/Brewfile.dev').open('a') as file:
            file.write('brew "new-fixture-package"\n')
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(self.installations()), 1)
        self.assertTrue(self.installations()[0].endswith('/macos/Brewfile.dev'))
        self.assertNotIn('vscode-dependencies', self.log.read_text())

    def test_interrupted_install_resumes_without_reinstalling_completed_groups(self):
        self.env['FAIL_GROUP'] = 'Brewfile.apps'
        result = self.run_bootstrap()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.returncode, 32)
        self.assertIn('Step: Installing desktop applications', result.stderr)
        self.assertIn('Installing example-dev-tool has failed!', result.stderr)
        self.assertIn('Error: fixture download was refused', result.stderr)
        self.assertIn('Command:', result.stderr)
        self.assertIn('Full log:', result.stderr)
        logs = list((self.home / 'Library/Logs/workstation').glob('setup-*'))
        self.assertEqual(len(logs), 1)
        self.assertIn('bundle install --verbose --no-upgrade', logs[0].read_text())
        self.assertIn('fixture download was refused', logs[0].read_text())
        self.assertFalse(list((self.home / 'Library/Logs/workstation').glob('.last-output-*')))
        self.assertNotIn('config-apply', self.log.read_text())
        self.log.unlink()
        self.env['FAIL_GROUP'] = ''
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(self.installations()), 2)
        self.assertTrue(self.installations()[0].endswith('/macos/Brewfile.apps'))
        self.assertTrue(self.installations()[1].endswith('/macos/Brewfile.dev'))
        self.assertIn('config-apply', self.log.read_text())

    def test_private_setup_always_runs_last(self):
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines()[-4:],
                         ['cli-tools-apply', 'agent-settings-apply', 'herdr-apply', 'personal-apply'])

    def test_removed_options_are_rejected_before_installation(self):
        for option in ['--with-workbench', '--apps', '--dev']:
            result = self.run_bootstrap(option)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Usage: bash bootstrap.sh', result.stderr)
            self.assertFalse(self.log.exists())


if __name__ == '__main__':
    unittest.main()
