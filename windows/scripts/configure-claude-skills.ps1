# Compatibility entry point for shared Claude Code user configuration.
param([switch]$Update, [switch]$Remove)
if ($Update -and $Remove) { throw 'Choose either -Update or -Remove' }
$Mode = if ($Remove) { 'remove' } else { 'apply' }
$Options = @($Mode, '--component', 'skills')
if ($Update) { $Options += '--update-skills' }
python "$PSScriptRoot/../../shared/claude_code.py" @Options
if ($LASTEXITCODE -ne 0) { throw 'Claude Code skills configuration failed' }
