# Shared VS Code setup

Both platforms use `shared/vscode-settings.json` and the 46 extension IDs in
`catalog/vscode-extensions.json`. Windows installs VS Code through Scoop; Mac installs it with `--apps` through
Homebrew. These selections remain in this repository and run normally. The complete
ws-dev-env flow follows workstation; neither editor installation nor personal
configuration is conditionally removed. See [setup sequence](setup-layers.md).

## Independent configuration

With Node/npm and stable VS Code installed, from the repository root:

```bash
node tools/vscode/setup.cjs plan
npm ci --prefix tools/vscode --ignore-scripts --no-audit --no-fund
node tools/vscode/setup.cjs apply
node tools/vscode/setup.cjs doctor
```

Use `npm.cmd` in Windows PowerShell when its execution policy blocks `npm.ps1`.
The regular bootstrap installs the locked JSONC dependency automatically.
Preview requires only Node, writes nothing and lists the intended target and
scope; apply validates the existing JSONC before any extension installation.
Doctor reports settings drift and missing extensions without writing anything.

Targets are the stable VS Code default profile:

- Mac: `~/Library/Application Support/Code/User/settings.json`.
- Windows Scoop: `<SCOOP>/apps/vscode/current/data/user-data/User/settings.json`
  when its portable data directory exists; `SCOOP` defaults to `~/scoop`.
- Other Windows installations: `%APPDATA%/Code/User/settings.json`.

Scoop's intentional current/data junctions are resolved first. Linked settings
files or parents below that data root are refused. Insiders, named profiles,
remote/WSL settings and project settings are not managed. Close VS Code or avoid
editing settings while applying; concurrent file changes cause setup to stop.
Settings Sync can also change these values and remains under the user's control.

## Behavior and rollback

The shared preferences preserve the existing Solarized Dark theme, size 11,
ligatures, whitespace display, hidden minimap/editor icons/activity bar, zoom,
LF line endings, disabled format-on-save and automatic JavaScript import updates.
The font list supports both current FiraCode Nerd Font and the older Windows name.
Fira Code is installed with the regular platform app setup.

The old activity bar setting is replaced by `workbench.activityBar.location`.
The setup no longer enforces disabled large-file optimizations or a Windows menu
bar setting. Existing values outside the shared file are left in place.

The merger uses Microsoft's pinned `jsonc-parser` to preserve comments, trailing
commas and unrelated settings. Managed keys take the values in the shared file.
Invalid JSONC and duplicate top-level keys stop setup. Existing files receive
an exact `settings.json.workstation-backup-<id>` backup before replacement.
Repeated apply with no drift creates no new backup. To undo settings changes,
close VS Code and restore the chosen backup. For a newly created file, remove
the managed keys after review, retaining any settings added later.

Only missing extensions are installed. Extra installed extensions are never
uninstalled. If an install fails, earlier successful extension installs remain;
settings are not written and the next run retries missing items. Extension IDs
are checked after installation. Versions follow Marketplace releases.

## Extension review, 2026-12-18

Removed `ms-azuretools.vscode-docker` from future installs: it is now an extension
pack wrapping Container Tools, which was already selected. Microsoft explicitly
[supports keeping only Container Tools](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-docker).
The other 46 IDs are retained as existing user choices; age or overlapping names
alone do not establish that an extension is unused. This is not a full extension
compatibility audit. Nothing is automatically uninstalled from existing machines.

References: [VS Code CLI](https://code.visualstudio.com/docs/configure/command-line),
[settings locations](https://code.visualstudio.com/docs/configure/settings),
[JSONC parser](https://github.com/microsoft/node-jsonc-parser).

Tests cover JSONC preservation, backups/idempotence, platform paths, linked paths,
CLI failures, install readback and concurrent edits using disposable homes and
a fake extension CLI. Bootstrap tests check optional Mac integration. No live
editor profile is modified during development or CI. Actual editor/font behavior
and Marketplace extension compatibility must be verified on the target machines.
