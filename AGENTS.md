# Working on Workstation

- Keep code, comments, documentation and commit messages in English.
- This repository is public. Never add credentials, private instructions,
  correspondence, sessions or machine-specific identity.
- Private agent configuration and workflows belong in tomeo/workbench.
- Root entry points preview by default. Configuration apply must preserve
  unrelated user content, back up changes and be safe to repeat.
- Keep Windows scripts under windows; keep portable configuration under shared.
- legacy/2014 is historical reference only and must never be sourced or executed.
- Do not run installation against the current user's home while developing.
- Run python -B -m unittest discover -s tests -v and git diff --check.
- Validate shell syntax and PowerShell parsing. macOS runtime validation must
  be reported separately from checks performed on Windows or Linux.
