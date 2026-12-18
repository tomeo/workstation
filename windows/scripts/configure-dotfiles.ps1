# Merges shared dotfiles, preserving existing profile content and backups.
param([switch]$Force)
$Arguments = @("$PSScriptRoot/../../setup.py", 'apply', '--platform', 'windows')
if ($Force) { $Arguments += '--force' }
python @Arguments
if ($LASTEXITCODE -ne 0) { throw 'Dotfiles installation failed; inspect the conflict before retrying.' }
