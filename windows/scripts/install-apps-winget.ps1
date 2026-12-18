# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
param([switch]$WithWsDevEnv)
# Installs GUI apps via winget, skipping anything already installed.
# Skip detection covers winget, manual installers and scoop. Safe to re-run.
function Install-App {
    param([string]$Id, [string]$ScoopName, [string]$Source)

    if ($ScoopName -and (Test-Path "$env:USERPROFILE\scoop\apps\$ScoopName")) {
        Write-Host "$Id is already installed via scoop, skipping"
        return
    }
    $null = winget list -e --id $Id --accept-source-agreements
    if ($LASTEXITCODE -eq 0) {
        Write-Host "$Id is already installed, skipping"
        return
    }
    $Flags = @('-e', '--id', $Id, '--accept-source-agreements', '--accept-package-agreements')
    if ($Source) { $Flags += '--source', $Source }
    winget install @Flags
}

Install-App 'Google.Chrome' -ScoopName 'googlechrome'
Install-App 'SlackTechnologies.Slack' -ScoopName 'slack'
Install-App 'Spotify.Spotify' -ScoopName 'spotify'
Install-App 'VideoLAN.VLC' -ScoopName 'vlc'
Install-App 'calibre.calibre' -ScoopName 'calibre'
Install-App 'Obsidian.Obsidian' -ScoopName 'obsidian'
Install-App 'SumatraPDF.SumatraPDF' -ScoopName 'sumatrapdf'
Install-App 'PDFgear.PDFgear' -ScoopName 'pdfgear'
Install-App 'DBeaver.DBeaver.Community' -ScoopName 'dbeaver'
Install-App 'mRemoteNG.mRemoteNG' -ScoopName 'mremoteng'
Install-App 'WinSCP.WinSCP' -ScoopName 'winscp'
Install-App 'JAMSoftware.TreeSize.Free' -ScoopName 'treesize-free'
if (-not $WithWsDevEnv) {
    Install-App 'Anthropic.Claude'
}
Install-App 'Microsoft.AzureVPNClient'
Install-App '9NKSQGP7F2NH' -Source 'msstore'
Install-App '9PLM9XGG6VKS' -Source 'msstore'
if (-not $WithWsDevEnv) {
    Install-App 'GitHub.cli'
}
Install-App 'Microsoft.AzureCLI'
Install-App 'Microsoft.DotNet.SDK.8'
Install-App 'Microsoft.DotNet.SDK.10'
Install-App 'Cloudflare.cloudflared'
if (-not $WithWsDevEnv) {
    Install-App 'Herdr.Herdr.Preview'
}

# The cloudflared MSI does not add itself to PATH, so the binary is unusable by
# name even after a successful install. User PATH, so no elevation is needed.
$CloudflaredDir = "${env:ProgramFiles(x86)}\cloudflared"
if (Test-Path "$CloudflaredDir\cloudflared.exe") {
    $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (($UserPath -split ";") -notcontains $CloudflaredDir) {
        $NewPath = if ([string]::IsNullOrWhiteSpace($UserPath)) { $CloudflaredDir } else { "$($UserPath.TrimEnd(";"));$CloudflaredDir" }
        [Environment]::SetEnvironmentVariable("Path", $NewPath, "User")
        Write-Host "Added $CloudflaredDir to the user PATH"
    } else {
        Write-Host "cloudflared is already on the user PATH, skipping"
    }
}
