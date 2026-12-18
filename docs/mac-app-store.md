# Mac App Store from the command line

Tommy selected mas for PDFgear and Azure VPN Client on 2026-12-18. The Mac
catalog now uses their verified Mac App Store IDs, and the optional apps
Brewfile installs the mas prerequisite and declares both apps.

| Application | Publisher | App ID |
| --- | --- | --- |
| PDFgear | PDF GEAR TECH PTE. LTD. | 6469021132 |
| Azure VPN Client | Microsoft Corporation | 1553936137 |

Preview and apply through the existing optional apps selection:

```bash
bash bootstrap.sh --apps
bash bootstrap.sh --apply --apps
```

The upstream `mas` project provides a Mac App Store CLI and integrates with
Homebrew Bundle. Install the tool through Homebrew on the target Mac:

```bash
brew install mas
mas get 6469021132  # PDFgear
mas get 1553936137  # Azure VPN Client
```

`mas get` acquires free apps and installs them. `mas install` installs apps
already acquired/purchased by the signed-in Apple Account. Paid apps must first
be purchased in the App Store. Current upstream requirements include an Apple
Account already signed in to the App Store; CLI sign-in is not provided.

Installation requires administrator privileges, and mas can request them.
Apple Account authentication (password/Touch ID) can also be required by the
user's current security settings. Preserve those settings. A scripted invocation
does not guarantee unattended installation, and runtime behavior still needs
verification on the target Mac/macOS version.

Homebrew Bundle consumes the generated `mas` declarations. Numeric app IDs
are maintained in the shared catalog; the renderer includes `brew "mas"` once
in each group that needs it. Store IDs must be positive digit strings.
No account sign-in, app acquisition or installation is performed during
development or CI. The generated declarations are parsed on a native Mac runner;
actual installation still requires verification on the target Mac.

Sources:

- [mas commands and requirements](https://github.com/mas-cli/mas)
- [Homebrew Bundle package types](https://docs.brew.sh/Brew-Bundle-and-Brewfile)
- [PDFgear in the Swedish Mac App Store](https://apps.apple.com/se/app/pdfgear-pdf-editor-reader/id6469021132?mt=12)
- [Azure VPN Client in the Swedish Mac App Store](https://apps.apple.com/se/app/azure-vpn-client/id1553936137?mt=12)
