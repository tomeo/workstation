# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
param([switch]$WithWsDevEnv)
# Installs per-user fonts, preserving existing global installations.
scoop bucket add nerd-fonts
if (Test-Path "$env:ProgramData/scoop/apps/firacode-nf") {
    Write-Host 'firacode-nf is already installed globally, skipping'
} else {
    scoop install 'firacode-nf'
}
