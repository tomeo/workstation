# Compares installed software with the shared program catalog.
# Read-only. Run it now and then to keep the scripts honest.
$Catalog = Get-Content "$PSScriptRoot/../../catalog/programs.json" -Raw | ConvertFrom-Json
$Packages = @($Catalog.programs | ForEach-Object { $_.platforms.windows } | Where-Object { $_.manager })
$WingetPackages = @($Packages | Where-Object { $_.manager -eq 'winget' })
$Extensions = (Get-Content "$PSScriptRoot/../../catalog/vscode-extensions.json" -Raw | ConvertFrom-Json).extensions

function Show-Drift {
    param([string]$Title, [string[]]$Installed, [string[]]$Scripted)
    Write-Host ""
    Write-Host "=== $Title ===" -ForegroundColor Cyan
    $Installed = @($Installed | Where-Object { $_ } | ForEach-Object { $_.ToLower() })
    $Scripted = @($Scripted | Where-Object { $_ } | ForEach-Object { $_.ToLower() })
    $NotScripted = @($Installed | Where-Object { $Scripted -notcontains $_ })
    $NotInstalled = @($Scripted | Where-Object { $Installed -notcontains $_ })
    if ($NotScripted) {
        Write-Host 'Installed but not in scripts:' -ForegroundColor Yellow
        $NotScripted | ForEach-Object { Write-Host "  $_" }
    }
    if ($NotInstalled) {
        Write-Host 'In scripts but not installed:' -ForegroundColor Yellow
        $NotInstalled | ForEach-Object { Write-Host "  $_" }
    }
    if (-not $NotScripted -and -not $NotInstalled) {
        Write-Host 'In sync' -ForegroundColor Green
    }
}

# Scoop installs of apps the winget script covers count as scripted, but only
# when actually installed: missing ones are the winget section's job to report.
$WingetScoopNames = $WingetPackages | ForEach-Object { $_.detect_scoop } |
    Where-Object { $_ -and (Test-Path "$env:USERPROFILE\scoop\apps\$_") }

# Scoop. dark and innounp are auto-installed dependencies, not drift.
# The bucket prefix (versions/python312) is stripped before comparing.
$ScoopScripted = @($Packages | Where-Object { $_.manager -eq 'scoop' } | ForEach-Object { ($_.package -split '/')[-1] }) + $WingetScoopNames
$ScoopInstalled = (scoop list).Name | Where-Object { $_ -notin 'dark', 'innounp' }
Show-Drift 'Scoop' $ScoopInstalled $ScoopScripted

# npm. npm itself ships with node.
$NpmDeps = (npm ls -g --depth=0 --json | ConvertFrom-Json).dependencies
$NpmInstalled = $NpmDeps.PSObject.Properties.Name | Where-Object { $_ -ne 'npm' }
Show-Drift 'npm (global)' $NpmInstalled @($Packages | Where-Object { $_.manager -eq 'npm' } | ForEach-Object { $_.package })

# VS Code extensions.
Show-Drift 'VS Code extensions' (code --list-extensions) $Extensions

# Winget is only checked one way: the installed list is too noisy (system
# components, runtimes) to diff against, so only missing apps are reported.
Write-Host ""
Write-Host '=== Winget (script side only) ===' -ForegroundColor Cyan
$MissingWinget = @()
foreach ($Package in $WingetPackages) {
    $Id = $Package.package
    $ScoopName = $Package.detect_scoop
    if ($ScoopName -and (Test-Path "$env:USERPROFILE\scoop\apps\$ScoopName")) { continue }
    $null = winget list -e --id $Id --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { $MissingWinget += $Id }
}
if ($MissingWinget) {
    Write-Host 'In script but not installed:' -ForegroundColor Yellow
    $MissingWinget | ForEach-Object { Write-Host "  $_" }
} else {
    Write-Host 'All script apps installed' -ForegroundColor Green
}
