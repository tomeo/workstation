# Programs

Generated from `catalog/programs.json`; edit that source and run
`python tools/render_catalog.py`. Pending means no installation is enabled
on that platform; it does not mean the program is unavailable.

Package lists are installed directly by workstation.

## Base

| Program | macOS | Windows |
| --- | --- | --- |
| Git | brew: `git` | scoop: `git` |
| Starship | brew: `starship` | Pending: Selected for macOS only; Windows installation is not enabled. |
| sudo | Provided by the operating system | scoop: `sudo` |
| jq | brew: `jq` | scoop: `jq` |
| Python | brew: `python` | scoop: `python` |
| Node.js | brew: `node@24` | scoop: `nodejs-lts` |
| GitHub CLI | brew: `gh` | winget: `GitHub.cli` |
| ripgrep | brew: `ripgrep` | Pending: Not part of the previous Windows selection; installation is not enabled. |

## Apps

| Program | macOS | Windows |
| --- | --- | --- |
| Visual Studio Code | brew cask: `visual-studio-code` | scoop: `vscode` |
| Ghostty | brew cask: `ghostty` | Pending: Selected for macOS only; Windows installation is not enabled. |
| Fira Code Nerd Font | brew cask: `font-fira-code-nerd-font` | scoop: `firacode-nf` |
| Google Chrome | brew cask: `google-chrome` | winget: `Google.Chrome` |
| Microsoft Office | brew cask: `microsoft-office` | Pending: Selected for macOS only; Windows installation is not enabled. |
| Microsoft Teams | brew cask: `microsoft-teams` | Pending: Selected for macOS only; Windows installation is not enabled. |
| Slack | brew cask: `slack` | winget: `SlackTechnologies.Slack` |
| Spotify | brew cask: `spotify` | winget: `Spotify.Spotify` |
| VLC | brew cask: `vlc` | winget: `VideoLAN.VLC` |
| Calibre | brew cask: `calibre` | winget: `calibre.calibre` |
| Obsidian | brew cask: `obsidian` | winget: `Obsidian.Obsidian` |
| SumatraPDF | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `SumatraPDF.SumatraPDF` |
| PDFgear | mas: `6469021132` | winget: `PDFgear.PDFgear` |
| DBeaver Community | brew cask: `dbeaver-community` | winget: `DBeaver.DBeaver.Community` |
| mRemoteNG | brew cask: `tomeo/workstation/mremotenxt` | winget: `mRemoteNG.mRemoteNG` |
| WinSCP | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `WinSCP.WinSCP` |
| TreeSize Free | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `JAMSoftware.TreeSize.Free` |
| Claude | brew cask: `claude` | winget: `Anthropic.Claude` |
| Azure VPN Client | mas: `1553936137` | winget: `Microsoft.AzureVPNClient` |
| WhatsApp | brew cask: `whatsapp` | winget/msstore: `9NKSQGP7F2NH` |
| ChatGPT | brew cask: `chatgpt` | winget/msstore: `9PLM9XGG6VKS` |
| Tailscale | brew cask: `tailscale-app` | winget: `tailscale.tailscale` |

## Dev

