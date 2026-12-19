# mRemoteNXT setup and trial

Tommy selected mRemoteNXT on 2026-12-18 after requesting one application with
an mRemoteNG-like tree, panels and protocol tabs, and rejecting Royal TSX.
The Windows mRemoteNG package remains unchanged. The Mac entry now selects
`tomeo/workstation/mremotenxt` in the optional apps group.

## Installation source

Workstation also acts as a small Homebrew tap, using its `Casks/` directory.
The catalog declares the explicit HTTPS URL `https://github.com/tomeo/workstation.git`
because this repository does not use Homebrew's default repository naming.
This public tap can be cloned without an account or SSH key. No extra account,
credential helper or machine authentication policy is created or changed.
The Brewfile trusts only the selected cask definition via `trusted: true`.
It does not grant whole-tap trust or bypass macOS code-signing/quarantine checks.

The authored cask pins upstream `0.10.0-beta` and its official GitHub DMG:

```text
SHA256 998bd8a71e9c3b94afb6d4f79fe5011234b12cd874a3858b370e2ed9c48a309b
Size   27240402 bytes
```

The asset was downloaded to transient workstation storage and its hash matched
the GitHub release API digest and the independently computed file hash. Only
metadata and the executable header were read; the app was not run or installed.

Actual release-artifact inspection resolved the conflicting website/development
documentation for this version:

- Bundle ID: `ro.cremenescu.mRemoteNXT`.
- Bundle version: `0.10.0` / build `123`.
- `LSMinimumSystemVersion`: `14.0`.
- Main executable: ARM64 Mach-O, minimum OS `14.0.0` in `LC_BUILD_VERSION`.
- The cask therefore requires Apple Silicon and macOS Sonoma 14 or newer.

The cask retains normal Homebrew quarantine/Gatekeeper behavior. It has no
privileged install hooks, security bypasses, launch commands, config import or
cleanup of user files. It does not select a new upstream version through a
`latest` URL. The application's own update behavior is not reconfigured.

## Use on the target Mac

```bash
bash bootstrap.sh --apps                 # Preview only
bash bootstrap.sh --apply --apps         # Install the selected app group
```

This installs the whole existing optional apps group, including the two mas
apps. To install only this reviewed cask on a Mac with Homebrew installed:

```bash
brew tap tomeo/workstation https://github.com/tomeo/workstation.git
brew install --cask tomeo/workstation/mremotenxt
```

The existing profile on Windows is not moved. On the Mac, use a separate private
copy of `confCons.xml` for the first trial; keep the original and credentials
outside this public repository. Opening/importing the file and testing actual
SSH/RDP/VNC connections remain target-machine work. The app is beta, and schema,
authentication, gateway, clipboard and protocol parity must be verified before
depending on it. Do not disable system security checks to make it run.

## Verification

CI checks the catalog and custom-tap rendering, Ruby syntax and Homebrew loading
of this cask. `python tools/check_mremotenxt_artifact.py` on macOS downloads the
pinned DMG, verifies SHA256, mounts it read-only, checks bundle metadata and ARM64
architecture, validates the application code signature, and detaches the image.
It does not install/launch the app, acquire App Store apps or read connection data.
Passing these checks does not establish a successful user session or target-Mac
compatibility. The available native CI lane is Intel; no ARM64 execution is claimed.

Sources:

- [Official release](https://github.com/cremenescu/mRemoteNXT/releases/tag/v0.10.0-beta)
- [Versioned README and limitations](https://github.com/cremenescu/mRemoteNXT/blob/v0.10.0-beta/README.md)
- [Cask cookbook](https://docs.brew.sh/Cask-Cookbook)
- [Custom tap URLs](https://docs.brew.sh/Taps)
