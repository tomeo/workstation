# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
param([switch]$WithWsDevEnv)
# Installs/configures VS Code; skip shared installs only with -WithWsDevEnv.
if ($WithWsDevEnv -and -not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Run the shared ws-dev-env layer first' }
if (-not $WithWsDevEnv) {
    scoop install 'vscode'
}
if (-not $WithWsDevEnv) { scoop install 'nodejs-lts' }

$Setup = Join-Path $PSScriptRoot '../../tools/vscode'
& npm.cmd ci --prefix $Setup --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'VS Code setup dependency installation failed' }
node "$Setup/setup.cjs" apply
if ($LASTEXITCODE -ne 0) { throw 'VS Code configuration failed' }
