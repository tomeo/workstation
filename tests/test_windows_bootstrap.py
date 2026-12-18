import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = shutil.which('pwsh') or shutil.which('powershell')


@unittest.skipUnless(POWERSHELL, 'Requires PowerShell for an isolated bootstrap fixture')
class WindowsBootstrapTests(unittest.TestCase):
    def test_shared_then_personal_order_and_failure_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = (ROOT / 'windows/scripts/init.ps1').read_text(encoding='utf-8')
            (home / 'init.ps1').write_text(source, encoding='utf-8')
            names = set(re.findall(r'\./([a-z-]+\.ps1)', source)) | {'prepare-shared-tools.ps1'}
            for name in names:
                (home / name).write_text('''param([string]$Layer,[string]$Email,[string]$FullName,[switch]$IncludeFourFinger)
Add-Content -LiteralPath $env:STEP_LOG -Value ($MyInvocation.MyCommand.Name + ':' + $Layer)
if ($Layer -eq 'shared' -and $env:FAIL_SHARED -eq '1') { throw 'Fixture shared failure' }
''', encoding='utf-8')
            launcher = home / 'run.ps1'
            launcher.write_text('''$ErrorActionPreference = 'Stop'
function git { 'fixture identity' }
function sudo { }
& "$PSScriptRoot/init.ps1"
''', encoding='utf-8')
            log = home / 'steps.log'
            command = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(launcher)]
            env = dict(os.environ, STEP_LOG=str(log))
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertLess(lines.index('install-apps-winget.ps1:'), lines.index('configure-shared-environment.ps1:shared'))
            self.assertLess(lines.index('configure-shared-environment.ps1:shared'), lines.index('install-nodejs.ps1:'))
            self.assertEqual(lines[-1], 'configure-shared-environment.ps1:personal')
            self.assertNotIn('configure-herdr.ps1:', lines)
            log.unlink()
            env['FAIL_SHARED'] = '1'
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertNotIn('install-nodejs.ps1:', lines)
            self.assertNotIn('configure-shared-environment.ps1:personal', lines)


if __name__ == '__main__':
    unittest.main()
