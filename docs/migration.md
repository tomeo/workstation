# Consolidation review, 2026-12-18

Source: Tommy's request to move from Windows to Mac and combine winit/dotfiles.
Sources: winit master and dotfiles master e8f0b82. The complete winit history
is imported under windows using git subtree without squashing. Original dotfiles
are retained under legacy/2014. That directory is never installed or executed.

## Original dotfiles assessment

| Source | Decision | Reason |
| --- | --- | --- |
| .profile: ll/la | Keep in shared shell | Portable and still useful |
| .profile: prompt | Leave to shell defaults | Bash prompt syntax is not portable to Zsh |
| .profile: PATH | Replace | Hard-coded user and old Android SDK paths |
| .gitconfig: aliases | Keep useful subset | Overlaps with current winit defaults |
| .gitconfig: identity | Do not install | Old personal email must not overwrite current identity |
| .gitconfig: GitHub user/editor/git-svn | Retire from active setup | Old or unnecessary configuration; editor was in the wrong section |
| .osx | Reference only | Old applications/preferences, security warning suppression, local backup disabling and app termination |
| .symlinks | Replace with setup.py | Relative links and no conflict/backup handling |
| .vimrc and Solarized assets | Reference only | Current Windows workflow uses VS Code; Vim intent has not been reconfirmed |

## Windows reuse and boundaries

- Keep current app scripts and Windows preferences under windows.
- Replace duplicated shell files with the shared merging installer.
- Root entry points install immediately. Windows setup retains existing system
  installer behavior; it is not transactional or fully audited.
- The Windows guide retains old winit bootstrap URLs. Use the root entry point
  here; the original winit repository is unchanged for compatibility.
- No changes to the live Windows machine are required for this work.
- Herdr configuration, webar and the three active status providers are shared
  and installed by default on both platforms. Historical Grit integration is
  excluded. See [Herdr setup](herdr.md); native session validation remains.
- Windows Git configuration still supplies Windows-specific diff/color setup;
  shared aliases and line-ending defaults are included by the shared installer.

## Mac coverage and remaining decisions

Later on 2026-12-18, Tommy selected the five npm tools, two mas apps and all
19 remaining identified Brew mappings. See [current package choices](macos-package-choices.md).
This supersedes the earlier pending package-source/version decisions below;
application configuration and target-machine validation are still outstanding.
Three desktop replacements remain [unselected proposals](mac-alternatives.md).
Tommy subsequently selected [mRemoteNXT](mremotenxt.md) for the Mac connection
manager; the pinned installer is configured, while its target-Mac trial is pending.

All native package choices remain. Setup installs this repository's programs
and configuration directly. Private Workbench is separately optional; see
[private setup](workbench.md). Mac now defaults to all catalog groups and has a public one-line installer.
Target-machine parity is unverified.

| Area | Next verification on the Mac |
| --- | --- |
| Hardware/OS | Verify macOS version, CPU architecture and application requirements |
| Accounts | Establish SSH/Git identity and sign in to work/cloud applications separately |
| Private workbench | Clone privately; review path portability before applying its installer |
| Agent CLIs/MCP/skills | Shared Claude Code MCP/Herdr skill/three-plugin setup implemented; verify native runtime/authentication; private workbench remains separate; see [Claude Code setup](claude-code.md) |
| VS Code | Shared settings/46-extension installer implemented for both platforms; verify editor/fonts and Marketplace compatibility on target machines; see [VS Code setup](vscode.md) |
| Herdr and panels | Shared setup implemented; verify native rendering, focus hooks, status metrics and account access; see [Herdr setup](herdr.md) |
| VPN/remote desktop | Select approved vendor Mac clients; Windows clients are not copied |
| .NET/PostgreSQL/Terraform/Google Cloud | Select required versions and official package sources |
| Fonts/keyboard/gestures | Fira Code Nerd Font is optional; confirm Mac preferences before scripting |
| Secrets | Migrate via approved secret stores/authentication; never commit them |

## Validation limits

The configuration installer is tested in disposable homes for both target
platforms. These tests do not establish that packages/apps run on a real Mac.
Full macOS bootstrap and Windows system installation require verification on
their respective machines. Existing system installers are not run in development.
A preview is not an installation result.

CI uses a native Intel macOS runner. The Apple Silicon hosted queue did not
acquire a runner during this session; no Apple Silicon execution is claimed.
Both standard Homebrew prefixes are handled, but Apple Silicon installation
and actual desktop-app behavior still require validation on the target Mac.

References checked 2026-12-18:

- [Homebrew Bundle](https://docs.brew.sh/Brew-Bundle-and-Brewfile)
- [Homebrew command reference](https://docs.brew.sh/Manpage)
- [Apple: default shell](https://support.apple.com/en-lb/guide/terminal/trml113/mac)
