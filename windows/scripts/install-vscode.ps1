# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
# Installs VS Code, its extensions and settings.
scoop install 'vscode'
scoop install 'nodejs-lts'

$Setup = Join-Path $PSScriptRoot '../../tools/vscode'
& npm.cmd ci --prefix $Setup --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'VS Code setup dependency installation failed' }
node "$Setup/setup.cjs" apply
if ($LASTEXITCODE -ne 0) { throw 'VS Code configuration failed' }
