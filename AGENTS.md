# Working on Workstation

- Keep code, comments, documentation and commit messages in English.
- Publish completed, verified changes directly to main; pull requests are not
  required for this repository (Tommy, 2026-12-18).
- This repository is public. Never add credentials, private instructions,
  correspondence, sessions or machine-specific identity.
- Private agent configuration and workflows belong in tomeo/workbench.
- Bootstrap entry points always install everything immediately and take no
  options (Tommy, 2026-12-24). The public Mac install.sh also handles Homebrew and a safe
  HTTPS checkout/update. Preserve
  unrelated user content, back up configuration changes and be safe to repeat.
- Keep reruns incremental: check Homebrew groups with --no-upgrade, reuse matching
  VS Code dependencies, and use setup.py's managed-file baselines to distinguish
  repository updates from local edits. Test repeats, new entries and failed-run recovery.
- Preserve original command failures in macOS logs and repeat their output in the
  final error summary. Avoid hiding package errors behind generic parent failures.
- CI must exercise bootstraps only with fake installers in disposable homes.
- Keep setup independent of external work-environment repositories.
- Public clone instructions and reviewed public installation sources use HTTPS. Private/publishing Git operations retain SSH or existing gh authentication.
- Keep Windows scripts under windows; keep portable configuration under shared.
- Program choices belong in catalog/programs.json. Editor extensions belong in
  catalog/vscode-extensions.json. Never hand-edit generated package lists;
  run python tools/render_catalog.py and verify it with --check.
- Shared CLI installation belongs in shared/cli_tools.py. Keep Python tools
  isolated, preserve existing commands and use GitHub CLI authentication for
  private source archives. Missing repository access must warn with sign-in and
  rerun instructions while allowing the remaining installation to continue.
- Claude Code integration choices belong in catalog/claude-code.json; shared
  installation logic belongs in shared/claude_code.py.
- Portable user settings belong in shared/codex/config.toml and
  shared/claude/settings.json. Apply them through shared/agent_config.py;
  preserve local overrides and never copy live configuration into this public repo.
- Both bootstraps always install private Workbench last (Tommy, 2026-12-23); its
  pinned revision belongs in catalog/workbench.json. Fetch it over HTTPS with GitHub
  CLI sign-in; missing access warns and lets setup finish. Never copy private
  source content here or execute an upstream installer during preview.
- Installer mechanics belong in windows/templates or platform bootstrap scripts,
  separate from desired software and platform package names.
- legacy/2014 is historical reference only and must never be sourced or executed.
- Do not run installation against the current user's home while developing.
- Run python3 tools/check.py: it installs shared/herdr/requirements.txt into
  .venv and runs the unit tests, catalog check and git diff --check as CI does.
  Do not run the tests with the system Python; it lacks psutil and tomlkit.
- Validate shell syntax and PowerShell parsing. macOS runtime validation must
  be reported separately from checks performed on Windows or Linux.

- Herdr configuration, webar and active status providers belong in shared/herdr.
  Both bootstraps apply shared/herdr_setup.py. Preserve local plugin settings and
  disabled state; never install the historical Grit provider or migrate sessions.
