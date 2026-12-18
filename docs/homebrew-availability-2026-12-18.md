# Homebrew availability review, 2026-12-18

Source: Tommy asked whether all programs in the shared catalog exist in Homebrew.
This is a read-only availability assessment, not an approved change to package
selections. No installation mappings or installed software were changed.

## Result

- 41 program families have a matching active formula/cask in the official index.
- 2 have an official vendor Homebrew tap: Terraform and Azure Functions Core Tools.
- 5 existing npm packages have no exact official core/cask entry in this check.
- 6 desktop programs have no exact official core/cask entry in this check.
- sudo is already provided by macOS.

The index was read from the complete official formula/cask JSON APIs. Matching
covered tokens, aliases and old cask tokens; disabled packages were excluded.
An absence from these indexes is not proof that no community tap exists.
Availability does not establish version, release-channel, architecture or
configuration compatibility.

## Program-by-program findings

| Program | Finding | Package/source |
| --- | --- | --- |
| Git | Official formula | [`git`](https://formulae.brew.sh/formula/git) |
| sudo | Included in macOS | No separate package needed |
| 7-Zip | Official formula | [`sevenzip`](https://formulae.brew.sh/formula/sevenzip) |
| jq | Official formula | [`jq`](https://formulae.brew.sh/formula/jq) |
| Pandoc | Official formula | [`pandoc`](https://formulae.brew.sh/formula/pandoc) |
| Go | Official formula | [`go`](https://formulae.brew.sh/formula/go) |
| Terraform | Official vendor tap | [`hashicorp/tap/terraform`](https://developer.hashicorp.com/terraform/install) |
| Google Cloud CLI | Official cask | [`gcloud-cli`](https://formulae.brew.sh/cask/gcloud-cli) |
| PostgreSQL | Official formula | [`postgresql@19`](https://formulae.brew.sh/formula/postgresql@19) |
| dbmate | Official formula | [`dbmate`](https://formulae.brew.sh/formula/dbmate) |
| Python | Official formula | [`python@3.15`](https://formulae.brew.sh/formula/python@3.15) |
| Python 3.12 | Official formula | [`python@3.12`](https://formulae.brew.sh/formula/python@3.12) |
| BIND tools | Official formula | [`bind`](https://formulae.brew.sh/formula/bind) |
| Telnet | Official formula | [`telnet`](https://formulae.brew.sh/formula/telnet) |
| Node.js | Official formula | [`node@24`](https://formulae.brew.sh/formula/node@24) |
| Claude Code | Official cask | [`claude-code`](https://formulae.brew.sh/cask/claude-code) |
| Microsoft 365 CLI | No exact official core/cask package found | Existing npm package; review separately |
| Azure Functions Core Tools | Official vendor tap | [`azure/functions/azure-functions-core-tools@4`](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local?tabs=macos) |
| Azurite | Official formula | [`azurite`](https://formulae.brew.sh/formula/azurite) |
| diff-so-fancy | Official formula | [`diff-so-fancy`](https://formulae.brew.sh/formula/diff-so-fancy) |
| elasticdump | No exact official core/cask package found | Existing npm package; review separately |
| md-mermaid-to-pdf | No exact official core/cask package found | Existing npm package; review separately |
| md-to-pdf | No exact official core/cask package found | Existing npm package; review separately |
| Playwright | No exact official core/cask package found | Existing npm package; review separately |
| Pyright | Official formula | [`pyright`](https://formulae.brew.sh/formula/pyright) |
| TypeScript | Official formula | [`typescript`](https://formulae.brew.sh/formula/typescript) |
| TypeScript language server | Official formula | [`typescript-language-server`](https://formulae.brew.sh/formula/typescript-language-server) |
| Tailwind CSS | Official formula | [`tailwindcss`](https://formulae.brew.sh/formula/tailwindcss) |
| Wrangler | Official formula | [`wrangler`](https://formulae.brew.sh/formula/wrangler) |
| Yarn | Official formula | [`yarn`](https://formulae.brew.sh/formula/yarn) |
| Visual Studio Code | Official cask | [`visual-studio-code`](https://formulae.brew.sh/cask/visual-studio-code) |
| Fira Code Nerd Font | Official cask | [`font-fira-code-nerd-font`](https://formulae.brew.sh/cask/font-fira-code-nerd-font) |
| Google Chrome | Official cask | [`google-chrome`](https://formulae.brew.sh/cask/google-chrome) |
| Slack | Official cask | [`slack`](https://formulae.brew.sh/cask/slack) |
| Spotify | Official cask | [`spotify`](https://formulae.brew.sh/cask/spotify) |
| VLC | Official cask | [`vlc`](https://formulae.brew.sh/cask/vlc) |
| Calibre | Official cask | [`calibre`](https://formulae.brew.sh/cask/calibre) |
| Obsidian | Official cask | [`obsidian`](https://formulae.brew.sh/cask/obsidian) |
| SumatraPDF | No exact official core/cask package found | Existing Windows application; choose a Mac alternative if needed |
| PDFgear | No exact official core/cask package found | Mac App Store route exists |
| DBeaver Community | Official cask | [`dbeaver-community`](https://formulae.brew.sh/cask/dbeaver-community) |
| mRemoteNG | No exact official core/cask package found | Existing Windows application; choose a Mac alternative if needed |
| WinSCP | No exact official core/cask package found | Existing Windows application; choose a Mac alternative if needed |
| TreeSize Free | No exact official core/cask package found | Existing Windows application; choose a Mac alternative if needed |
| Claude | Official cask | [`claude`](https://formulae.brew.sh/cask/claude) |
| Azure VPN Client | No exact official core/cask package found | Mac App Store route exists |
| WhatsApp | Official cask | [`whatsapp`](https://formulae.brew.sh/cask/whatsapp) |
| ChatGPT | Official cask | [`chatgpt`](https://formulae.brew.sh/cask/chatgpt) |
| GitHub CLI | Official formula | [`gh`](https://formulae.brew.sh/formula/gh) |
| Azure CLI | Official cask | [`azure-cli`](https://formulae.brew.sh/cask/azure-cli) |
| .NET SDK 8 | Official cask (deprecated) | [`dotnet-sdk@8`](https://formulae.brew.sh/cask/dotnet-sdk@8) |
| .NET SDK 10 | Official cask | [`dotnet-sdk@10`](https://formulae.brew.sh/cask/dotnet-sdk@10) |
| cloudflared | Official formula | [`cloudflared`](https://formulae.brew.sh/formula/cloudflared) |
| Herdr Preview | Official formula | [`herdr`](https://formulae.brew.sh/formula/herdr) |
| ripgrep | Official formula | [`ripgrep`](https://formulae.brew.sh/formula/ripgrep) |

## Important distinctions

- The catalog says Herdr Preview on Windows. The `herdr` formula is an active
  Herdr terminal multiplexer release; this does not verify preview-channel parity.
  `herdr-app` is a separate desktop cask.
- `.NET SDK 8` is deprecated in Homebrew, although not yet disabled. Review the
  required SDK version before enabling installation.
- `playwright-cli` exists, but it is a separate package from the existing npm
  `playwright` library/tooling. It was not counted as an exact replacement.
- `md2pdf` exists, but it was not treated as an automatic replacement for
  `md-to-pdf` or `md-mermaid-to-pdf`.
- Some previously pending Mac entries do exist in Homebrew. Pending in the
  install catalog meant an installation choice had not been made.

## Sources

- [Full formula index](https://formulae.brew.sh/api/formula.json)
- [Full cask index](https://formulae.brew.sh/api/cask.json)
- [Terraform vendor installation](https://developer.hashicorp.com/terraform/install)
- [Azure Functions installation](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local?tabs=macos)
- [Microsoft 365 CLI installation](https://pnp.github.io/cli-microsoft365/user-guide/installing-cli/)
- [PDFgear for Mac](https://www.pdfgear.com/pdfgear-for-mac/)
- [PDFgear Mac App Store](https://apps.apple.com/us/app/pdfgear-pdf-editor-reader/id6469021132?mt=12)
- [Azure VPN Client guidance](https://learn.microsoft.com/azure/vpn-gateway/point-to-site-entra-vpn-client)
