# Proposed Mac alternatives, 2026-12-18

Source: Tommy requested recommendations for the four remaining Windows-only
catalog entries. These are proposals, not selected packages, purchases or
installation commands. The four Mac catalog entries remain explicitly pending.

| Existing Windows application | Recommended Mac option | Why / boundary | Verified Brew cask |
| --- | --- | --- | --- |
| SumatraPDF | Skim | Focused PDF reading and annotations. Preview is already built into macOS and PDFgear is already selected if another PDF app is unnecessary. This does not claim full parity with SumatraPDF's non-PDF formats. | skim |
| mRemoteNG | Royal TSX | A connection manager for RDP, SSH and VNC. A limited Free Edition exists; broader usage may require a paid license. Confirm the selected release's licensing before adoption. | royal-tsx |
| WinSCP | Cyberduck | Graphical SFTP/FTP and cloud-storage transfers, including existing OpenSSH configuration support. Workflow/session-import parity is not verified. | cyberduck |
| TreeSize Free | GrandPerspective | Visual disk-usage analysis using a treemap. Different layout from TreeSize's folder tree; current cask requires macOS 14+. | grandperspective |

For predominantly Azure Virtual Desktop/RDP use, Microsoft's Windows App is
another candidate rather than a full multi-protocol mRemoteNG replacement.
The current `windows-app` cask requires macOS 15+. It is not selected here.

All five cask tokens above were verified active in the official Homebrew API
on 2026-12-18. Package presence is not a license grant or a target-machine test.
GrandPerspective is free from its upstream download; its App Store distribution
is paid. No paid product was bought or trial activated.

Sources:

- [Skim](https://skim-app.sourceforge.io/)
- [Apple Preview](https://support.apple.com/guide/preview/welcome/mac)
- [Royal TSX features and editions](https://royalapps.com/ts/mac/features)
- [Royal Apps licensing](https://community.royalapps.com/t/licensing-faqs/213)
- [Cyberduck protocols and features](https://cyberduck.io/)
- [GrandPerspective](https://grandperspectiv.sourceforge.net/)
- [Royal TSX cask](https://formulae.brew.sh/cask/royal-tsx)
- [Cyberduck cask](https://formulae.brew.sh/cask/cyberduck)
- [Skim cask](https://formulae.brew.sh/cask/skim)
- [GrandPerspective cask](https://formulae.brew.sh/cask/grandperspective)
- [Windows App cask](https://formulae.brew.sh/cask/windows-app)
