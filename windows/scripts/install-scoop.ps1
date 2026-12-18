# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
param([switch]$WithWsDevEnv)
# Installs Scoop and Windows bootstrap dependencies.
if (-not (Get-Command scoop -ErrorAction SilentlyContinue)) {
    iwr -useb get.scoop.sh | iex
}
if (-not $WithWsDevEnv) {
    scoop install 'git'
}
scoop install 'sudo'
scoop bucket add extras
scoop bucket add versions
