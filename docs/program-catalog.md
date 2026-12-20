# Program catalog

`catalog/programs.json` is the source for desired software. A program has one
stable ID, a display name, a group and an explicit decision for both platforms.
Do not treat an omitted/unreviewed Mac package as proof that no Mac version exists.

```json
{
  "id": "google-chrome",
  "name": "Google Chrome",
  "group": "apps",
  "platforms": {
    "macos": {"manager": "brew", "kind": "cask", "package": "google-chrome"},
    "windows": {
      "manager": "winget",
      "package": "Google.Chrome",
      "stage": "winget",
      "detect_scoop": "googlechrome"
    }
  }
}
```

## Fields

| Field | Meaning |
| --- | --- |
| id | Stable logical program name, independent of package source |
| name | Human-readable program name |
| group | base, apps or dev |
| platforms.macos | Homebrew formula/cask, npm/Python CLI, mas app, OS-provided tool or explicit pending decision |
| platforms.windows | Scoop, winget or npm/Python CLI mapping, or explicit pending decision |
| notes | Optional reason for an important package/source choice |

Vendor Homebrew entries declare a `tap` (for example `hashicorp/tap`) and a
qualified package (`hashicorp/tap/terraform`). The renderer emits each tap once
per group before its packages. Only Homebrew entries may carry a tap, and the
package must belong to it. An optional `tap_url` supplies an explicit GitHub SSH
remote; all references to the same tap must use the same URL. Workstation uses
this for its own [pinned mRemoteNXT cask](mremotenxt.md) and vendor tap transport.
Package choices remain in the catalog; custom package definitions live in Casks/.
`trusted: true` on a qualified external package emits Homebrew's item-scoped
trust option. It is not emitted on tap declarations. The three explicitly
selected external items are trusted individually; entire taps remain untrusted.
See [the selected Mac versions](macos-package-choices.md)
and [proposed alternatives](mac-alternatives.md) for the remaining platform review.

Use `{"status": "unmapped", "reason": "..."}` when an installation is not yet
selected. It is shown in the overview and emits no install command. Do not invent
a replacement or silently drop a program. `manager: system` marks a built-in
macOS tool without installing another copy.

Windows mappings keep the existing setup sequence through `stage`:
`bootstrap`, `scoop`, `winget`, `node`, `vscode`, `fonts`. These describe when to
run a package install, separately from its shared group. The optional
`detect_scoop` field prevents winget installing another copy when the known Scoop
app already exists. `source: msstore` preserves Microsoft Store product IDs.

The supported adapters reflect existing choices. OneGet/PackageManagement is
not configured in this repository; adding another manager requires an adapter,
validation and a deliberate package-source decision.

Isolated Python entries use `manager: python`, the distribution `package`, its
`command`, a GitHub `repository` (`owner/repo`) and an explicit boolean `private`.
They omit the native Windows stage because `shared/cli_tools.py` handles them
on both platforms at the end of setup. No source code or credentials are stored
in the catalog. See [CLI tool installation](cli-tools.md).

Managed npm entries add `command` and `version` (`latest` or a numeric major).
The shared CLI installer checks command availability and the selected major,
then installs only when required. These entries are not emitted as ordinary
Homebrew Bundle npm entries; Windows retains a generated comment in its npm stage.

## Generated files and configuration

Mac npm entries use `manager: npm` and their existing npm package ID. They are
rendered as Homebrew Bundle `npm` entries in the selected group. The
workstation Node installation precedes
the optional npm group, so Bundle can find that npm executable. npm tools cannot
belong to the base group. They are installed globally by npm, with no explicit
sudo or change to the user's npm prefix configuration.

Tommy selected Microsoft 365 CLI, elasticdump, md-mermaid-to-pdf, md-to-pdf and
Playwright for npm on macOS on 2026-12-18. They are included in every Mac bootstrap run. [Mac App Store CLI options](mac-app-store.md) are documented
separately. Tommy also selected PDFgear and Azure VPN Client through mas on
2026-12-18. These use `manager: mas` and a positive numeric app ID in `package`.
The renderer adds the mas tool prerequisite to their group and generates the
App Store declarations. Both apps are included in every Mac bootstrap run.

Run `python tools/render_catalog.py` after catalog/template changes. It creates:

- `macos/Brewfile`, `.apps`, `.dev` from group and Homebrew mappings.
- Six Windows package scripts from catalog mappings and `windows/templates/*.in`.
- `docs/programs.md`, including visible pending platform decisions.

The generated files are committed. `--check` verifies them without writing;
CI runs this check on all three platforms. This permits reading/installing the
base package list before Python has been installed on a new computer.

Application settings, account sign-in, shell configuration and OS preferences
remain separate from the catalog. For example, the VS Code package belongs here,
its extension IDs live in `catalog/vscode-extensions.json`, and editor settings
live in `shared/vscode-settings.json`. Both platforms use the same merging writer
and extension installer; see [VS Code setup](vscode.md).

## Scope of the structure change, 2026-12-18

Source: Tommy asked to fix program-list structure before continuing the Mac move.
Existing Windows package and extension selections and existing Mac Homebrew
selections are retained. The duplicate Google Cloud SDK attempt through winget
is removed; Scoop remains its chosen Windows source. The npm TypeScript and
language-server packages now have separate records, so drift checking sees both.

The groups organize the macOS base/apps/dev installation order. All groups
are now installed by default. Windows keeps its full setup sequence. This refactor does not align installer
flags, select new Mac replacements, upgrade software or install anything on the
current machine. Those decisions can be made from the shared overview next.
