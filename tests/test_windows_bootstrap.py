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
    def test_generated_installers_skip_only_selected_overlaps(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for name in ['install-nodejs.ps1', 'install-vscode.ps1']:
                shutil.copyfile(ROOT / 'windows/scripts' / name, home / name)
            launcher = home / 'providers.ps1'
            launcher.write_text('''param([switch]$WithWsDevEnv)
$ErrorActionPreference = 'Stop'
function scoop { Add-Content $env:STEP_LOG ('scoop ' + ($args -join ' ')); $global:LASTEXITCODE = 0 }
function npm.cmd { Add-Content $env:STEP_LOG ('npm ' + ($args -join ' ')); $global:LASTEXITCODE = 0 }
function node { Add-Content $env:STEP_LOG 'editor-config'; $global:LASTEXITCODE = 0 }
& "$PSScriptRoot/install-nodejs.ps1" -WithWsDevEnv:$WithWsDevEnv
& "$PSScriptRoot/install-vscode.ps1" -WithWsDevEnv:$WithWsDevEnv
''', encoding='utf-8')
            log = home / 'calls.log'
            command = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(launcher)]
            env = dict(os.environ, STEP_LOG=str(log))
            for selected in [False, True]:
                result = subprocess.run(command + (['-WithWsDevEnv'] if selected else []), env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                calls = log.read_text(encoding='utf-8-sig')
                self.assertEqual('scoop install nodejs-lts' in calls, not selected)
                self.assertEqual('scoop install vscode' in calls, not selected)
                self.assertEqual('@anthropic-ai/claude-code' in calls, not selected)
                self.assertIn('@pnp/cli-microsoft365', calls)
                self.assertIn('editor-config', calls)
                log.unlink()

    def test_shared_then_personal_order_and_failure_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = (ROOT / 'windows/scripts/init.ps1').read_text(encoding='utf-8')
            (home / 'init.ps1').write_text(source, encoding='utf-8')
            names = set(re.findall(r'\./([a-z-]+\.ps1)', source)) | {'prepare-shared-tools.ps1'}
            for name in names:
                (home / name).write_text('''param([string]$Layer,[string]$Email,[string]$FullName,[switch]$IncludeFourFinger,[switch]$WithWsDevEnv)
Add-Content -LiteralPath $env:STEP_LOG -Value ($MyInvocation.MyCommand.Name + ':' + $Layer)
if ($Layer -eq 'shared' -and $env:FAIL_SHARED -eq '1') { throw 'Fixture shared failure' }
''', encoding='utf-8')
            launcher = home / 'run.ps1'
            launcher.write_text('''$ErrorActionPreference = 'Stop'
function git { 'fixture identity' }
function sudo { }
$Options = @{WithWsDevEnv=($env:USE_WS -eq '1'); WithWorkbench=($env:USE_WB -eq '1')}
& "$PSScriptRoot/init.ps1" @Options
''', encoding='utf-8')
            log = home / 'steps.log'
            command = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(launcher)]
            env = dict(os.environ, STEP_LOG=str(log))
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertNotIn('configure-shared-environment.ps1:shared', lines)
            self.assertNotIn('configure-shared-environment.ps1:personal', lines)
            self.assertNotIn('prepare-shared-tools.ps1:', lines)
            log.unlink()
            env.update(USE_WS='1', USE_WB='1')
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
