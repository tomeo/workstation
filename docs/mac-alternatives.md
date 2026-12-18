# Proposed Mac alternatives, 2026-12-18

Source: Tommy requested recommendations for the four remaining Windows-only
catalog entries. These are proposals, not selected packages, purchases or
installation commands. The four Mac catalog entries remain explicitly pending.

| Existing Windows application | Recommended Mac option | Why / boundary | Verified Brew cask |
| --- | --- | --- | --- |
| SumatraPDF | Skim | Focused PDF reading and annotations. Preview is already built into macOS and PDFgear is already selected if another PDF app is unnecessary. This does not claim full parity with SumatraPDF's non-PDF formats. | skim |
| mRemoteNG | Windows App for RDP/AVD, built-in Terminal for SSH | Focused clients for the required protocols. This does not provide a single multi-protocol session manager. Windows App is still a proposal. | windows-app; Terminal is built in |
| WinSCP | Cyberduck | Graphical SFTP/FTP and cloud-storage transfers, including existing OpenSSH configuration support. Workflow/session-import parity is not verified. | cyberduck |
| TreeSize Free | GrandPerspective | Visual disk-usage analysis using a treemap. Different layout from TreeSize's folder tree; current cask requires macOS 14+. | grandperspective |

Tommy rejected Royal TSX on 2026-12-18 because its scope was too broad for the
desired setup. It is withdrawn from the recommendations and was never selected
or installed. The revised proposal uses Microsoft's Windows App for RDP/AVD and
the existing Terminal/OpenSSH tools for SSH. Windows App's current cask requires
macOS 15+. This revised proposal has not yet been selected for installation.

The proposed cask tokens were verified active in the official Homebrew API
on 2026-12-18. Package presence is not a license grant or a target-machine test.
GrandPerspective is free from its upstream download; its App Store distribution
is paid. No paid product was bought or trial activated.

Sources:

- [Skim](https://skim-app.sourceforge.io/)
- [Apple Preview](https://support.apple.com/guide/preview/welcome/mac)
- [Microsoft Windows App connections](https://learn.microsoft.com/en-us/windows-app/get-started-connect-devices-desktops-apps)
- [Apple Terminal remote connections](https://support.apple.com/guide/terminal/connect-to-servers-trml1018/mac)
- [Cyberduck protocols and features](https://cyberduck.io/)
- [GrandPerspective](https://grandperspectiv.sourceforge.net/)
- [Cyberduck cask](https://formulae.brew.sh/cask/cyberduck)
- [Skim cask](https://formulae.brew.sh/cask/skim)
- [GrandPerspective cask](https://formulae.brew.sh/cask/grandperspective)
- [Windows App cask](https://formulae.brew.sh/cask/windows-app)
