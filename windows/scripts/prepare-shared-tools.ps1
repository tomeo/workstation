# Minimal prerequisites for fetching/running the shared tool owner.
$ErrorActionPreference = 'Stop'
foreach ($Tool in @(@{Command='git'; Id='Git.Git'}, @{Command='gh'; Id='GitHub.cli'}, @{Command='python'; Id='Python.Python.3.12'})) {
    $Existing = Get-Command $Tool.Command -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*WindowsApps*' } | Select-Object -First 1
    $Ready = $Existing -and $Existing.Source -notlike '*WindowsApps*'
    if ($Ready -and $Tool.Command -eq 'python') {
        & $Existing.Source -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)'
        $Ready = $LASTEXITCODE -eq 0
    }
    if (-not $Ready) {
        winget install --id $Tool.Id --exact --accept-package-agreements --accept-source-agreements --disable-interactivity
        if ($LASTEXITCODE -ne 0) { throw "Bootstrap prerequisite installation failed: $($Tool.Command)" }
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
    }
}
$Python = Get-Command python -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*WindowsApps*' } | Select-Object -First 1
if (-not $Python) { throw 'Python 3.12+ installation did not expose a usable executable' }
$env:Path = (Split-Path -Parent $Python.Source) + ';' + $env:Path
& $Python.Source -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12+ is required for the shared setup' }
