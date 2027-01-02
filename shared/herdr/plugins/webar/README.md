# webar

A read-only Herdr plugin pane showing ongoing and remaining meetings today from
the existing work Outlook connection. The UI is English; meeting titles retain their original language. It refreshes every
minute and marks stale data explicitly when a fetch fails. Cyan highlights meeting
times, green marks ongoing meetings and the empty state, and amber marks errors.
At the top, a bar counts down to the next meeting that has not started:
`18m ████░░`. It is full an hour or more ahead, empties as the meeting nears
and turns amber in the last five minutes. It is hidden during a meeting and
when no meeting is left.
The compact view omits internal headings, counts, update timestamps and help footers. Calendar data and
credentials stay in memory; no calendar snapshots are saved or committed.

The account must match the `account` value in the plugin's user-owned
`settings.json`. That file is outside this repository. Authentication reuses `wsg
token` with the same scope as the previous next-meeting status provider; this
plugin performs only Graph GET requests. It does not send responses, change
events, or initiate a sign-in flow. Set the local timezone to Stockholm on either platform.

Completed, cancelled, declined, all-day and free events are hidden, along with
recurring `🔒 Upptagen` and `🚗 Restid` blocks.
Single-instance blocks remain visible. Pagination is followed for the day with a
bounded request count and timeout. Graph timestamps are requested in UTC and
displayed in system local time, including daylight-saving transitions.

## Install and open

The standard Workstation bootstrap installs and links this plugin on macOS and
Windows. See [Herdr setup](../../../../docs/herdr.md).
Run `herdr plugin config-dir tomeo.webar` to locate the user config
directory. Add `settings.json` there with `{"account":"name@example.com"}` for
the intended existing account. Do not commit this user config.

Set `"inbox_senders": {"Example Person": "person@example.com"}` in
`settings.json` to open the E-mail pane above Meetings. It refreshes every
minute. Its pink bars show ✉️ Inbox and 🚧 In Progress on the first row, with
⬇️ received and ⬆️ sent today on the second row. When archive tracking is
enabled, ✅ occupies the third pink segment on the second row; the middle
Powerline division is aligned on both rows. Received messages are counted
across folders and sent messages in Sent Items. Today's counts start at local
midnight. Each Inbox conversation counts once for the From address on its
latest Inbox message if that address matches a selected sender. The badges
show positive counts and initials, sorted by descending count. Use a terminal font with Powerline
glyphs for the transitions. Initial badges use one terminal row. Kitty
graphics round and pad the pink totals and match the visible gaps between the
totals and sender groups, with a plain-text fallback. The five email counters
use [Tabler outline icons](icons/tabler) in the graphics layer and keep their
Unicode symbols in the text fallback.
Add sender display names to the optional
`inbox_red_senders` array in `settings.json` to use red badges for those senders.
Put sender display names in `inbox_secondary_senders` to show them in a
separate row below the other senders. Each row is sorted independently. The combined dashboard shows one descending
list of independent sender tags that wraps to fit the width.

The optional ✅ archive counter reads owner `Move` records for the configured
mailbox's Archive folder and counts distinct conversations. Set
`inbox_archive_since_utc` to the UTC time when
owner Move auditing was enabled. The provider uses existing Azure CLI sign-in,
PowerShell 7, and ExchangeOnlineManagement with permission to read the audit
log. If PowerShell or its module are kept outside the normal search paths, set
`inbox_archive_powershell` to the executable and `inbox_archive_modules` to
its module directory. The counter refreshes every five minutes and reflects
records received by the audit log. It shows a dash when the count is unavailable.

## Automatic workspace following

The plugin keeps one shared set of panes and moves them to whichever workspace
or tab becomes active. Existing and newly created workspaces
are covered on focus. This avoids starting duplicate fetchers for every tab.
Focus hooks are short-lived and serialized with a platform file lock. A registry
under `HERDR_PLUGIN_STATE_DIR` stores terminal IDs only, scoped to the session.
It contains no calendar content, API payloads or credentials.

Linking the plugin registers the hooks. To open the panel set immediately in an
already-running session, invoke its idempotent action once:

```powershell
herdr plugin action invoke tomeo.webar.ensure
```

The same handler runs on server startup. It adopts restored panels only from the
plugin's own directory and known labels. Restored idle PowerShell or POSIX shell panes resume
the declared provider command with plugin environment restored; shells with any
running child process are left alone. All work terminals and their processes
remain running, and moves never request keyboard focus.

