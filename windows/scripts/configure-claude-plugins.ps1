# Compatibility entry point for shared Claude Code user configuration.
param([switch]$Remove)
$Mode = if ($Remove) { 'remove' } else { 'apply' }
$Options = @($Mode, '--component', 'plugins')
python "$PSScriptRoot/../../shared/claude_code.py" @Options
if ($LASTEXITCODE -ne 0) { throw 'Claude Code plugins configuration failed' }