| Program | macOS | Windows |
| --- | --- | --- |
| 7-Zip | brew: `sevenzip` | scoop: `7zip` |
| Pandoc | brew: `pandoc` | scoop: `pandoc` |
| Go | brew: `go` | scoop: `go` |
| Terraform | brew: `hashicorp/tap/terraform` | scoop: `terraform` |
| Google Cloud CLI | brew cask: `gcloud-cli` | scoop: `extras/gcloud` |
| PostgreSQL | brew: `postgresql@19` | scoop: `postgresql` |
| dbmate | brew: `dbmate` | scoop: `dbmate` |
| Python 3.12 | brew: `python@3.12` | scoop: `versions/python312` |
| BIND tools | brew: `bind` | scoop: `bind` |
| Telnet | brew: `telnet` | scoop: `telnet` |
| Claude Code | brew cask: `claude-code` | npm: `@anthropic-ai/claude-code` |
| Microsoft 365 CLI | npm: `@pnp/cli-microsoft365` | npm: `@pnp/cli-microsoft365` |
| Azure Functions Core Tools | brew: `azure/functions/azure-functions-core-tools@4` | npm: `azure-functions-core-tools` |
| Azurite | brew: `azurite` | npm: `azurite` |
| diff-so-fancy | brew: `diff-so-fancy` | npm: `diff-so-fancy` |
| elasticdump | npm: `elasticdump` | npm: `elasticdump` |
| md-mermaid-to-pdf | npm: `md-mermaid-to-pdf` | npm: `md-mermaid-to-pdf` |
| md-to-pdf | npm: `md-to-pdf` | npm: `md-to-pdf` |
| Playwright | npm: `playwright` | npm: `playwright` |
| Pyright | brew: `pyright` | npm: `pyright` |
| TypeScript | brew: `typescript` | npm: `typescript` |
| TypeScript language server | brew: `typescript-language-server` | npm: `typescript-language-server` |
| Tailwind CSS | brew: `tailwindcss` | npm: `tailwindcss` |
| Wrangler | brew: `wrangler` | npm: `wrangler` |
| Yarn | brew: `yarn` | npm: `yarn` |
| Azure CLI | brew cask: `azure-cli` | winget: `Microsoft.AzureCLI` |
| .NET SDK 8 | brew cask: `dotnet-sdk@8` | winget: `Microsoft.DotNet.SDK.8` |
| .NET SDK 10 | brew cask: `dotnet-sdk@10` | winget: `Microsoft.DotNet.SDK.10` |
| cloudflared | brew: `cloudflared` | winget: `Cloudflare.cloudflared` |
| Herdr Preview | brew: `herdr` | winget: `Herdr.Herdr.Preview` |
| Codex CLI | npm: `@openai/codex@latest` | npm: `@openai/codex@latest` |
| pnpm 9 | npm: `pnpm@9` | npm: `pnpm@9` |
| wsg-cli | Python CLI: `wsg` from `Wesports-Scandinavia-AB/wsg-cli` | Python CLI: `wsg` from `Wesports-Scandinavia-AB/wsg-cli` |
| wa-cli | Python CLI: `wa` from `tomeo/wa-cli` | Python CLI: `wa` from `tomeo/wa-cli` |
| fb-cli | Python CLI: `fb` from `tomeo/fb-cli` | Python CLI: `fb` from `tomeo/fb-cli` |

## Notes

- **Google Cloud CLI:** Use Scoop on Windows; the previous setup also attempted the same Google Cloud SDK through winget.
- **PostgreSQL:** macOS selects PostgreSQL major 19. Installing the formula can initialize a local cluster; this setup does not start a database service or migrate existing databases.
- **Microsoft Office:** Installs the Microsoft Office suite on macOS. Activation requires an eligible license/account; the current cask requires macOS 15 or later.
- **Microsoft Teams:** The microsoft-office cask does not include Teams on macOS, so it is installed separately.
- **mRemoteNG:** macOS selects mRemoteNXT 0.10.0-beta through the reviewed Workstation cask. The release requires Apple Silicon and macOS 14+. Trial with a private copy of confCons.xml; real connection compatibility is not yet verified.
- **Tailscale:** The app installs on both desktop platforms; signing in and approving the VPN configuration remain local to each computer.
- **.NET SDK 8:** Legacy SDK retained for compatibility with the existing Windows selection. Homebrew marks the Mac cask deprecated; do not treat it as the default for new projects.
- **Herdr Preview:** Windows uses Herdr Preview. macOS selects the stable herdr CLI formula; release-channel and configuration parity remain unverified. The separate herdr-app desktop cask is not selected.

## VS Code extensions

46 extension IDs are maintained in
`catalog/vscode-extensions.json`. Both platform installers consume
this list through `tools/vscode/setup.cjs`; see [VS Code setup](vscode.md).
