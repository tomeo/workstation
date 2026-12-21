# Merge portable Codex and Claude Code settings, preserving local configuration.
$ScoopRoot = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $env:USERPROFILE 'scoop' }
$Python = Join-Path $ScoopRoot 'apps/python312/current/python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Python 3.12 is missing; install the development tools first.' }
& $Python "$PSScriptRoot/../../shared/agent_config.py" apply
if ($LASTEXITCODE -ne 0) { throw 'Agent settings setup failed; inspect the original error above.' }
