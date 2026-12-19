import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if os.name == 'nt':
    git = shutil.which('git')
    candidate = Path(git).parent.parent / 'bin/bash.exe' if git else None
    BASH = str(candidate) if candidate and candidate.is_file() else None
else:
    BASH = shutil.which('bash')


@unittest.skipUnless(BASH, 'Requires Bash for an isolated logging fixture')
class MacLoggingTests(unittest.TestCase):
    def test_failed_command_preserves_exit_code_and_reports_original_error_and_log(self):
        with tempfile.TemporaryDirectory() as directory:
            script = '''set -Eeuo pipefail
if command -v cygpath >/dev/null 2>&1; then
    export HOME="$(cygpath -u "$1")"
else
    export HOME="$1"
fi
source "$2"
step 'Installing development tools'
run_logged /bin/bash -c 'echo "Installing example-tool has failed!"; echo "Error: fixture download was refused" >&2; exit 23'
echo should-not-run
'''
            result = subprocess.run([BASH, '-c', script, 'logging-test', str(Path(directory).resolve()),
                                     (ROOT / 'macos/logging.sh').as_posix()],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
            self.assertIn('Step: Installing development tools', result.stderr)
            self.assertIn('Exit code: 23', result.stderr)
            self.assertIn('Installing example-tool has failed!', result.stderr)
            self.assertIn('Error: fixture download was refused', result.stderr)
            self.assertIn('Full log:', result.stderr)
            self.assertNotIn('should-not-run', result.stdout)
            folder = Path(directory) / 'Library/Logs/workstation'
            logs = list(folder.glob('setup-*'))
            self.assertEqual(len(logs), 1)
            self.assertIn('fixture download was refused', logs[0].read_text())
            self.assertFalse(list(folder.glob('.last-output-*')))
