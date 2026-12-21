# Shared Claude Code user integrations

User settings such as the default model are versioned separately in
[agent settings](agent-settings.md), together with Codex `config.toml`.

Both platforms consume `catalog/claude-code.json` through
`shared/claude_code.py`. This replaces the three Windows-only implementations.
Windows retains their compatibility entry points and full setup sequence.
Mac runs this setup after its development packages on every normal bootstrap.

Selected integrations:

| Component | User configuration |
| --- | --- |
| MCP | `chrome-devtools`, running `chrome-devtools-mcp@latest` through npx |
| Skill | `herdr` from `herdrdev/herdr`, copied for Claude Code only |
| Plugins | `pyright-lsp`, `typescript-lsp`, `microsoft-docs` from `claude-plugins-official` |

These are the existing Windows choices, shared without adding new integrations.
Private instructions, private skills, credentials, permissions, hooks and account
sign-in remain separate in the private workbench/account setup. Nothing in that
repository is read or copied by this installer. Herdr application configuration
is installed by the separate [Herdr setup](herdr.md) step, independently of its agent skill.

## Commands

From the repository root, with Python 3.10+ (use `python3` on Mac):

```bash
python shared/claude_code.py plan
python shared/claude_code.py apply
python shared/claude_code.py doctor
python shared/claude_code.py apply --component skills --update-skills
python shared/claude_code.py remove --component mcp
```

`--component mcp`, `--component skills` and `--component plugins` can restrict
the operation. Without a component, all three are selected. Plan is the default,
requires no installed Claude/npx and writes nothing. It describes the intended
selection rather than inspecting the current machine. Apply needs Git and npx;
MCP/plugins need the Claude CLI, and plugins require `pyright-langserver` and
`typescript-language-server`. Regular platform development packages provide them.
Chrome is required when the MCP server is used; The normal Mac bootstrap installs it.

Only the default `~/.claude` configuration is supported. A custom
`CLAUDE_CONFIG_DIR` is rejected before changes, since the skills tool's target
must also be verified before supporting another config root.

## Preservation and verification

- CLI operations use explicit user scope. Existing matching MCP registrations,
  installed skills and user-scoped plugins are retained. Apply does not refresh
  existing skills/plugins; skill refresh requires `--update-skills`.
- A conflicting MCP registration or a marketplace name pointing at another
  repository stops before mutation. The old Windows direct-npx registration is
  accepted and preserved. New Windows registrations use `cmd /c npx`; Mac uses
  `npx`. Both preserve the `chrome-devtools` name and use its isolated browser
  profile, without a browser URL or signed-in Chrome profile argument.
- The official marketplace accepts Claude's `github` source with a `repo` field
  and its `git` source with a clone `url` field when both identify the same
  reviewed GitHub repository. HTTPS installation is reported as `git`/`url` by
  the CLI; it must not be mistaken for an unknown repository during readback.
  Existing matching marketplaces are reused without removing their plugins.
- Disabled plugins remain disabled. Doctor reports them, missing dependencies,
  missing items and scope drift. Project/local/synced plugins do not substitute
  for the selected user installations and are never removed by this setup.
- The helper inspects user MCP JSON and structured plugin CLI listings. It
  avoids `mcp get/list`, which can start servers and perform health checks.
  Mutations are checked by reading configuration/listings back. Unknown formats,
  malformed JSON and linked configuration paths stop setup.
- The selected public GitHub sources use HTTPS, so a fresh machine needs no SSH
  key for installation. Child processes map legacy SSH URLs only for the three
  reviewed public integration repositories to HTTPS. Existing Git configuration
  entries are preserved; global Git settings and private remotes are not changed.


The MCP npm package and skills CLI track `latest`, preserving the existing
Windows update policy; upstream skill/plugin content is not pinned by this repo.
Explicit skill refresh fetches the source's current version. This is shared
configuration, not a byte-for-byte reproducible third-party environment.

## Backups and removal

Before a nonempty change plan, local snapshots are saved under
`~/.claude/workstation-backups/<id>`. A manifest records original existence and
relative paths. Existing Claude JSON/settings/plugin metadata and selected skill
content/skill lock state are copied, including canonical skill content when
present. These backups can contain private account/configuration information;
keep them local and out of Git. Repeated apply with no changes creates no backup.

`remove` operates only on the catalog's selected user MCP/skill/plugin names.
Windows `-Remove` wrappers remain available, and the skills wrapper retains
`-Update`. Removal never removes the marketplace or unrelated integrations.
To recover local skill edits or an earlier setting, stop active Claude sessions,
review the snapshot and merge only the intended entries back. Replacing an
entire metadata file can overwrite later changes; plugin caches/accounts are not
fully snapshotted. This is not a transactional rollback system.

On CLI failure, earlier successful changes and the snapshot remain. Inspect
current state before retrying; normal apply skips completed work. CLI commands
have a 180-second timeout. Progress names the full operation and plugin, shows
its position in the change plan, and reports every 15 seconds while waiting.
Failures include the command, exit code and its last 40 output lines in the local
terminal/setup log. These diagnostics may contain private paths; keep the logs
local and out of Git. New sessions load installed integrations.

## Validation and sources

Tests use disposable homes and a fake native adapter to check scopes, platform
commands, preservation, conflicts, backups, repeat runs, explicit updates,
removal, disabled plugins, CLI failures and readback. Bootstrap fixtures verify
the complete default Mac setup. CI parses the Windows compatibility wrappers. No real
user profile, plugin marketplace install, skill download or browser MCP is run
during development/CI. Real authentication, plugin/LSP behavior and browser/Herdr
integration still need a trial on the target machines.

Verified 2026-12-18 against the installed CLI's help/JSON listing shape and:

- [Claude MCP scopes and commands](https://code.claude.com/docs/en/mcp).
- [Claude plugin CLI](https://code.claude.com/docs/en/plugins/cli-reference).
- [Official marketplace catalog](https://github.com/anthropics/claude-plugins-official/blob/main/.claude-plugin/marketplace.json).
- [Skills CLI commands and copy mode](https://github.com/vercel-labs/skills/blob/main/docs/commands.md).
