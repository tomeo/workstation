# Configure the shared Herdr theme, status row and webar plugin.
$ScoopRoot = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $env:USERPROFILE 'scoop' }
$Python = Join-Path $ScoopRoot 'apps/python312/current/python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Python 3.12 is missing; install the development tools first.' }
& $Python "$PSScriptRoot/../../shared/herdr_setup.py"
if ($LASTEXITCODE -ne 0) { throw 'Herdr customization setup failed; inspect the original error above.' }
