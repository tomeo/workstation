#!/bin/bash
set -Eeuo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
current_step='checking prerequisites'
source "$root/macos/logging.sh"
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
    if run_logged "$brew_bin" bundle check --no-upgrade --file="$file"; then
        echo 'All packages in this group are already installed.'
    else
        run_logged "$brew_bin" bundle install --verbose --no-upgrade --file="$file"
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
run_logged python3 "$root/setup.py" apply --platform macos
step 'Configuring Caps Lock as Control'
run_logged python3 "$root/macos/keyboard.py" apply
step 'Configuring Cmd+< to cycle app windows'
run_logged python3 "$root/macos/window_shortcut.py" apply
step 'Configuring VS Code and extensions'
if ! node "$root/tools/vscode/dependencies.cjs"; then
    run_logged npm ci --prefix "$root/tools/vscode" --ignore-scripts --no-audit --no-fund
fi
run_logged node "$root/tools/vscode/setup.cjs" apply
step 'Configuring Claude Code'
run_logged python3 "$root/shared/claude_code.py" apply
if $with_workbench; then run_logged python3 "$root/shared/workbench.py" apply; fi

step 'Installing additional command-line tools'
python_prefix="$("$brew_bin" --prefix python@3.12)"
export PATH="$HOME/bin:$PATH"
run_logged "$python_prefix/bin/python3.12" "$root/shared/cli_tools.py"
step 'Configuring Codex and Claude Code user settings'
run_logged "$python_prefix/bin/python3.12" "$root/shared/agent_config.py" apply
step 'Configuring Herdr, webar and the status row'
run_logged "$python_prefix/bin/python3.12" "$root/shared/herdr_setup.py"
echo 'Workstation setup finished. Review warnings above for skipped tools. Open a new terminal to use installed commands.'
printf 'Installation log: %s\n' "$log_file"
