# Working on Workstation

- Keep code, comments, documentation and commit messages in English.
- Publish completed, verified changes directly to main; pull requests are not
  required for this repository (Tommy, 2026-12-18).
- This repository is public. Never add credentials, private instructions,
  correspondence, sessions or machine-specific identity.
- Private agent configuration and workflows belong in tomeo/workbench.
- Root entry points preview by default. Configuration apply must preserve
  unrelated user content, back up changes and be safe to repeat.
- Run the complete workstation setup, then ws-dev-env on both platforms.
  Keep all native program definitions; do not filter overlaps or add a selection
  flag for ws-dev-env (Tommy, 2026-12-19). Private Workbench remains separate.
- Keep Windows scripts under windows; keep portable configuration under shared.
- Program choices belong in catalog/programs.json. Editor extensions belong in
  catalog/vscode-extensions.json. Never hand-edit generated package lists;
  run python tools/render_catalog.py and verify it with --check.
- Claude Code integration choices belong in catalog/claude-code.json; shared
  installation logic belongs in shared/claude_code.py.
- Shared/private setup revisions belong in catalog/layers.json. Never copy private
  source content here or execute an upstream installer during preview.
- Installer mechanics belong in windows/templates or platform bootstrap scripts,
  separate from desired software and platform package names.
- legacy/2014 is historical reference only and must never be sourced or executed.
- Do not run installation against the current user's home while developing.
- Run python -B -m unittest discover -s tests -v and git diff --check.
- Validate shell syntax and PowerShell parsing. macOS runtime validation must
  be reported separately from checks performed on Windows or Linux.
