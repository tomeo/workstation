# Workstation: macOS and Windows

One public repository for machine setup and portable configuration. Combines
the Windows setup from [winit](https://github.com/tomeo/winit) with a review of
the original 2014 dotfiles. Both Git histories are retained.

This setup installs its own programs and configuration. It does not depend on
an external work-environment repository. Both bootstraps also install your private
Workbench configuration last; see [private configuration](docs/workbench.md).

The default setup also includes your [Herdr theme, status row and webar panels](docs/herdr.md)
on both platforms. Account sign-in remains local to each computer.

```text
shared/         Portable shell helpers and Git defaults
catalog/        Program choices, platform mappings and editor extensions
tools/          Generate platform package lists from the catalog
Casks/          Reviewed custom Homebrew cask definitions
macos/          macOS setup and generated Homebrew package lists
windows/        Windows setup, installer templates and generated package scripts
legacy/2014/    Historical reference; never installed or executed
docs/           Migration decisions and remaining platform work
setup.py        Merge, back up and check managed files
```

Private agent instructions, signatures and workflows stay in `tomeo/workbench`.
No passwords, keys, tokens or sign-in sessions belong here.

Portable [Codex `config.toml` and Claude Code `settings.json` defaults](docs/agent-settings.md)
are versioned here and merged by both bootstraps, preserving local preferences
and backing up changed files.

## Programs and installation sources

Edit [the shared program catalog](catalog/programs.json) to choose software and
its installation source on each OS. Browse [the generated program list](docs/programs.md)
to compare Mac and Windows coverage. Homebrew is used on macOS; existing Windows
choices use winget, Scoop and npm. VS Code extensions have a separate
[catalog](catalog/vscode-extensions.json).

```bash
python tools/render_catalog.py          # Update platform lists and program overview
python tools/render_catalog.py --check  # Verify that generated files match the catalog
```

Generated Brewfiles and Windows package scripts are committed so a fresh machine
does not need Python to read its package list. Edit the catalog, then regenerate;
CI rejects stale output. Installation mechanics live in platform scripts/templates.
See [the catalog structure](docs/program-catalog.md) for fields and boundaries.
For optional SSH access to a Mac over Tailscale, see [remote access](docs/remote-access.md).
The [Mac package choices](docs/macos-package-choices.md) record version and vendor
tap decisions. [mRemoteNXT](docs/mremotenxt.md) is selected for Mac; three
[Windows-app alternatives](docs/mac-alternatives.md) remain proposals.

## macOS

Paste this single line into Terminal. It installs Homebrew if missing, downloads
or safely updates the public checkout, and installs all selected tools, desktop
apps, development tools and configuration:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/tomeo/workstation/main/install.sh)"
```

The checkout is kept at `~/code/tomeo/workstation`. An existing checkout must be
clean and on main/master; updates only fast-forward. Other repositories, feature
branches and local changes are preserved by stopping with a clear message.
GitHub authentication and SSH keys are not required for these public sources.
Homebrew uses its official installer without the Enter confirmation. It may
request your Mac password or system approval. Mac App Store apps may require
Apple Account sign-in/authentication.
Complete those prompts in Terminal or the App Store when asked.

From an existing checkout, `bash bootstrap.sh` also installs the complete catalog
and configuration immediately. It always installs everything and takes no options. Homebrew
must already be available when running that local entry point directly.
Progress headings show the current step, and failures identify where setup stopped.
Earlier successful steps are retained; rerunning does not roll them back.
Package and configuration commands save their output under
`~/Library/Logs/workstation/`. A failure repeats the last command output and shows
the exact command, exit code and full log path. Homebrew Bundle runs with verbose
output so failed package names and their installer errors remain visible.

Run the same one-line command again whenever the catalog or configuration changes,
or to continue after an interrupted installation:

- The checkout updates to the latest main without replacing local repository edits.
- Each Homebrew group is checked first; missing entries are installed without
  upgrading existing packages. Packages removed from the catalog are kept.
- VS Code dependencies and extensions are reused when already installed.
- Unchanged settings are left alone. New managed configuration replaces the last
  installed version with a backup; local edits are preserved and reported for review.

Shared configuration records its last installed contents as hashes in
`~/.config/workstation/managed-files.json`. An existing installation matching the
repository is adopted automatically. Unknown or locally edited files still require
explicit review instead of being overwritten.

Homebrew Bundle uses `--no-upgrade`; required dependencies can still change.
The selected npm tools, two [Mac App Store apps](docs/mac-app-store.md),
[VS Code settings/extensions](docs/vscode.md), [Claude Code integrations](docs/claude-code.md),
[Caps Lock as Control](docs/macos-keyboard.md) and
[Cmd+< to cycle app windows](docs/macos-window-shortcut.md) are all included.
Shell setup supports Zsh and Bash and discovers Homebrew on Apple Silicon and Intel.
Ghostty is installed as the Mac terminal app. Open it from Applications or
Spotlight after setup; the shared shell configuration also applies there.

## Additional command-line tools

Both platforms include Codex CLI, pnpm 9, `wsg-cli`, `wa-cli` and `fb-cli`.
Run them as `codex`, `pnpm`, `wsg`, `wa` and `fb`. Existing tools are reused;
pnpm is kept on major version 9. Python CLIs use isolated Python 3.12 environments
with command launchers in `~/bin`.

The WhatsApp and Messenger tools require access to their private GitHub repositories.
If access cannot be verified, setup prints a warning, continues with other tools
and asks you to sign in with `gh auth login`, check repository access and run
the same installer again. It then installs the missing tools. Setup never starts
account sign-in or copies existing browser sessions; sign in to each tool when needed.
See [CLI tool installation](docs/cli-tools.md) for sources and troubleshooting.

Private Workbench is installed last, also by the one-line installation. Without
GitHub CLI sign-in or repository access it is skipped with a warning; sign in
with `gh auth login` and run setup again.

## Windows

From a regular PowerShell, with Git available, clone the public repo over HTTPS
and run the complete Windows installation:

```powershell
./bootstrap.ps1          # Install programs and apply Windows settings
python setup.py doctor
```

Private Workbench is installed last, as on macOS.

Review [the Windows guide](windows/README.md) and
[the full step list](windows/scripts/init.ps1) first. Windows apply installs apps,
changes system preferences and includes elevated WSL, Caps Lock and Windows Hello
face steps. It can require a reboot. Individual scripts remain available through
`./windows/scripts/menu.ps1`.

The original winit repository and checkout are left intact for rollback and
existing bootstrap links. New development belongs here.

## Configuration only

With Python 3.10+ already available (use `python3` on Mac):

```bash
python setup.py apply
python setup.py doctor
```

The installer updates a marked block in shell profiles and `.gitconfig`,
preserving unrelated content and Git identity. Managed payloads live in
`~/.config/workstation`; on macOS the managed zsh block also loads the shared
Starship prompt from `~/.config/workstation/starship.toml`. Conflicting payload files stop the entire file apply;
`--force` permits replacement with a unique backup. Every modified existing file
gets a `.workstation-backup-<id>` sibling. Repeated apply is a no-op. Linked targets
or parents are rejected. `doctor` returns nonzero for drift.

Shared Git defaults include aliases, pruning, new-branch name `main` and
platform-specific line endings. They are included at the end of `.gitconfig`
and take precedence over earlier values for those keys. Identity is never
imported from the old personal configuration. Set it explicitly if missing:

```bash
git config --global user.name "Your Name"
git config --global user.email "your-address@example.com"
```

Machine-specific commands can live in `~/.shell.local`. The old `vpdf` helper
depended on a retired checkout path; add it there after choosing the current
stylesheet. Credentials require a suitable secret store. Public clone examples use HTTPS. For private access or publishing, use SSH
or existing GitHub CLI authentication; complete account sign-ins separately
and use the actual sign-in URL.

## Rollback and verification

Restore the printed backup files to undo edits to existing profiles/configuration.
For files created for the first time, remove only the marked blocks and managed
`~/.config/workstation` files after reviewing them. Backups can contain private
configuration; keep them local. Packages and Windows system/app changes are
separate operations and are not undone by file rollback.

See [migration decisions and validation limits](docs/migration.md).

Run the checks locally the way CI does. The script installs the test dependencies
(`shared/herdr/requirements.txt`) into a git-ignored `.venv` first:

```bash
python3 tools/check.py
```
