#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mode=plan
apps=false
dev=false
for argument in "$@"; do
    case "$argument" in
        --apply) mode=apply ;;
        --apps) apps=true ;;
        --dev) dev=true ;;
        *) echo "Usage: bash bootstrap.sh [--apply] [--apps] [--dev]" >&2; exit 2 ;;
    esac
done
if [ "$(uname -s)" != Darwin ]; then
    echo 'This entry point requires macOS. Use bootstrap.ps1 on Windows.' >&2
    exit 1
fi
brew_bin="$(command -v brew || true)"
if [ -z "$brew_bin" ]; then
    for candidate in /opt/homebrew/bin/brew /usr/local/bin/brew; do
        if [ -x "$candidate" ]; then brew_bin="$candidate"; break; fi
    done
fi
files=("$root/macos/Brewfile")
if $apps; then files+=("$root/macos/Brewfile.apps"); fi
if $dev; then files+=("$root/macos/Brewfile.dev"); fi
for file in "${files[@]}"; do
    echo "Packages: $file"
    cat "$file"
done
if $apps; then
    echo 'Mac App Store apps require App Store sign-in and may request administrator or Apple Account authentication.'
fi
if [ "$mode" = plan ]; then
    echo 'Preview only. --apply installs these packages and merges managed configuration.'
    if [ -n "$brew_bin" ]; then
        eval "$("$brew_bin" shellenv)"
    fi
    if command -v python3 >/dev/null 2>&1; then
        python3 "$root/setup.py" plan --platform macos
        python3 "$root/macos/keyboard.py" plan
    else
        echo 'Python 3.10+ is needed for the detailed file preview (installed by the base Brewfile).'
    fi
    echo 'VS Code personal settings/extensions follow the shared editor installation.'
    if $dev; then
        echo 'Claude Code: register Chrome DevTools MCP; install Herdr skill and selected user plugins (with backups).'
    fi
    if command -v python3 >/dev/null 2>&1; then
        python3 "$root/shared/layers.py" shared plan
        python3 "$root/shared/layers.py" personal plan
    else
        echo 'Shared ws-dev-env installs development tools, shared instructions/skills and declared repositories.'
        echo 'Private Workbench applies last; GitHub/SSH authentication and repository access are required.'
    fi
    exit 0
fi
if [ -z "$brew_bin" ]; then
    echo 'Install Homebrew following https://brew.sh, then re-run this command.' >&2
    exit 1
fi
eval "$("$brew_bin" shellenv)"
# Seed only what is required to fetch and run the shared layer. Its provider
# owns these tools; existing commands are reused instead of replaced.
for tool in git gh; do
    if ! command -v "$tool" >/dev/null 2>&1; then "$brew_bin" install "$tool"; fi
done
if ! command -v python3.12 >/dev/null 2>&1; then "$brew_bin" install python@3.12; fi
python_prefix="$("$brew_bin" --prefix python@3.12)"
if [ -d "$python_prefix/libexec/bin" ]; then export PATH="$python_prefix/libexec/bin:$PATH"; fi
python_bin="$(command -v python3.12)"
# Personal applications precede shared development tools. npm tools follow Node.
for file in "${files[@]}"; do
    if [ "$file" != "$root/macos/Brewfile.dev" ]; then
        "$brew_bin" bundle install --no-upgrade --file="$file"
    fi
done
"$python_bin" "$root/shared/layers.py" shared apply
if $dev; then "$brew_bin" bundle install --no-upgrade --file="$root/macos/Brewfile.dev"; fi
"$python_bin" "$root/setup.py" apply --platform macos
"$python_bin" "$root/macos/keyboard.py" apply
npm ci --prefix "$root/tools/vscode" --ignore-scripts --no-audit --no-fund
node "$root/tools/vscode/setup.cjs" apply
if $dev; then "$python_bin" "$root/shared/claude_code.py" apply; fi
"$python_bin" "$root/shared/layers.py" personal apply
echo 'Setup completed. Start a new terminal; verify applications and account sign-in on this machine.'
