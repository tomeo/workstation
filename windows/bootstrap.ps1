# Compatibility entry point; the repository root now owns setup.
param([switch]$Apply, [switch]$WithWsDevEnv, [switch]$WithWorkbench)
& "$PSScriptRoot/../bootstrap.ps1" -Apply:$Apply -WithWsDevEnv:$WithWsDevEnv -WithWorkbench:$WithWorkbench
