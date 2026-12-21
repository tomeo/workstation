# Remaining macOS package choices, 2026-12-18

Native provider choices below remain selected and are installed directly by this
repository's package/configuration flow.

Source: Tommy asked to enable the remaining 19 identified Homebrew mappings
and propose alternatives for four Windows applications. The 19 entries now
belong to the development group, included in the complete default installation. The four desktop
alternatives remain proposals and emit no installation commands.

## Selected mappings

| Program | macOS package | Decision |
| --- | --- | --- |
| 7-Zip | sevenzip | Official command-line package |
| Terraform | hashicorp/tap/terraform | Official HashiCorp tap; current release |
| Google Cloud CLI | gcloud-cli | Official cask |
| PostgreSQL | postgresql@19 | Explicit major 19; currently 19.0 |
| Python 3.12 | python@3.12 | Explicit compatibility interpreter, alongside default Python |
| BIND tools | bind | Official formula |
| Telnet | telnet | Official client formula |
| Claude Code | claude-code | Official cask; existing Windows npm mapping is retained |
| Azure Functions Core Tools | azure/functions/azure-functions-core-tools@4 | Official Microsoft tap; major 4, currently 4.17.0 |
| Azurite | azurite | Official formula |
| Pyright | pyright | Official formula |
| TypeScript | typescript | Official current formula |
| TypeScript language server | typescript-language-server | Official current formula |
| Tailwind CSS | tailwindcss | Official current formula |
| Wrangler | wrangler | Official current formula |
| Yarn | yarn | Homebrew's Yarn Classic package, currently 1.22.22 |
| .NET SDK 8 | dotnet-sdk@8 | Legacy compatibility SDK; cask is deprecated but not disabled |
| .NET SDK 10 | dotnet-sdk@10 | Explicit SDK major 10 |
| Herdr Preview | herdr | Stable Mac CLI formula; Windows keeps its Preview package |

Homebrew supplies current patch releases; these are package/major choices,
not an exact-version lock. Existing Windows packages are unchanged. Existing
project lockfiles, language runtimes and deployment settings are not migrated
or rewritten by this setup change.

## Operational details and limits

- The catalog records each vendor tap explicitly. The renderer declares it
  before qualified packages. Later mRemoteNXT integration verified that loading
  external items requires trust: the selected vendor formulas and custom cask
  now declare item-scoped trust, without trusting their entire taps. Authentication
  and macOS security checks remain intact.
- PostgreSQL is keg-only. The shared shell exposes the selected major's client
  bin directory on Apple Silicon or Intel. Homebrew can initialize a local
  database cluster when installing the formula; this setup does not start a
  PostgreSQL service or migrate existing databases.
- Python 3.12 is available as `python3.12`; the existing default Python choice
  is retained. The selected Homebrew Node 24 remains the npm-tool interpreter.
- Dependencies may add other runtime versions. In particular, several formulae
  depend on Homebrew's default Node, Google Cloud CLI depends on Python 3.14,
  and the versioned .NET casks depend on the default .NET SDK cask. Major-version
  selections do not imply that these are the only installed runtimes.
- .NET 8 is retained for compatibility with the prior Windows selection.
  Homebrew marks the cask deprecated, with a scheduled disable date of
  2027-11-10. It should not be the default for new projects.
- Herdr selects its terminal CLI, not the separate `herdr-app` desktop cask.
  Preview-channel/configuration parity and target-Mac runtime behavior remain
  unverified. Installing software does not migrate Herdr profiles or agent skills.

## Microsoft Office, 2026-12-21

Microsoft Office is selected in the apps group through Homebrew's official
[`microsoft-office` cask](https://formulae.brew.sh/cask/microsoft-office).
It is included in the default Mac setup and installed on rerun when missing.
Activation requires an eligible Microsoft license/account. The reviewed cask
requires macOS 15 or later and conflicts with Homebrew's individual Word,
Excel, PowerPoint, Outlook and OneNote casks. No individual Office casks are
selected in this catalog. Windows installation is not selected.

Package availability was verified against Homebrew on 2026-12-21; actual
installation and activation on a target Mac remain unverified.

## Evidence for earlier package choices

On 2026-12-18, the 17 core/cask records were read from Homebrew's current JSON
API; all were enabled. The .NET 8 cask was marked deprecated. The two vendor
formula sources were inspected through GitHub: HashiCorp Terraform 1.17.3
and Azure Functions Core Tools 4.17.0, both with Intel/ARM download branches.
This verifies package availability and declarations, not actual installation.

- [Official Homebrew formula/cask index](https://formulae.brew.sh/)
- [Terraform installation](https://developer.hashicorp.com/terraform/install)
- [HashiCorp formula source](https://github.com/hashicorp/homebrew-tap/blob/main/Formula/terraform.rb)
- [Azure Functions installation](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local?tabs=macos)
- [Azure Functions formula source](https://github.com/Azure/homebrew-functions/blob/master/Formula/azure-functions-core-tools%404.rb)
- [PostgreSQL 19 formula](https://formulae.brew.sh/formula/postgresql@19)
- [.NET 8 cask status](https://formulae.brew.sh/cask/dotnet-sdk@8)
- [Herdr formula](https://formulae.brew.sh/formula/herdr)
- [Proposed Windows-app alternatives](mac-alternatives.md)
