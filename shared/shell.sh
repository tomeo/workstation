# Shared interactive helpers for Bash (including Git Bash) and Zsh.
if [ "${WORKSTATION_SHELL_LOADED:-}" = 1 ]; then return; fi
WORKSTATION_SHELL_LOADED=1
case ":$PATH:" in
    *":$HOME/bin:"*) ;;
    *) export PATH="$HOME/bin:$PATH" ;;
esac
# Homebrew keeps versioned Node outside its default bin directory.
for dotfiles_node in /opt/homebrew/opt/node@24/bin /usr/local/opt/node@24/bin; do
    if [ -d "$dotfiles_node" ]; then
        case ":$PATH:" in
            *":$dotfiles_node:"*) ;;
            *) export PATH="$dotfiles_node:$PATH" ;;
        esac
        break
    fi
done
unset dotfiles_node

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
