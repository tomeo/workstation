#!/bin/bash
set -Eeuo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
current_step='checking prerequisites'
trap 'failure_code=$?; printf "\nSetup stopped while %s (exit %s).\n" "$current_step" "$failure_code" >&2; exit "$failure_code"' ERR
step() { current_step="$1"; printf '\n==> %s\n' "$current_step"; }
with_workbench=false
for argument in "$@"; do
    case "$argument" in
        --apps|--dev) : ;; # Accepted for existing commands; all groups are installed.
        --with-workbench) with_workbench=true ;;
        *) echo "Usage: bash bootstrap.sh [--with-workbench]" >&2; exit 2 ;;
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
files=("$root/macos/Brewfile" "$root/macos/Brewfile.apps" "$root/macos/Brewfile.dev")
step 'Checking Homebrew'
if [ -z "$brew_bin" ]; then
    echo 'Homebrew is missing. Run the one-line Mac installer in README.md.' >&2
    exit 1
fi
eval "$("$brew_bin" shellenv)"
for file in "${files[@]}"; do
    case "$file" in
        */Brewfile) step 'Installing base tools' ;;
        */Brewfile.apps)
            step 'Installing desktop applications and fonts'
            echo 'Mac App Store apps may ask you to sign in or authenticate.' ;;
        */Brewfile.dev) step 'Installing development tools' ;;
    esac
    if "$brew_bin" bundle check --no-upgrade --file="$file"; then
        echo 'All packages in this group are already installed.'
    else
        "$brew_bin" bundle install --no-upgrade --file="$file"
    fi
    if [ "$file" = "$root/macos/Brewfile" ]; then
        # Bundle's npm adapter uses the npm executable found on PATH.
        # Select the versioned Node installed in the base pass before dev tools.
        node_prefix="$("$brew_bin" --prefix node@24)"
        export PATH="$node_prefix/bin:$PATH"
    fi
done
# Shared shell configuration exposes keg-only Node 24 to future shells.
step 'Configuring shell and Git'
python3 "$root/setup.py" apply --platform macos
step 'Configuring Caps Lock as Control'
python3 "$root/macos/keyboard.py" apply
step 'Configuring VS Code and extensions'
if ! node "$root/tools/vscode/dependencies.cjs"; then
    npm ci --prefix "$root/tools/vscode" --ignore-scripts --no-audit --no-fund
fi
node "$root/tools/vscode/setup.cjs" apply
step 'Configuring Claude Code'
python3 "$root/shared/claude_code.py" apply
if $with_workbench; then python3 "$root/shared/workbench.py" apply; fi

echo 'Workstation setup finished successfully. Open a new terminal; complete application sign-in when needed.'
