# Compatibility entry point; the repository root now owns setup.
[CmdletBinding()]
param([switch]$WithWorkbench)
& "$PSScriptRoot/../bootstrap.ps1" -WithWorkbench:$WithWorkbench
