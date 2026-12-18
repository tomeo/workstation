# Runs all scripts in order (normally invoked by ../bootstrap.ps1).
# Can also be run on its own from a regular (non-admin) PowerShell.
param([switch]$WithWsDevEnv, [switch]$WithWorkbench)
if ($WithWsDevEnv) { & "$PSScriptRoot/prepare-shared-tools.ps1" }
Push-Location $PSScriptRoot
try {

# Gather all input upfront so the rest of the run is unattended.
$GitEmail = git config --global user.email
if (-not $GitEmail) { $GitEmail = Read-Host -Prompt 'Git e-mail' }
$GitFullName = git config --global user.name
if (-not $GitFullName) { $GitFullName = Read-Host -Prompt 'Git full name' }

$Failed = @()
function Invoke-Step {
    param([string]$Title, [scriptblock]$Action, [switch]$Required)
    Write-Host ""
    Write-Host "=== $Title ===" -ForegroundColor Cyan
    try {
        & $Action
    } catch {
        Write-Host $_ -ForegroundColor Red
        $script:Failed += $Title
        if ($Required) { throw }
    }
}

Invoke-Step 'Scoop, buckets and sudo'   { ./install-scoop.ps1 -WithWsDevEnv:$WithWsDevEnv }
Invoke-Step 'CLI and dev tools (scoop)' { ./install-apps-scoop.ps1 -WithWsDevEnv:$WithWsDevEnv }
Invoke-Step 'Apps (winget)'             { ./install-apps-winget.ps1 -WithWsDevEnv:$WithWsDevEnv }
Invoke-Step 'Fonts'                     { ./install-fonts.ps1 -WithWsDevEnv:$WithWsDevEnv }
Invoke-Step 'Explorer settings'         { ./configure-explorer.ps1 }
Invoke-Step 'Taskbar'                   { ./configure-taskbar.ps1 }
Invoke-Step 'Keyboard layouts'          { ./set-keyboard-layouts.ps1 }
Invoke-Step 'Power and lock'            { ./set-power-and-lock.ps1 }
Invoke-Step 'Touchpad gestures'         { ./set-touchpad-gestures.ps1 -IncludeFourFinger }
Invoke-Step 'Teams background'          { ./get-teams-background.ps1 }

# The steps that need elevation run in one go: a single UAC prompt.
Invoke-Step 'WSL, caps lock remap and Hello face (elevated)' {
    sudo powershell -NoProfile -ExecutionPolicy Bypass -Command "& '$PSScriptRoot\install-wsl.ps1'; & '$PSScriptRoot\remap-caps-lock-to-ctrl.ps1'; & '$PSScriptRoot\disable-hello-face.ps1'"
}

if ($WithWsDevEnv) {
    Invoke-Step 'Optional ws-dev-env' { ./configure-shared-environment.ps1 -Layer shared } -Required
}
Invoke-Step 'Node.js and npm tools' { ./install-nodejs.ps1 -WithWsDevEnv:$WithWsDevEnv } -Required
Invoke-Step 'VS Code' { ./install-vscode.ps1 -WithWsDevEnv:$WithWsDevEnv } -Required
Invoke-Step 'Personal Chrome DevTools MCP' { ./configure-claude-mcp.ps1 } -Required
Invoke-Step 'Personal Claude skills' { ./configure-claude-skills.ps1 } -Required
Invoke-Step 'Personal Claude plugins' { ./configure-claude-plugins.ps1 } -Required
Invoke-Step 'Git config' { ./configure-git.ps1 -Email $GitEmail -FullName $GitFullName }
Invoke-Step 'Dotfiles' { ./configure-dotfiles.ps1 } -Required
Invoke-Step 'Windows Terminal config' { ./configure-windows-terminal.ps1 }
Invoke-Step 'Default browser' { ./set-default-browser.ps1 }
Invoke-Step 'Default markdown editor' { ./set-default-markdown-editor.ps1 }
# Legacy Herdr configuration remains opt-in pending obsolete-integration review.
if ($WithWorkbench) {
    Invoke-Step 'Private Workbench' { ./configure-shared-environment.ps1 -Layer personal } -Required
}
} finally {
    Pop-Location
}

Write-Host ""
if ($Failed) {
    Write-Host "Done, but these steps reported errors: $($Failed -join ', ')" -ForegroundColor Yellow
} else {
    Write-Host "Done. Reboot to apply the caps lock remap and finish the WSL install." -ForegroundColor Green
}
