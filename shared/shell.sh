# Shared interactive helpers for Bash (including Git Bash) and Zsh.
if [ "${WORKSTATION_SHELL_LOADED:-}" = 1 ]; then return; fi
WORKSTATION_SHELL_LOADED=1
case ":$PATH:" in
    *":$HOME/bin:"*) ;;
    *) export PATH="$HOME/bin:$PATH" ;;
esac
# Expose the Python channel selected by the shared development environment.
for workstation_python in /opt/homebrew/opt/python@3.12/libexec/bin /usr/local/opt/python@3.12/libexec/bin; do
    if [ -d "$workstation_python" ]; then
        export PATH="$workstation_python:$PATH"
        break
    fi
done
unset workstation_python
# Preserve access to an older workstation install without overriding the
# shared layer's selected Node when it is already available.
if ! command -v node >/dev/null 2>&1; then
    for workstation_node in /opt/homebrew/opt/node@24/bin /usr/local/opt/node@24/bin; do
        if [ -x "$workstation_node/node" ]; then
            export PATH="$workstation_node:$PATH"
            break
        fi
    done
    unset workstation_node
fi

# Versioned PostgreSQL is keg-only; expose the selected client's commands.
for workstation_pg in /opt/homebrew/opt/postgresql@19/bin /usr/local/opt/postgresql@19/bin; do
    if [ -d "$workstation_pg" ]; then
        case ":$PATH:" in
            *":$workstation_pg:"*) ;;
            *) export PATH="$workstation_pg:$PATH" ;;
        esac
        break
    fi
done
unset workstation_pg
alias ll='ls -l'
alias la='ls -la'

# Git for Windows is a Windows-only Claude Code dependency.
if [ -n "${USERPROFILE:-}" ] && [ -f "$USERPROFILE/scoop/apps/git/current/usr/bin/bash.exe" ]; then
    export CLAUDE_CODE_GIT_BASH_PATH="$USERPROFILE/scoop/apps/git/current/usr/bin/bash.exe"
fi

# Keep machine-specific commands and credentials outside the repository.
[ ! -f "$HOME/.shell.local" ] || . "$HOME/.shell.local"
