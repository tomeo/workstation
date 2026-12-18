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
            node = home / 'node'
            commands.mkdir()
            (node / 'bin').mkdir(parents=True)
            log = home / 'calls'
            scripts = {
                commands / 'uname': '#!/bin/sh\necho Darwin\n',
                commands / 'python3': '#!/bin/sh\ncase "$1" in\n */macos/keyboard.py) echo keyboard-apply >> "$CALL_LOG" ;;\n *) echo config-apply >> "$CALL_LOG" ;;\nesac\n',
                node / 'bin/npm': '#!/bin/sh\nexit 0\n',
                commands / 'brew': '''#!/bin/sh
case "$1" in
  shellenv) exit 0 ;;
  --prefix) echo "$FAKE_NODE_PREFIX" ;;
  bundle)
    echo "$*" >> "$CALL_LOG"
    case "$*" in
      *Brewfile.dev*)
        test "$(command -v npm)" = "$FAKE_NODE_PREFIX/bin/npm" || exit 9
        ;;
    esac
    ;;
  *) exit 8 ;;
esac
''',
            }
            for path, content in scripts.items():
                path.write_text(content, encoding='utf-8')
                path.chmod(0o755)
            env = dict(os.environ, HOME=str(home), CALL_LOG=str(log),
                       FAKE_NODE_PREFIX=str(node), PATH=str(commands) + os.pathsep + os.environ['PATH'])
            result = subprocess.run([shutil.which('bash'), str(ROOT / 'bootstrap.sh'), '--apply', '--dev'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text().splitlines()
            self.assertTrue(calls[0].endswith('/macos/Brewfile'))
            self.assertTrue(calls[1].endswith('/macos/Brewfile.dev'))
            self.assertEqual(calls[2], 'config-apply')
            self.assertEqual(calls[3], 'keyboard-apply')
            self.assertFalse((home / '.gitconfig').exists())


if __name__ == '__main__':
    unittest.main()
