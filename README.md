# Workstation: macOS and Windows

One public repository for machine setup and portable configuration. Combines
the Windows setup from [winit](https://github.com/tomeo/winit) with a review of
the original 2014 dotfiles. Both Git histories are retained.

Standalone setup is the default. Optionally select `ws-dev-env` to skip only
overlapping local installs; private `workbench` is separately optional.
See [options, skips and ordering](docs/setup-layers.md).

```text
shared/         Portable shell helpers and Git defaults
catalog/        Program choices, platform mappings and editor extensions
tools/          Generate platform package lists from the catalog
Casks/          Reviewed custom Homebrew cask definitions
macos/          macOS setup and generated Homebrew package lists
windows/        Windows setup, installer templates and generated package scripts
legacy/2014/    Historical reference; never installed or executed
docs/           Migration decisions and remaining platform work
setup.py        Preview, merge, back up and check managed files
```

Private agent instructions, signatures and workflows stay in `tomeo/workbench`.
No passwords, keys, tokens or sign-in sessions belong here.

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
The [Mac package choices](docs/macos-package-choices.md) record version and vendor
tap decisions. [mRemoteNXT](docs/mremotenxt.md) is selected for Mac; three
[Windows-app alternatives](docs/mac-alternatives.md) remain proposals.

## macOS

Install Apple's command-line tools if Git is missing (`xcode-select --install`),
then clone using SSH and an existing authorized key:

```bash
git clone git@github.com:tomeo/workstation.git ~/code/tomeo/workstation
cd ~/code/tomeo/workstation
bash bootstrap.sh
```

The first command is a preview. Install [Homebrew](https://brew.sh) using its
official instructions, review the Brewfiles, then choose:

```bash
bash bootstrap.sh --apply                # Standalone base tools/configuration and Caps Lock -> Control
bash bootstrap.sh --apply --apps         # Also install optional desktop applications
bash bootstrap.sh --apply --apps --dev   # Also install optional development tools
python3 setup.py doctor
```

Add `--with-ws-dev-env` to skip overlaps and run the shared environment.
Add `--with-workbench` separately to apply private Workbench last. Neither is
selected by default; only selected external layers require private GitHub access.

Homebrew Bundle uses `--no-upgrade`; required dependencies can still change.
With `--dev`, the five selected npm tools are installed globally through npm
using Bundle's npm entries after the selected Node installation.
It also configures the [shared Claude Code MCP, skill and plugins](docs/claude-code.md).
With `--apps`, PDFgear and Azure VPN Client are installed through mas. App Store
sign-in and authentication may be required; see [App Store setup](docs/mac-app-store.md).
[Personal VS Code settings and extensions](docs/vscode.md) follow `--apps` or
an explicitly selected ws-dev-env editor installation, with backups.
Preview optional lists with `bash bootstrap.sh --apps --dev`.
Shell setup supports Zsh and Bash and discovers Homebrew on Apple Silicon and Intel.
Mac setup also maps Caps Lock to left Control using native hidutil and a user
LaunchAgent. See [keyboard setup and rollback](docs/macos-keyboard.md).
It does not change security settings, backups or the default shell.

## Windows

From a regular PowerShell, with Git available, clone using SSH as above, then:

```powershell
./bootstrap.ps1          # Preview
./bootstrap.ps1 -Apply   # Run the existing Windows setup
python setup.py doctor
```

Optional: `-WithWsDevEnv` skips overlaps and runs the shared layer;
`-WithWorkbench` separately selects private Workbench.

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
python setup.py plan
python setup.py apply
python setup.py doctor
```

The installer updates a marked block in shell profiles and `.gitconfig`,
preserving unrelated content and Git identity. Managed payloads live in
`~/.config/workstation`. Conflicting payload files stop the entire file apply;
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
stylesheet. Credentials require a suitable secret store. Use SSH Git transport
or existing GitHub CLI authentication; complete account sign-ins separately
and use the actual sign-in URL.

## Rollback and verification

Restore the printed backup files to undo edits to existing profiles/configuration.
For files created for the first time, remove only the marked blocks and managed
`~/.config/workstation` files after reviewing them. Backups can contain private
configuration; keep them local. Packages and Windows system/app changes are
separate operations and are not undone by file rollback.

See [migration decisions and validation limits](docs/migration.md).

```bash
python -B -m unittest discover -s tests -v
git diff --check
```
