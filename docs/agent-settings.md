# Codex and Claude Code settings

Both bootstraps merge these versioned user defaults after installing the CLI tools:

| Source | Destination | Selected defaults |
| --- | --- | --- |
| [Codex](../shared/codex/config.toml) | `~/.codex/config.toml` | `gpt-6.1-sol`, medium reasoning, workspace-write with outbound network access |
| [Claude Code](../shared/claude/settings.json) | `~/.claude/settings.json` | `opus[1m]`, latest update channel |

These are portable model/update preferences selected from the existing setup on
2026-12-21. Model availability depends on the signed-in account. Codex uses
`sandbox_mode = "workspace-write"` and `sandbox_workspace_write.network_access = true`
so sandboxed workspace commands can access the network. Authentication, private
instructions, machine paths, hooks and trust decisions are not copied.
[Claude integrations](claude-code.md) remain a separate setup step.

## Preview, apply and check

With Python 3.11+ (`python3` on Mac; bootstraps use their installed Python 3.12):

```bash
python shared/agent_config.py plan
python shared/agent_config.py apply
python shared/agent_config.py doctor
```

Plan writes nothing. Development and CI use `--home <disposable-directory>`;
never test apply against the real user profile. Custom `CODEX_HOME` and
`CLAUDE_CONFIG_DIR` are rejected before writes rather than targeting the wrong
configuration. Restart the agents after applying settings.

## Permission-system compatibility

Workstation uses `sandbox_mode` and `sandbox_workspace_write`. These are the
established sandbox settings; the alternative `default_permissions` / `permissions`
profiles are currently beta. Do not mix the two systems.

When a user configuration selects only the built-in `default_permissions = ":workspace"`,
setup retires that assignment as comments and installs the sandbox defaults.
The original file is backed up before replacement. Existing legacy sandbox and
network overrides still take precedence. Preview and doctor report the migration
without writing; a repeated apply makes no further changes.

Custom permission definitions, named config profiles using permission profiles,
and any selector other than `:workspace` stop the entire agent settings apply
before writes. Those configurations need manual migration so setup cannot silently
discard restrictions or replace a deliberate policy. An edited managed Codex block
also blocks profile migration. Setup changes only the selected home configuration;
managed requirements and other configuration layers remain authoritative.

See [Codex permission profiles](https://developers.openai.com/codex/permissions/)
for the compatibility rules. A loaded `sandbox_mode` selects the older sandbox
system in ordinary configurations; managed permission-profile allowlists are an
exception. Policy enforcement is separate from this file migration.

## Preservation and updates

- Existing settings take precedence. Missing defaults are added without changing
  unrelated keys, integrations, disabled plugins or account information.
- Codex defaults live in a marked block at the start of the actual `config.toml`.
  The rest of the TOML, including comments and tables, stays intact. If that block
  is edited locally, apply preserves it and doctor reports drift. Review the block
  manually before replacing it. Existing keys outside the block are always kept.
- Claude settings are merged by top-level key. A setting still matching its last
  installed value follows repository updates; a changed local value is preserved
  and doctor reports drift. JSON formatting changes only when values change.
- Sources accept string, boolean and integer defaults, plus Codex tables.
  Codex tables are emitted as inline tables to preserve the scope of subsequent
  user keys. An existing user table takes precedence as a whole, including when
  it omits a default field; setup never replaces its other options. For example,
  an existing `sandbox_workspace_write` table is kept, including an explicit
  `network_access = false`. On that installation, add the network setting to the
  existing table manually if wanted. Removed Claude defaults are
  relinquished without deleting the user's value; removed unedited Codex defaults
  disappear from the managed block.
- Baselines live in `~/.config/workstation/agent-config.json`. Repeated apply is a
  no-op. A matching Codex block is adopted if a previous run stopped before saving
  the baseline; an unknown edited block is preserved for review.
- Both files and the baseline are checked before changes. Malformed files,
  duplicate JSON keys, directories and linked paths stop configuration setup.
  Existing files get unique `.workstation-backup-<id>` siblings. Writes use atomic
  replacement and readback. This is not a transaction across files: after a disk
  failure, inspect the current files and rerun.

Backups can contain private configuration. Keep them local. To undo a change,
review the printed backups and restore only the intended settings; preserve later
edits. This public repository contains only the reviewed defaults, never snapshots
of real user configuration.

## Sources and validation

Configuration locations and selected setting names were checked on 2026-12-21:

- [Codex configuration](https://developers.openai.com/codex/config-basic/).
- [Codex network setting reference](https://developers.openai.com/codex/config-reference/).
- [Claude Code settings](https://code.claude.com/docs/en/settings).
- [Claude Code setting reference](https://code.claude.com/docs/en/settings-reference).
- [Claude model aliases](https://code.claude.com/docs/en/model-config).

Disposable-home tests cover previews, repeated apply, repository updates, local
overrides, unrelated integrations, backups, invalid input, interrupted runs and
permission-selector migration, including refusal to change custom restrictions.
Bootstrap fixtures use fake installers. Actual model access and agent behavior
still require validation on the target machine.
