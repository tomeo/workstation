# Compatibility entry point; the repository root now owns setup.
param([switch]$Apply)
& "$PSScriptRoot/../bootstrap.ps1" -Apply:$Apply
