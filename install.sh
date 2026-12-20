#!/bin/bash
# Public Mac entry point: prerequisites, latest checkout, complete installation.
set -Eeuo pipefail
current_step='checking macOS'
trap 'failure_code=$?; printf "\nInstallation stopped while %s (exit %s).\n" "$current_step" "$failure_code" >&2; exit "$failure_code"' ERR

step() { current_step="$1"; printf '\n==> %s\n' "$current_step"; }
fail() { printf '\n%s\n' "$1" >&2; exit 1; }
if [ "$(uname -s)" != Darwin ]; then fail 'This installer requires macOS.'; fi

find_brew() {
    brew_bin="$(command -v brew || true)"
    if [ -z "$brew_bin" ]; then
        for candidate in /opt/homebrew/bin/brew /usr/local/bin/brew; do
            if [ -x "$candidate" ]; then brew_bin="$candidate"; break; fi
        done
    fi
}
step 'Checking Homebrew'
find_brew
if [ -z "$brew_bin" ]; then
    step 'Installing Homebrew using its official installer'
    echo 'If macOS asks for your password, typing it does not display characters.'
    homebrew_installer="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    # Authenticate before Homebrew's noninteractive sudo check; skip only its confirmation prompt.
    sudo -v
    NONINTERACTIVE=1 /bin/bash -c "$homebrew_installer"
    find_brew
    if [ -z "$brew_bin" ]; then fail 'Homebrew installation did not produce a usable brew command.'; fi
fi
eval "$("$brew_bin" shellenv)"
if ! command -v git >/dev/null 2>&1; then
    step 'Installing Git'
    "$brew_bin" install git
fi

install_dir="$HOME/code/tomeo/workstation"
repository='https://github.com/tomeo/workstation.git'
for candidate in "$HOME/code" "$HOME/code/tomeo" "$install_dir"; do
    if [ -L "$candidate" ]; then fail "Refusing linked installation path: $candidate"; fi
done
export GIT_TERMINAL_PROMPT=0
if [ -e "$install_dir" ]; then
    step 'Checking existing workstation checkout'
    actual_root="$(git -C "$install_dir" rev-parse --show-toplevel)"
    expected_root="$(cd "$install_dir" && pwd -P)"
    if [ "$actual_root" != "$expected_root" ]; then fail 'The installation path belongs to another repository.'; fi
    origin="$(git -C "$install_dir" remote get-url origin)"
    case "$origin" in
        https://github.com/tomeo/workstation|https://github.com/tomeo/workstation.git|git@github.com:tomeo/workstation.git) ;;
        *) fail 'The existing checkout has a different origin; it has been preserved.' ;;
    esac
    if [ -n "$(git -C "$install_dir" status --porcelain)" ]; then
        fail 'The existing checkout has local changes. Preserve/review them before retrying.'
    fi
    branch="$(git -C "$install_dir" symbolic-ref --quiet --short HEAD)"
    case "$branch" in main|master) ;; *) fail 'The existing checkout is on another branch; it has been preserved.' ;; esac
    step 'Fetching the latest workstation setup over HTTPS'
    git -c credential.helper= -C "$install_dir" fetch "$repository" main
    git -C "$install_dir" merge --ff-only FETCH_HEAD
else
    step 'Downloading workstation over HTTPS'
    mkdir -p "$HOME/code/tomeo"
    git -c credential.helper= clone --branch main "$repository" "$install_dir"
fi

step 'Installing all workstation programs and configuration'
if /bin/bash "$install_dir/bootstrap.sh"; then
    :
else
    # The local setup already printed its detailed failure and log location.
    exit "$?"
fi
printf '\nWorkstation installation finished. Review any warnings above for skipped tools.\n'
