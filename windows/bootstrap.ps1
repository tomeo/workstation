# Compatibility entry point; the repository root now owns setup.
param([switch]$Apply, [switch]$WithWorkbench)
& "$PSScriptRoot/../bootstrap.ps1" -Apply:$Apply -WithWorkbench:$WithWorkbench
