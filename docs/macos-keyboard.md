# macOS: Caps Lock as Control

`bash bootstrap.sh` maps Caps Lock to left Control using Apple's
[hidutil](https://developer.apple.com/library/archive/technotes/tn2450/_index.html).
No additional keyboard app or administrator privileges are required.

With Python 3.10+ already installed, manage this independently:

```bash
python3 macos/keyboard.py plan
python3 macos/keyboard.py apply
python3 macos/keyboard.py doctor
python3 macos/keyboard.py restore
```

Run as the signed-in Mac user, without sudo. Preview writes nothing. Apply saves
the previous Caps Lock mapping once, preserves other active keyboard hidutil
UserKeyMapping entries and verifies the new mapping by reading it back. Repeat
apply reuses the original backup. Modified managed files receive unique backups.
Unknown existing files and symlinked targets are refused.

Read/write operations select keyboard services using PrimaryUsagePage 1 and
PrimaryUsage 6. Both legacy single-value output and the newer
`RegistryID / Key / Value` service table are supported, including `(null)` rows
and multiline mapping arrays. Different existing per-keyboard mappings are
preserved by stopping before any write. After setup owns the mapping, a newly
connected keyboard missing only our Caps mapping can be reconciled automatically.

hidutil mappings are temporary. A user LaunchAgent reapplies at login and every
30 seconds to recover after keyboard reconnection or sleep. This applies to
keyboard services in the logged-in session, not the FileVault unlock screen or
pre-login keyboard. Reconnection recovery can take up to 30 seconds. Per-device
Modifier Keys preferences are separate and are not edited. Avoid competing
keyboard remappers: this agent continually enforces the Caps Lock mapping.

Managed files:

- `~/Library/LaunchAgents/dev.tomeo.workstation.caps-control.plist`
- `~/Library/Application Support/Workstation/caps-control.py`
- `~/Library/Application Support/Workstation/caps-control-state.json`
- Errors: `~/Library/Logs/dev.tomeo.workstation.caps-control.log`

The agent finds Python through standard Apple Silicon and Intel Homebrew paths.
If setup fails, `Keyboard configuration failed:` includes the native command,
exit code and its standard output/error. The main setup log retains these details;
report those lines when troubleshooting, rather than only the Python invocation.
Restore unloads it, restores the original Caps mapping if our mapping is still
active, preserves newer external Caps changes and unrelated mappings, and
archives the state beside the helper. It removes only the owned helper and agent.

Tests use temporary homes and a fake native adapter. A macOS-only test checks
native OpenStep plist conversion without changing keyboard settings. CI never
applies mappings to its host. Actual Caps/Control behavior, login/restart and
external keyboard reconnection must still be verified on the target Mac.
