# Compatibility entry point; the repository root now owns setup.
[CmdletBinding()]
param()
& "$PSScriptRoot/../bootstrap.ps1"
