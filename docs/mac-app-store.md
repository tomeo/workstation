# Mac App Store from the command line

Reviewed 2026-12-18 in response to Tommy's CLI-installation question. This
documents a supported tool; it does not select or acquire any App Store apps.
PDFgear and Azure VPN Client remain pending in the program catalog.

The upstream `mas` project provides a Mac App Store CLI and integrates with
Homebrew Bundle. Install the tool through Homebrew on the target Mac:

```bash
brew install mas
mas search "PDFgear"
mas search "Azure VPN Client"
# After checking the exact app, publisher and ID:
mas get <app-id>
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

Homebrew Bundle supports declarations such as `mas "App Name", id: 123456789`.
The shared catalog could gain an explicit App Store adapter after app IDs and
installation choices are agreed. No App Store adapter is enabled by this change.

Sources:

- [mas commands and requirements](https://github.com/mas-cli/mas)
- [Homebrew Bundle package types](https://docs.brew.sh/Brew-Bundle-and-Brewfile)
