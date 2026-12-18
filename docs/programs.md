# Programs

Generated from `catalog/programs.json`; edit that source and run
`python tools/render_catalog.py`. Pending means no installation is enabled
on that platform; it does not mean the program is unavailable.

## Base

| Program | macOS | Windows |
| --- | --- | --- |
| Git | brew: `git` | scoop: `git` |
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
| Fira Code Nerd Font | brew cask: `font-fira-code-nerd-font` | scoop: `firacode-nf` |
| Google Chrome | brew cask: `google-chrome` | winget: `Google.Chrome` |
| Slack | brew cask: `slack` | winget: `SlackTechnologies.Slack` |
| Spotify | brew cask: `spotify` | winget: `Spotify.Spotify` |
| VLC | brew cask: `vlc` | winget: `VideoLAN.VLC` |
| Calibre | brew cask: `calibre` | winget: `calibre.calibre` |
| Obsidian | brew cask: `obsidian` | winget: `Obsidian.Obsidian` |
| SumatraPDF | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `SumatraPDF.SumatraPDF` |
| PDFgear | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `PDFgear.PDFgear` |
| DBeaver Community | brew cask: `dbeaver-community` | winget: `DBeaver.DBeaver.Community` |
| mRemoteNG | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `mRemoteNG.mRemoteNG` |
| WinSCP | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `WinSCP.WinSCP` |
| TreeSize Free | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `JAMSoftware.TreeSize.Free` |
| Claude | brew cask: `claude` | winget: `Anthropic.Claude` |
| Azure VPN Client | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `Microsoft.AzureVPNClient` |
| WhatsApp | brew cask: `whatsapp` | winget/msstore: `9NKSQGP7F2NH` |
| ChatGPT | brew cask: `chatgpt` | winget/msstore: `9PLM9XGG6VKS` |

## Dev

| Program | macOS | Windows |
| --- | --- | --- |
| 7-Zip | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `7zip` |
| Pandoc | brew: `pandoc` | scoop: `pandoc` |
| Go | brew: `go` | scoop: `go` |
| Terraform | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `terraform` |
| Google Cloud CLI | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `extras/gcloud` |
| PostgreSQL | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `postgresql` |
| dbmate | brew: `dbmate` | scoop: `dbmate` |
| Python 3.12 | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `versions/python312` |
| BIND tools | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `bind` |
| Telnet | Pending: Mac installation has not been selected; retained from the Windows setup. | scoop: `telnet` |
| Claude Code | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `@anthropic-ai/claude-code` |
| Microsoft 365 CLI | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `@pnp/cli-microsoft365` |
| Azure Functions Core Tools | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `azure-functions-core-tools` |
| Azurite | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `azurite` |
| diff-so-fancy | brew: `diff-so-fancy` | npm: `diff-so-fancy` |
| elasticdump | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `elasticdump` |
| md-mermaid-to-pdf | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `md-mermaid-to-pdf` |
| md-to-pdf | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `md-to-pdf` |
| Playwright | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `playwright` |
| Pyright | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `pyright` |
| TypeScript | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `typescript` |
| TypeScript language server | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `typescript-language-server` |
| Tailwind CSS | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `tailwindcss` |
| Wrangler | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `wrangler` |
| Yarn | Pending: Mac installation has not been selected; retained from the Windows setup. | npm: `yarn` |
| Azure CLI | brew cask: `azure-cli` | winget: `Microsoft.AzureCLI` |
| .NET SDK 8 | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `Microsoft.DotNet.SDK.8` |
| .NET SDK 10 | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `Microsoft.DotNet.SDK.10` |
| cloudflared | brew: `cloudflared` | winget: `Cloudflare.cloudflared` |
| Herdr Preview | Pending: Mac installation has not been selected; retained from the Windows setup. | winget: `Herdr.Herdr.Preview` |

## Notes

- **Google Cloud CLI:** Use Scoop on Windows; the previous setup also attempted the same Google Cloud SDK through winget.

## VS Code extensions

47 extension IDs are maintained in
`catalog/vscode-extensions.json`. The existing Windows installer consumes
this list. macOS extension installation remains a separate review.