Set `"dashboard": true` in the plugin's `settings.json` to try a single
scrollable webar pane. Use the mouse wheel or focus the pane and use the arrow
keys, Page Up/Down, or Home/End. The sections size to their content and the
existing column width setting still applies. The consolidated PR list omits
the summary counters. In the dashboard, Mail shows distinct conversation
counts for Inbox, In Progress, and Waiting in its title bar. A conversation
can count once in each folder where it has messages. The Today title strip
inside Mail shows received, sent, and archived counts above the sender tags.
An asterisk marks configured
priority senders. PRs, Projects, and Staff
use a shared outer card per section and an inset card per PR, project group,
or person. Each PR has a single-line Powerline header with the repository, number,
and GitHub username, followed by up to two description lines. If the header
is too narrow, the username is shortened first and the PR number is kept.
Full-width Powerline titles share one height and right-align open PRs, total
projects, and separate onboarding and offboarding counts. An exclamation
mark identifies PRs that request your review. Amber reinforces that marker
and the Today label for Staff events. Each Staff card
shows an arrow, On or Off, the date, and a right-aligned segment for calendar
days until or since the event. Project tags share their group's blue or plum
palette. Set `"dashboard": false` and
invoke the `ensure` action to return to the individual panes.

The panels stay in a right column, with E-mail above Meetings when configured. Each panel is only as
tall as its lines need, and panels with more lines than fit share the rest of the
column evenly; when everything fits, Projects takes what is left.
Herdr keeps a split at 10% or more, so a nearly empty panel can end up a row or two
taller than needed. The top panel divides the column, so manual height changes are undone
too. The column is only as
wide as the longest line of any panel needs (plus inner padding and Herdr's pane frame), at least
16 and at most 48 columns or 40% of the tab; longer lines wrap or are cut. Each
panel stores one width and one row count per session in the plugin state directory and
resizes the shared column when its content or terminal size changes, so manual
widening is undone. To keep the width independent of panel content, set
`"fixed_width_columns": 36` in the plugin's `settings.json`. This setting accepts
16–48 columns and still respects the tab-width cap. Remove it to restore
content-based sizing. With existing
complex splits it attaches to the rightmost work pane rather than rebuilding the
layout. Moving out of or into a zoomed tab is deferred, respecting Herdr's zoom
restriction; changing workspace/tab again after unzooming reconciles it.

Manual pane opening is still supported, but repeated manual open commands create
additional panes; automatic focus events do not. Disable the plugin to disable
its focus hooks. It does not create background daemons.

In the combined dashboard, Mail and Projects use the same tag-cloud
renderer. WSG and Vartex each have a title bar with their project count.

## Verify

```powershell
python shared/herdr/plugins/webar/test_today_meetings.py
python shared/herdr/plugins/webar/test_follow.py
python shared/herdr/plugins/webar/test_fit.py
$env:HERDR_PLUGIN_CONFIG_DIR = herdr plugin config-dir tomeo.webar
python shared/herdr/plugins/webar/panel.py --once
```

The tests are offline. `--once` reads the real calendar and prints one snapshot;
its output can contain private meeting titles and must not be committed.

## Site Watch

The second pane lists public target URLs whose latest check shows a problem, or
that have an open/acknowledged incident and no passing latest check. A target
whose latest check passed is hidden even if Arena has not closed its incident
yet. It reads `/api/site-watch/status` through the existing
`wsg arena` session every 120 seconds.
It performs no probes or mutations and disables interactive Arena re-login.

Each site uses one line, such as `520 example.com 2h`, with no scheme, heading or
count. The last part is how long the problem has been known: from the Arena
incident's opening when there is one, otherwise from when the panel first saw
it (kept in memory only; `≥` when it was already there at panel start). Non-root paths are retained; `---` means no HTTP status was received.
Unreachable/content failures are red; degraded/redirect states are amber.
Blocked checks (bot protection or 429, typical for Shopify) are hidden like in
Arena, where they count neither as down nor as an alarm; an open incident on
such a target is still shown. Maintenance and muted targets
are excluded. Healthy targets are hidden. Supplier incidents without target URLs
are outside this URL list. Query strings and fragments are omitted from URLs;
full diagnostics and status payloads are not stored. A failed fetch shows an
explicit warning and marks previously fetched results stale.

The automatic handler stacks this below Meetings. For manual placement, use the
current Meetings pane ID:

```powershell
herdr plugin pane open --plugin tomeo.webar --entrypoint sites --placement split --target-pane MEETINGS_PANE_ID --direction down --no-focus
```

This stacks the two panels within the right-hand column without splitting the
main work pane. To verify the new provider:

```powershell
python shared/herdr/plugins/webar/test_site_watch.py
python shared/herdr/plugins/webar/site_watch.py --once
```

## Vartex Pulse

The third pane, titled Vartex Pulse and below Site Watch, shows the Pulse verdict: `✓ Order flow OK`
when every area is within limits, otherwise one line per area, worst first
(`×` needs attention, `?` status unknown), with Pulse's own short summary
wrapped beneath.
Order-channel warnings name each affected instance and show Pulse's own reason
instead of only an aggregate count. Missing or stale observations remain unknown.

For the process check areas (E37 to Garp, Garp to Ongoing,
Ongoing to Garp) it instead names each failing job (its Windows service or scheduled task name) and how long it has
failed, time first in white on red, such as `13m Ongoing_Hästveda`, from `/api/sync-apps`. Pulse keeps
no history, so the panel remembers when it first saw each failure in
`pulse-since.json` in its state folder; a failed scheduled task counts from its
last run. Third-party advisories get no heading: each affected service
is one grey line led by its status, cut to three capitals in white on red,
such as `DEG Cloudflare`. It is the same verdict as Pulse's fullscreen
board: general flow stops only. Pulse's per-order matching exceptions are not
shown.

It reads `https://pulse.vartex.se/api/summary` every 120 seconds with the
existing `wsg arena token` as a bearer token; Pulse checks the token with Arena
and applies its normal address rules. Interactive re-login is disabled. Nothing
is stored. A failed fetch shows a warning and marks the last result stale.

```powershell
python shared/herdr/plugins/webar/test_pulse.py
python shared/herdr/plugins/webar/pulse.py --once
```

Panes from earlier versions labelled `Pulse` are adopted and renamed to
`Vartex Pulse`; other custom labels are left alone.

## Open PRs

The PRs pane below Vartex Pulse shows a blue summary with 🔀 for open pull
requests and 👀 for direct review requests for the signed-in GitHub user.
Drafts are excluded. Each pull request in the `Vartex-AB` and
`Wesports-Scandinavia-AB` organizations gets a repository and number badge,
an author badge and as much of the title as fits. Short names are listed in `REPO_SHORT`
and `AUTHOR_SHORT` in `pulls.py`; others fall back to the repository without its
`wesports-` prefix and the first five characters of the author.
Direct review requests appear first. Within each group, PRs are ordered by
repository and then oldest first. With none open it shows
`✓ No open PRs`.

It asks GitHub's search API for the open PRs of both organizations through the existing
`gh` sign-in every 300 seconds, with prompts disabled. Nothing is stored. A failed fetch shows a warning and marks the last
counts stale.

```powershell
python shared/herdr/plugins/webar/test_pulls.py
python shared/herdr/plugins/webar/pulls.py --once
```

## Active projects

The fifth pane, titled Projects and below PRs, lists Tommy's projects from
`~/.codex/PROJECTS.md`, next to the global TODO, grouped under its
`## Category` headings:

```markdown
## WSG
- wesports-data
- 🔥 Merx

## VTX
- Vartex Service
```

Tommy adds and removes projects himself, or asks an agent to. `- 🔥 name` marks
a priority project, shown first in its group as `🔥 Merx`; the rest follow by
name behind a folder in grey, as `📁 Peddle`. Set `"categories"` in the plugin's `settings.json` to read another file.

Without that file the pane falls back to the bracketed tags of the open items
(`- [ ] TODO-… - [Project] title`) under `## Today` and `## Pågår` in
`~/.codex/TODO.md`, one line per tag.

The files are checked every 30 seconds and reread only when one has changed. Set
`"todo"` in the plugin's `settings.json` to read another file. The private TODO
is never read; nothing is written or stored.

```powershell
python shared/herdr/plugins/webar/test_projects.py
python shared/herdr/plugins/webar/projects.py --once
```

## On/Offboarding

The sixth pane, titled On/Offboarding and at the bottom, lists the people Tommy
is onboarding or offboarding from `~/.codex/ONOFFBOARDING.md`, next to the
global TODO. Each open item is one line in that file:

```markdown
- [ ] on 2027-02-08 Anna Exempel [Company] TODO-ID
- [ ] off ? Bo Exempel [Company] waiting for confirmation
```

`on` is someone starting and `off` someone leaving; the date is the first or
last day, or `?` when it is not known. The pane shows direction, date and name
only, such as `on  27-02-08 Anna Exempel`, dated items first by date. The year
is left out for dates in the current year. Check an item off with `[x]` when
everything is done; status and details stay in TODO.md.

The file is checked every 30 seconds and reread only when it has changed. Set
`"boarding"` in the plugin's `settings.json` to read another file. Nothing is
written or stored.

```powershell
python shared/herdr/plugins/webar/test_boarding.py
python shared/herdr/plugins/webar/boarding.py --once
```
