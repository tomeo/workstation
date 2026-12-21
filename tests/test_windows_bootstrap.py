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
    def test_root_entry_points_install_without_an_apply_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            scripts = home / 'windows/scripts'
            scripts.mkdir(parents=True)
            shutil.copyfile(ROOT / 'bootstrap.ps1', home / 'bootstrap.ps1')
            shutil.copyfile(ROOT / 'windows/bootstrap.ps1', home / 'windows/bootstrap.ps1')
            (scripts / 'init.ps1').write_text('''param([switch]$WithWorkbench)
Add-Content -LiteralPath $env:STEP_LOG -Value ('installed:' + $WithWorkbench)
''', encoding='utf-8')
            log = home / 'calls.log'
            env = dict(os.environ, OS='Windows_NT', STEP_LOG=str(log))
            for entry in ['bootstrap.ps1', 'windows/bootstrap.ps1']:
                result = subprocess.run([POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(home / entry)],
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(log.read_text(encoding='utf-8-sig').splitlines(), ['installed:False', 'installed:False'])
            log.unlink()
            result = subprocess.run([POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(home / 'bootstrap.ps1'), '-Apply:$false'],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(log.exists(), 'Removed arguments must not silently trigger installation')

    def test_generated_installers_run_complete_provider_lists(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for name in ['install-nodejs.ps1', 'install-vscode.ps1']:
                shutil.copyfile(ROOT / 'windows/scripts' / name, home / name)
            launcher = home / 'providers.ps1'
            launcher.write_text('''$ErrorActionPreference = 'Stop'
function scoop { Add-Content $env:STEP_LOG ('scoop ' + ($args -join ' ')); $global:LASTEXITCODE = 0 }
function npm.cmd { Add-Content $env:STEP_LOG ('npm ' + ($args -join ' ')); $global:LASTEXITCODE = 0 }
function node { Add-Content $env:STEP_LOG 'editor-config'; $global:LASTEXITCODE = 0 }
& "$PSScriptRoot/install-nodejs.ps1"
& "$PSScriptRoot/install-vscode.ps1"
''', encoding='utf-8')
            log = home / 'calls.log'
            command = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(launcher)]
            env = dict(os.environ, STEP_LOG=str(log))
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = log.read_text(encoding='utf-8-sig')
            self.assertIn('scoop install nodejs-lts', calls)
            self.assertIn('scoop install vscode', calls)
            self.assertIn('@anthropic-ai/claude-code', calls)
            self.assertIn('@pnp/cli-microsoft365', calls)
            self.assertIn('editor-config', calls)

    def test_private_setup_is_not_part_of_default_bootstrap(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            source = (ROOT / 'windows/scripts/init.ps1').read_text(encoding='utf-8')
            (home / 'init.ps1').write_text(source, encoding='utf-8')
            names = set(re.findall(r'\./([a-z-]+\.ps1)', source))
            for name in names:
                (home / name).write_text('''param([string]$Layer,[string]$Email,[string]$FullName,[switch]$IncludeFourFinger)
Add-Content -LiteralPath $env:STEP_LOG -Value ($MyInvocation.MyCommand.Name + ':' + $Layer)
if ($MyInvocation.MyCommand.Name -eq 'configure-workbench.ps1' -and $env:FAIL_WORKBENCH -eq '1') { throw 'Fixture shared failure' }
''', encoding='utf-8')
            launcher = home / 'run.ps1'
            launcher.write_text('''$ErrorActionPreference = 'Stop'
function git { 'fixture identity' }
function sudo { }
$Options = @{WithWorkbench=($env:USE_WB -eq '1')}
& "$PSScriptRoot/init.ps1" @Options
''', encoding='utf-8')
            log = home / 'steps.log'
            command = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(launcher)]
            env = dict(os.environ, STEP_LOG=str(log))
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertEqual(lines[-1], 'configure-herdr.ps1:')
            self.assertNotIn('configure-workbench.ps1:', lines)
            log.unlink()
            env['USE_WB'] = '1'
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertLess(lines.index('install-apps-winget.ps1:'), lines.index('configure-workbench.ps1:'))
            self.assertLess(lines.index('install-nodejs.ps1:'), lines.index('configure-workbench.ps1:'))
            self.assertEqual(lines[-4:], ['configure-workbench.ps1:', 'install-cli-tools.ps1:',
                                          'configure-agent-settings.ps1:', 'configure-herdr.ps1:'])
            log.unlink()
            env['FAIL_WORKBENCH'] = '1'
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            lines = log.read_text(encoding='utf-8-sig').splitlines()
            self.assertIn('install-nodejs.ps1:', lines)
            self.assertEqual(lines[-1], 'configure-workbench.ps1:')


if __name__ == '__main__':
    unittest.main()
