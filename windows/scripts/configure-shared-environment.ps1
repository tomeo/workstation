param([ValidateSet('shared', 'personal')][string]$Layer = 'shared')
python "$PSScriptRoot/../../shared/layers.py" $Layer apply
if ($LASTEXITCODE -ne 0) { throw "The $Layer setup layer failed; subsequent configuration stopped" }
# Installers update registry PATH; expose it to later personal configuration.
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
