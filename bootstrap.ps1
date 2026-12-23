# Windows entry point. Runs installation immediately.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Use bash bootstrap.sh on macOS.' }
& "$PSScriptRoot/windows/scripts/init.ps1"
