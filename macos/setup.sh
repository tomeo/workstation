#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mode=plan
apps=false
dev=false
with_workbench=false
for argument in "$@"; do
    case "$argument" in
        --apply) mode=apply ;;
        --apps) apps=true ;;
        --dev) dev=true ;;
        --with-workbench) with_workbench=true ;;
        *) echo "Usage: bash bootstrap.sh [--apply] [--apps] [--dev] [--with-workbench]" >&2; exit 2 ;;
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
    if $apps; then
        echo 'VS Code: merge shared settings and install missing catalog extensions (with backups).'
    fi
    if $dev; then
        echo 'Claude Code: register Chrome DevTools MCP; install Herdr skill and selected user plugins (with backups).'
    fi
    echo 'Then run ws-dev-env in full. Existing GitHub/SSH authentication and access are required.'
    if command -v python3 >/dev/null 2>&1; then python3 "$root/shared/layers.py" shared plan; fi
    if $with_workbench; then
        echo 'Optional private Workbench selected.'
        if command -v python3 >/dev/null 2>&1; then python3 "$root/shared/layers.py" personal plan; fi
    fi
    exit 0
fi
if [ -z "$brew_bin" ]; then
    echo 'Install Homebrew following https://brew.sh, then re-run this command.' >&2
    exit 1
fi
eval "$("$brew_bin" shellenv)"
for file in "${files[@]}"; do
    "$brew_bin" bundle install --no-upgrade --file="$file"
    if [ "$file" = "$root/macos/Brewfile" ]; then
        # Bundle's npm adapter uses the npm executable found on PATH.
        # Select the versioned Node installed in the base pass before dev tools.
        node_prefix="$("$brew_bin" --prefix node@24)"
        export PATH="$node_prefix/bin:$PATH"
    fi
done
# Shared shell configuration exposes keg-only Node 24 to future shells.
python3 "$root/setup.py" apply --platform macos
python3 "$root/macos/keyboard.py" apply
if $apps; then
    npm ci --prefix "$root/tools/vscode" --ignore-scripts --no-audit --no-fund
    node "$root/tools/vscode/setup.cjs" apply
fi
if $dev; then
    python3 "$root/shared/claude_code.py" apply
fi
python3 "$root/shared/layers.py" shared apply
if $with_workbench; then python3 "$root/shared/layers.py" personal apply; fi

echo 'Open a new terminal. Git identity, SSH and application sign-in are separate steps in README.md.'
