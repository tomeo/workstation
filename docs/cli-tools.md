# Additional command-line tools

The normal Mac and Windows bootstraps run `shared/cli_tools.py` after the other
configuration steps. Desired tools and sources are in `catalog/programs.json`.

| Tool | Command | Source |
| --- | --- | --- |
| Codex CLI | `codex` | npm `@openai/codex@latest` |
| pnpm 9 | `pnpm` | npm `pnpm@9` |
| wsg-cli | `wsg` | Public `Wesports-Scandinavia-AB/wsg-cli` repository |
| wa-cli | `wa` | Private `tomeo/wa-cli` repository |
| fb-cli | `fb` | Private `tomeo/fb-cli` repository |

Existing Codex installations are retained. The pnpm command is checked for major
version 9; setup installs that major if missing or another major is selected,
then verifies the command on PATH. It does not update an existing pnpm 9 patch.
These managed npm selections are installed separately from Homebrew Bundle so
the version selector is not mistaken for an uninstalled package on every run.

Python CLIs use the selected Python 3.12 interpreter, with separate environments
under `~/.local/share/workstation/python-tools/<package>`. This keeps pip out of
Homebrew's externally managed Python. Launchers in `~/bin` expose the commands;
Windows setup adds that directory to the current and persistent user PATH.
Mac shell configuration already includes it. Open a new terminal after setup.

The public source is installed from its GitHub main-branch archive. Private
sources are downloaded to temporary archives using the existing GitHub CLI
authentication (`gh api`), without SSH keys, HTTPS credential dialogs or tokens
in URLs. Access is checked before creating a private tool's environment. A failed
check or archive download warns and skips that tool while the rest continues.
The summary lists skipped tools and asks for `gh auth login`, repository access
and another run of the same installer. Setup does not sign in automatically.

Completed environments and existing external commands are reused. An interrupted
owned environment can be repaired on the next run. Ownership markers protect
unrelated directories, and linked paths are refused. Changed owned launchers get
backups. Sessions, credentials and Chrome profiles are not migrated or accessed.
The WhatsApp and Messenger tools use the Chrome application selected elsewhere
in the catalog; account sign-in remains a separate user action.

Tests use fake installers and disposable homes, including no-access warnings,
retry after gaining access, interrupted installs, major selection, launchers and
preservation. No real CLI installation, browser session or account sign-in is run
against the developer or CI user's profile.
