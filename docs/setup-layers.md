# Optional setup layers

Workstation remains a standalone Windows/Mac setup. Its native package choices
stay in `catalog/programs.json`; no external repository is required by default.

## Explicit selection

```bash
bash bootstrap.sh --apply --apps --dev
bash bootstrap.sh --apply --apps --dev --with-ws-dev-env
bash bootstrap.sh --apply --apps --dev --with-ws-dev-env --with-workbench
```

```powershell
./bootstrap.ps1 -Apply
./bootstrap.ps1 -Apply -WithWsDevEnv
./bootstrap.ps1 -Apply -WithWsDevEnv -WithWorkbench
```

Without apply these commands only preview. Workbench is an independent optional
choice; selecting ws-dev-env does not select Workbench. Ordinary setup does not
clone, authenticate against, or run either external source.

## Conditional skips

Native providers for Git, GitHub CLI, Python, Node, VS Code, Claude and Herdr
remain defined and active. `skip_with_ws_dev_env: true` marks an overlap; only
explicit ws-dev-env selection skips that package's local installation.

Mac keeps complete normal Brewfiles plus generated `.with-ws-dev-env` variants
that omit the marked overlaps. Windows package scripts accept `-WithWsDevEnv`
and guard only those install commands. Personal npm tools and configuration are
still applied. VS Code configuration follows `--apps`, or an explicitly selected
ws-dev-env installation that supplies the editor.

The selected shared layer runs before dependent personal npm/configuration steps.
Only its missing Git/GitHub CLI/Python prerequisites are seeded first. Default
standalone setup retains its original providers, including Node 24 on Mac.
Existing programs are never uninstalled by selecting either mode. Extra tools
shown with `manager: ws-dev-env`, such as Codex/Ghostty/pnpm/wsg, are supplied only
by the optional shared layer; they are not new standalone selections.

## Private sources and preservation

`catalog/layers.json` pins reviewed SSH source revisions. Selected layers need
existing GitHub/SSH authentication and access to their private repositories.
Previews do not run upstream installers/previews or perform clone/fetch/login.

Source directories are `~/code/wesports/ws-dev-env` and `~/code/workbench`.
Clean older checkouts can only fast-forward to the pin. Dirty, divergent,
mismatched or newer sources stop rather than being reset or moved. Existing
ws-dev-env repository roots are respected; fresh roots use `~/code/wesports`.
The saved personal layer/configuration is not changed or loaded by integration.

Workbench runs last only when selected, using `apply --after-shared` without
`--replace`. It preserves the known shared reference and refuses other local
conflicts. Private files, accounts, credentials, TODOs and live queues are not
copied into this public repo or migrated by this flow.

Legacy Herdr application configuration remains outside automatic setup pending
its separate obsolete-integration review. The installer/configuration files remain.

Tests exercise standalone and selected modes with temporary homes/fake installers,
including native PowerShell package guards, Bash ordering and failure boundaries.
No live-user setup runs in development/CI. Real target-machine installation,
authentication, applications and instruction loading still require verification.
Earlier successful changes remain after a later failure; this is not transactional.
