# Setup ownership and order

Both platform entry points run this chain on explicit apply:

1. Minimal fetch/runtime prerequisites and personal workstation apps/OS settings.
2. The pinned ws-dev-env integration entry point: shared development tools,
   declared work repositories, shared agent instructions and skills.
3. Extra personal development tools and VS Code/shell/Git/keyboard settings.
   Personal Claude integrations run on Windows and with Mac `--dev`.
4. The pinned private Workbench installer, preserving shared instruction imports.

Mac's default apply now includes the shared development environment even without
`--dev`. `--apps` and `--dev` select additional workstation packages. VS Code is
supplied by the shared layer, so its personal settings are always applied afterward.
Preview does not run installers, authentication, upstream previews, clone or fetch.

## Ownership

`catalog/programs.json` marks delegated tools with `manager: ws-dev-env` instead
of generating a second installer command. Shared tools include Git, GitHub CLI,
Python, Node, VS Code, Claude Code/Desktop, Herdr CLI/Desktop, Codex CLI, pnpm and
wsg-cli. ws-dev-env also supplies Ghostty on Mac and Windows Terminal on Windows.
Only missing Git/GitHub CLI/Python prerequisites are seeded locally so the shared
source can be fetched and started. Existing commands are reused; old Scoop or
Homebrew installations are not uninstalled, reset or moved.

Extra applications and development tools remain in the workstation catalog.
The duplicate Python compatibility record and Node 24 installation/PATH override
were removed. The shared layer selects fresh-machine Python/Node channels;
existing working installations are reused rather than globally upgraded.
An older Node 24 keg remains available as a shell fallback only when no selected
Node is on PATH; it no longer takes precedence over the shared installation.

## Sources and access

`catalog/layers.json` pins reviewed commit IDs and SSH remotes. This public repo
contains invocation contracts, never private instructions, skills, repository
lists or credentials from the private sources. Apply requires access to both
private repositories and existing GitHub CLI/SSH authentication. No login or
credential helper is configured automatically.

Default source directories are `~/code/wesports/ws-dev-env` and
`~/code/workbench`. A clean older checkout can only fast-forward to the pin.
Dirty, mismatched, divergent or newer checkouts stop rather than being reset or
moved. Existing source remotes must match the declared SSH remote. A fresh clone
checks out the exact pin in detached state. Update pins deliberately after review.

An existing ws-dev-env repository root is respected. A fresh machine uses
`~/code/wesports`. The saved personal layer is ignored in this integration path
and saved configuration is unchanged. The legacy upstream bootstrap is not run;
its authentication and preview behavior differs from this integration entry point.

Missing wsg is installed in an isolated Python environment and its executable
directory is added to the user PATH, avoiding Homebrew's managed-Python restriction.
Shared skills use that interpreter when exporting the wsg skill.

## Private configuration and limits

Workbench runs `apply --after-shared` last, never `--replace`. It retains the
known local shared instruction reference and can adopt a fresh instruction file
containing only that reference with a backup. Other local edits remain conflicts.
Accounts, secrets, TODO contents and live queues are not migrated by this chain.
Private source/configuration files stay outside this public checkout.

Windows' legacy Herdr configuration is no longer applied automatically: it
still needs review of obsolete integrations. Shared Herdr installation and the
personal Herdr agent skill remain available; app configuration is a separate task.

Tests use temporary homes/fake installers. Native PowerShell and Bash fixtures
verify phase order and failure boundaries. Source checkout tests cover origin,
dirty/newer state, exact pins and fast-forward-only updates. No live-user setup
is run during development/CI.

Apply is not one transaction. Earlier successful changes remain after a later
failure; inspect current state before retrying. Real installation, private-source
authentication, applications and agent instruction loading still need target-
machine verification. Private Workbench dependencies/helpers are not all migrated.
