# Programs

Generated from `catalog/programs.json`; edit that source and run
`python tools/render_catalog.py`. Pending means no installation is enabled
on that platform; it does not mean the program is unavailable.

## Base

| Program | macOS | Windows |
| --- | --- | --- |
| Git | ws-dev-env: `git` | ws-dev-env: `git` |
| sudo | Provided by the operating system | scoop: `sudo` |
| jq | brew: `jq` | scoop: `jq` |
| Python | ws-dev-env: `python` | ws-dev-env: `python` |
| Node.js | ws-dev-env: `node` | ws-dev-env: `node` |
| GitHub CLI | ws-dev-env: `gh` | ws-dev-env: `gh` |
| ripgrep | brew: `ripgrep` | Pending: Not part of the previous Windows selection; installation is not enabled. |

## Apps

| Program | macOS | Windows |
| --- | --- | --- |
| Visual Studio Code | ws-dev-env: `vscode` | ws-dev-env: `vscode` |
| Fira Code Nerd Font | brew cask: `font-fira-code-nerd-font` | scoop: `firacode-nf` |
| Google Chrome | brew cask: `google-chrome` | winget: `Google.Chrome` |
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
| Claude | ws-dev-env: `claude-desktop` | ws-dev-env: `claude-desktop` |
| Azure VPN Client | mas: `1553936137` | winget: `Microsoft.AzureVPNClient` |
| WhatsApp | brew cask: `whatsapp` | winget/msstore: `9NKSQGP7F2NH` |
| ChatGPT | brew cask: `chatgpt` | winget/msstore: `9PLM9XGG6VKS` |
| Terminal | ws-dev-env: `ghostty` | ws-dev-env: `windows-terminal` |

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
| BIND tools | brew: `bind` | scoop: `bind` |
| Telnet | brew: `telnet` | scoop: `telnet` |
| Claude Code | ws-dev-env: `claude-code` | ws-dev-env: `claude-code` |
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
| Herdr Preview | ws-dev-env: `herdr` | ws-dev-env: `herdr` |
| Codex CLI | ws-dev-env: `codex` | ws-dev-env: `codex` |
| Herdr Desktop | ws-dev-env: `herdr-app` | ws-dev-env: `herdr-app` |
| pnpm | ws-dev-env: `pnpm` | ws-dev-env: `pnpm` |
| wsg-cli | ws-dev-env: `wsg-cli` | ws-dev-env: `wsg-cli` |

## Notes

- **Git:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **Google Cloud CLI:** Use Scoop on Windows; the previous setup also attempted the same Google Cloud SDK through winget.
- **PostgreSQL:** macOS selects PostgreSQL major 19. Installing the formula can initialize a local cluster; this setup does not start a database service or migrate existing databases.
- **Python:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **Node.js:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **Claude Code:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **Visual Studio Code:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **mRemoteNG:** macOS selects mRemoteNXT 0.10.0-beta through the reviewed Workstation cask. The release requires Apple Silicon and macOS 14+. Trial with a private copy of confCons.xml; real connection compatibility is not yet verified.
- **Claude:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **GitHub CLI:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **.NET SDK 8:** Legacy SDK retained for compatibility with the existing Windows selection. Homebrew marks the Mac cask deprecated; do not treat it as the default for new projects.
- **Herdr Preview:** Installed by the shared ws-dev-env layer; workstation applies personal configuration afterward where applicable.
- **Terminal:** The shared layer supplies Ghostty on macOS and Windows Terminal on Windows.

## VS Code extensions

46 extension IDs are maintained in
`catalog/vscode-extensions.json`. Both platform installers consume
this list through `tools/vscode/setup.cjs`; see [VS Code setup](vscode.md).
