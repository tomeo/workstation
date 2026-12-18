# Proposed Mac alternatives, 2026-12-18

Source: Tommy requested recommendations for the four remaining Windows-only
catalog entries. Skim, Cyberduck and GrandPerspective remain proposals.
Tommy subsequently selected mRemoteNXT; its setup and trial are documented
[separately](mremotenxt.md). Three Mac catalog entries remain pending.

| Existing Windows application | Recommended Mac option | Why / boundary | Installation source |
| --- | --- | --- | --- |
| SumatraPDF | Skim | Focused PDF reading and annotations. Preview is already built into macOS and PDFgear is already selected if another PDF app is unnecessary. This does not claim full parity with SumatraPDF's non-PDF formats. | skim |
| mRemoteNG | mRemoteNXT, selected for a trial | Native connection tree, panels and protocol tabs, plus direct mRemoteNG config import. Currently beta; live target-Mac compatibility remains untested. | Pinned Workstation Brew cask, official upstream GitHub DMG |
| WinSCP | Cyberduck | Graphical SFTP/FTP and cloud-storage transfers, including existing OpenSSH configuration support. Workflow/session-import parity is not verified. | cyberduck |
| TreeSize Free | GrandPerspective | Visual disk-usage analysis using a treemap. Different layout from TreeSize's folder tree; current cask requires macOS 14+. | grandperspective |

Tommy rejected Royal TSX on 2026-12-18 because its scope was too broad. He then
clarified that he wants an mRemoteNG-like application. Separate Windows App and
Terminal clients do not meet that unified-manager requirement. Neither proposal
was selected or installed. Tommy later approved mRemoteNXT; installation is now
configured, while the actual target-Mac trial is still pending.

## mRemoteNXT assessment

The upstream project explicitly targets mRemoteNG users: a folder tree,
attribute inheritance, panels and embedded SSH/RDP/VNC/Telnet/web sessions.
Its documented import reads `confCons.xml` schemas 2.6 through 2.9. These are
upstream claims, not results from importing Tommy's actual configuration.

GitHub's release API identified `v0.10.0-beta`, published 2026-12-04, as the
latest release on 2026-12-18. The DMG asset is approximately 27 MB. Despite
GitHub's prerelease flag being false, the release name and README explicitly
describe beta software. The tagged README still labels the older 0.9.1 release
as latest in its table; the release API was used for the actual latest tag.

The website lists Apple Silicon/macOS 14+, and the release-tag README lists
macOS 14+, while the development-branch README now says macOS 26+ on Apple
Silicon. Target model/OS and actual binary compatibility therefore need checking
before adoption. The developer states that the DMG is signed/notarized and
bundles its protocol libraries; the binary/signature was not independently tested.

Use a private copy of the connection file for any future trial. The release
documents partial inheritance behavior and restrictions for older encrypted
schemas; full authentication, RDP gateway, clipboard and protocol parity are not
established. Do not copy connection files or credentials into this public repo.
The initial assessment did not download or install the app. After Tommy's
selection, the official DMG was downloaded and inspected and a pinned cask
was added. Its actual plist and Mach-O metadata confirm macOS 14+ and ARM64 for
this release, superseding the earlier requirement uncertainty above. No app
was installed/launched and no connection file or credentials were imported.

The Skim, Cyberduck and GrandPerspective cask tokens were verified active in the official Homebrew API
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
- [mRemoteNXT project](https://cremenescu.ro/en/mremotenxt/)
- [mRemoteNXT v0.10.0-beta release](https://github.com/cremenescu/mRemoteNXT/releases/tag/v0.10.0-beta)
- [Release-tag README and limitations](https://github.com/cremenescu/mRemoteNXT/blob/v0.10.0-beta/README.md)
