import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == 'nt', 'POSIX executable fixtures require a Unix host')
class MacBootstrapTests(unittest.TestCase):
    def test_apply_selects_base_node_before_optional_npm_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            commands = home / 'commands'
            node = home / 'python'
            commands.mkdir()
            (node / 'bin').mkdir(parents=True)
            log = home / 'calls'
            scripts = {
                commands / 'uname': '#!/bin/sh\necho Darwin\n',
                commands / 'python3': '#!/bin/sh\ncase "$*" in\n *layers.py\\ shared\\ apply) echo shared-apply >> "$CALL_LOG"; if [ "$FAIL_SHARED" = 1 ]; then exit 41; fi; touch "$SHARED_READY" ;;\n *layers.py\\ personal\\ apply) echo personal-apply >> "$CALL_LOG" ;;\n */macos/keyboard.py*) echo keyboard-apply >> "$CALL_LOG" ;;\n */shared/claude_code.py*) echo claude-apply >> "$CALL_LOG" ;;\n *) echo config-apply >> "$CALL_LOG" ;;\nesac\n',
                commands / 'npm': '#!/bin/sh\necho vscode-dependencies >> "$CALL_LOG"\n',
                commands / 'node': '#!/bin/sh\ncase "$*" in\n *tools/vscode/setup.cjs\\ apply) echo vscode-apply >> "$CALL_LOG" ;;\n *) exit 7 ;;\nesac\n',
                commands / 'brew': '''#!/bin/sh
case "$1" in
  shellenv) exit 0 ;;
  --prefix) echo "$FAKE_PYTHON_PREFIX" ;;
  bundle)
    echo "$*" >> "$CALL_LOG"
    case "$*" in *--file=*/Brewfile) touch "$SHARED_READY" ;; esac
    case "$*" in
      *Brewfile.dev*)
        test -f "$SHARED_READY" || exit 9
        ;;
    esac
    ;;
  *) exit 8 ;;
esac
''',
            }
            scripts[node / 'bin/python3.12'] = scripts[commands / 'python3']
            scripts[commands / 'python3.12'] = scripts[commands / 'python3']
            for name in ['git', 'gh']:
                scripts[commands / name] = '#!/bin/sh\nexit 0\n'
            for path, content in scripts.items():
                path.write_text(content, encoding='utf-8')
                path.chmod(0o755)
            env = dict(os.environ, HOME=str(home), CALL_LOG=str(log),
                       FAKE_PYTHON_PREFIX=str(node), SHARED_READY=str(home / 'shared-ready'), PATH=str(commands) + os.pathsep + os.environ['PATH'])
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--dev'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text().splitlines()
            self.assertTrue(calls[0].endswith('/macos/Brewfile'))
            self.assertTrue(calls[1].endswith('/macos/Brewfile.dev'))
            self.assertEqual(calls[2:], ['config-apply', 'keyboard-apply', 'claude-apply'])
            self.assertFalse((home / '.gitconfig').exists())
            log.unlink()
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--apps', '--dev'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text().splitlines()
            self.assertTrue(calls[0].endswith('/macos/Brewfile'))
            self.assertTrue(calls[1].endswith('/macos/Brewfile.apps'))
            self.assertTrue(calls[2].endswith('/macos/Brewfile.dev'))
            self.assertEqual(calls[3:], ['config-apply', 'keyboard-apply', 'vscode-dependencies', 'vscode-apply', 'claude-apply'])
            log.unlink()
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--dev', '--with-ws-dev-env', '--with-workbench'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text().splitlines()
            self.assertEqual(calls[0], 'shared-apply')
            self.assertTrue(calls[1].endswith('/macos/Brewfile.with-ws-dev-env'))
            self.assertTrue(calls[2].endswith('/macos/Brewfile.dev.with-ws-dev-env'))
            self.assertEqual(calls[3:], ['config-apply', 'keyboard-apply', 'vscode-dependencies', 'vscode-apply', 'claude-apply', 'personal-apply'])
            log.unlink()
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--apps'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn('claude-apply', log.read_text().splitlines())
            log.unlink()
            env['FAIL_SHARED'] = '1'
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--apps', '--dev', '--with-ws-dev-env'],
                                    env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('personal-apply', log.read_text().splitlines())
            self.assertNotIn('config-apply', log.read_text().splitlines())


if __name__ == '__main__':
    unittest.main()
