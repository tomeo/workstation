# macOS: Cmd+< cycles app windows

`bash bootstrap.sh` sets Cmd+< as macOS's own "Move focus to next window"
shortcut. It moves between the open windows of the frontmost app. Shift+Cmd+<
cycles backwards. No extra app or administrator access is used.

With Python 3.10+ already installed, manage this independently:

```bash
python3 macos/window_shortcut.py plan
python3 macos/window_shortcut.py apply
python3 macos/window_shortcut.py doctor
python3 macos/window_shortcut.py restore
```

Run as the signed-in Mac user, without sudo. Preview writes nothing. Apply
changes only symbolic hotkey 27 in `com.apple.symbolichotkeys`, keeps every
other keyboard shortcut and verifies the result by reading it back. It saves the
previous shortcut once in
`~/Library/Application Support/Workstation/window-shortcut-state.json`.
Repeat apply is a no-op. If the shortcut is changed in System Settings after
setup, apply keeps that local choice and prints a warning; `apply --force` sets
Cmd+< again. Restore brings back the saved shortcut, or macOS's default when
none was set, unless the shortcut was changed after setup.

The shortcut uses virtual key code 50 with the `<` character. On ISO keyboards,
such as Swedish Apple keyboards, that is the `<` key left of Z. A non-Apple
keyboard that macOS has identified as ANSI may report that key differently;
run Keyboard Setup Assistant if Cmd+< does nothing there.

Apply activates the change in the current session with macOS's
`activateSettings -u`. If that is not possible, setup warns and the shortcut
takes effect after logging out and in. Tests use temporary homes and a fake
native adapter; CI never changes its host's shortcuts. Actual Cmd+< behavior
must be verified on the target Mac.
