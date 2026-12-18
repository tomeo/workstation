# Generated from catalog/programs.json by tools/render_catalog.py; do not edit.
param([switch]$WithWsDevEnv)
# Installs CLI and development tools via Scoop.
scoop install '7zip'
scoop install 'jq'
scoop install 'pandoc'
scoop install 'go'
scoop install 'terraform'
scoop install 'extras/gcloud'
scoop install 'postgresql'
scoop install 'dbmate'
if (-not $WithWsDevEnv) {
    scoop install 'python'
}
if (-not $WithWsDevEnv) {
    scoop install 'versions/python312'
}
scoop install 'bind'
scoop install 'telnet'
