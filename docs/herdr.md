# Herdr configuration and webar

The normal Mac and Windows bootstraps run `shared/herdr_setup.py` after the CLI
tools. Installing the Herdr package alone previously omitted these customizations.

Included on both platforms:

- Solarized theme, symbol indicators, priority sorting and workspace shortcuts.
- Status row: agents, computer pressure (CPU, memory and swap), and inbox counts.
- webar: Meetings, Site Watch, Vartex Pulse, PRs, Projects and On/Offboarding.
  One owned panel set follows the active workspace without stealing focus.

The historical Grit status provider is not installed or enabled. The separate
Herdr Desktop application is not selected.

## Installation and reruns

Rerun the normal README installation command. Python 3.12 provides an isolated
runtime with `psutil` and `tomlkit` under `~/.local/share/workstation/herdr/runtime`.
Matching requirements and healthy environments are reused; incomplete runtime
setup is repaired. The installed plugin and status providers live alongside it,
so they do not depend on the checkout remaining in place.

Herdr configuration is merged at `~/.config/herdr/config.toml` on Mac and
`%APPDATA%/herdr/config.toml` on Windows. The selected preferences and three owned
status entries are updated; unrelated settings and status entries remain.
Changed files receive uniquely named `.workstation-backup-*` copies.
Identical files are left untouched on rerun.

The installer links `tomeo.webar` and requests `herdr server reload-config`.
It preserves a locally disabled plugin. It never stops the server or changes
its access policy. If the current terminal cannot access the server, setup
warns and prints the link command to run from an authorized terminal.

Startup hooks run at the next Herdr server start. Workspace focus events also
reconcile the panels. To open them immediately in an existing session, run:

```sh
herdr plugin action invoke tomeo.webar.ensure
```

## Accounts and local settings

Existing plugin `settings.json` stays outside Git and is preserved. Locate it with
`herdr plugin config-dir tomeo.webar`. If its calendar account is unset, setup
uses the identity reported by the existing local `wsg graph status --json` cache.
No credentials or sessions are copied. When no account is available, setup
warns to run `wsg graph login` and rerun setup. GitHub panels use existing `gh`
authentication. Missing service access remains visible in the affected panel.

Local project roots, work TODO paths and service preferences can be configured
in the plugin's settings. See [webar details](../shared/herdr/plugins/webar/README.md).
Private TODO files are not read by the plugin.

## Verification limits

Offline tests cover merging, reruns, settings preservation, access warnings,
disabled plugins, manifest commands, panel behavior and provider failures.
They do not establish native UI rendering or access to personal services.
Verify Mac metrics, workspace following and authenticated panels on the target
computer. macOS uses POSIX locking and process checks; Windows retains its
native adapters.
