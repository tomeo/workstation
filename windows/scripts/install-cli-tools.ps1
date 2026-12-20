# Install isolated Python CLIs and selected npm channels from the shared catalog.
$ScoopRoot = if ($env:SCOOP) { $env:SCOOP } else { Join-Path $env:USERPROFILE 'scoop' }
$Python = Join-Path $ScoopRoot 'apps/python312/current/python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Scoop Python 3.12 is missing; install the development tools first.' }
$Bin = Join-Path $env:USERPROFILE 'bin'
$UserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($UserPath -split ';') -notcontains $Bin) {
    $Updated = if ([string]::IsNullOrWhiteSpace($UserPath)) { $Bin } else { "$($UserPath.TrimEnd(';'));$Bin" }
    [Environment]::SetEnvironmentVariable('Path', $Updated, 'User')
}
if (($env:Path -split ';') -notcontains $Bin) { $env:Path = "$Bin;$env:Path" }
& $Python "$PSScriptRoot/../../shared/cli_tools.py"
if ($LASTEXITCODE -ne 0) { throw 'Additional CLI installation failed; inspect the original error above.' }
