# Windows entry point. Runs installation immediately.
[CmdletBinding()]
param([switch]$WithWorkbench)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Use bash bootstrap.sh on macOS.' }
& "$PSScriptRoot/windows/scripts/init.ps1" -WithWorkbench:$WithWorkbench
