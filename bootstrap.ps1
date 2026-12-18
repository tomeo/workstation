# Windows entry point. Preview by default; -Apply runs the existing Windows setup.
param([switch]$Apply)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Use bash bootstrap.sh on macOS.' }
if (-not $Apply) {
    Write-Host 'Windows setup includes applications, shell/Git configuration and Windows settings.'
    Write-Host 'It also includes elevation, a Caps Lock remap, Windows Hello face changes and WSL.'
    Write-Host 'Review windows/README.md and windows/scripts/init.ps1 before using -Apply.'
    Write-Host 'Order: personal apps/OS, shared ws-dev-env (tools/repos/instructions/skills), personal configuration, private Workbench.'
    Write-Host 'Shared/private GitHub access and existing authentication are required; setup does not sign in for you.'
    if (Get-Command python -ErrorAction SilentlyContinue) {
        python "$PSScriptRoot/setup.py" plan --platform windows
        if ($LASTEXITCODE -ne 0) { throw 'Configuration preview found a conflict.' }
        python "$PSScriptRoot/shared/layers.py" shared plan
        if ($LASTEXITCODE -ne 0) { throw 'Shared layer preview failed.' }
        python "$PSScriptRoot/shared/layers.py" personal plan
        if ($LASTEXITCODE -ne 0) { throw 'Personal layer preview failed.' }
    }
    return
}
& "$PSScriptRoot/windows/scripts/init.ps1"
