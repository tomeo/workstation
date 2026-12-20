# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
# Installs Node.js and personal npm tools.
scoop install 'nodejs-lts'
npm.cmd install --global '@anthropic-ai/claude-code'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global '@pnp/cli-microsoft365'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'azure-functions-core-tools'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'azurite'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'diff-so-fancy'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'elasticdump'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'md-mermaid-to-pdf'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'md-to-pdf'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'playwright'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'pyright'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'typescript'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'typescript-language-server'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'tailwindcss'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'wrangler'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
npm.cmd install --global 'yarn'
if ($LASTEXITCODE -ne 0) { throw 'npm package installation failed' }
# @openai/codex@latest is installed by shared/cli_tools.py.
# pnpm@9 is installed by shared/cli_tools.py.
