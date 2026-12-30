"""Read-only mailbox totals, daily activity and selected sender counts."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.parse

import fit
from panel import (GRAPH, ColoredLine, FetchError, clean, configured_account, day_bounds, draw,
                   read_json, styled_line)

REFRESH_SECONDS = 60
SENDER_BADGE_COLOR = "1;37;48;5;240"
SUMMARY_COLOR = "1;38;2;255;255;255;48;2;184;23;89"
BADGE_GAP = "  "


def inbox_senders():
    directory = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    if not directory:
        return {}
    try:
        settings = json.loads((Path(directory) / "settings.json").read_text(encoding="utf-8"))
        senders = settings.get("inbox_senders", {})
        return {clean(name): address.strip().casefold() for name, address in senders.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def query(path, options, token, deadline):
    return read_json(GRAPH + path + "?" + urllib.parse.urlencode(options), token, deadline)


def messages(path, filters, fields, token, deadline):
    url = GRAPH + path + "?" + urllib.parse.urlencode({
        "$select": fields, "$filter": filters, "$top": 200,
    })
    for _ in range(25):
        page = read_json(url, token, deadline)
        yield from page["value"]
        url = page.get("@odata.nextLink")
        if not url:
            return
    raise FetchError("Mailbox count incomplete")


def mailbox_counts(now, token, deadline):
    inbox = query("/me/mailFolders/inbox", {"$select": "totalItemCount"}, token, deadline)
    folders = query("/me/mailFolders", {
        "$filter": "displayName eq 'In Progress'", "$select": "totalItemCount", "$top": 2,
    }, token, deadline)
    progress = folders["value"]
    in_progress = progress[0]["totalItemCount"] if len(progress) == 1 and not folders.get("@odata.nextLink") else None
    sent_folder = query("/me/mailFolders/sentitems", {"$select": "id"}, token, deadline)
    start, end = [bound.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                  for bound in day_bounds(now)]
    sent_id = sent_folder["id"].replace("'", "''")
    # Exchange gives outgoing copies a received timestamp too.
    received_filter = (f"receivedDateTime ge {start} and receivedDateTime lt {end}"
                       f" and isDraft eq false and parentFolderId ne '{sent_id}'")
    sent_filter = f"sentDateTime ge {start} and sentDateTime lt {end} and isDraft eq false"
    received = sum(1 for _ in messages("/me/messages", received_filter, "id", token, deadline))
    sent = sum(1 for _ in messages("/me/mailFolders/sentitems/messages", sent_filter, "id", token, deadline))
    return inbox["totalItemCount"], in_progress, received, sent


def fetch_inbox(senders, now):
    deadline = time.monotonic() + 20
    try:
        credentials = subprocess.run(
            [shutil.which("wsg") or "wsg", "graph", "token", "--scopes", "Mail.ReadWrite"],
            capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL,
        )
        token = credentials.stdout.strip()
        if credentials.returncode or not token:
            raise FetchError("Inbox sign-in required")
        profile = read_json(GRAPH + "/me?$select=mail,userPrincipalName", token, deadline)
        if configured_account() not in {str(profile.get(key) or "").lower()
                                        for key in ("mail", "userPrincipalName")}:
            raise FetchError("Wrong inbox account")
        summary = mailbox_counts(now, token, deadline)
        counts = dict.fromkeys(senders.values(), 0)
        filters = ["from/emailAddress/address eq '" + address.replace("'", "''") + "'"
                   for address in counts]
        if filters:
            for message in messages("/me/mailFolders/inbox/messages", " or ".join(filters), "from", token, deadline):
                address = (message.get("from") or {}).get("emailAddress", {}).get("address", "").casefold()
                if address in counts:
                    counts[address] += 1
        return summary, {name: counts[address] for name, address in senders.items()}
    except FetchError:
        raise
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
        raise FetchError("Inbox unavailable") from None


class SummaryRow(str):
    """A continuous bar with evenly spaced counts and plain text for the fitter."""

    def __new__(cls, labels, badge_width):
        cells = []
        for label in labels:
            padding = badge_width - fit.cells(label)
            left = padding // 2
            cells.append(" " * left + label + " " * (padding - left))
        return super().__new__(cls, BADGE_GAP.join(cells))


def render_line(line, index, width):
    if isinstance(line, SummaryRow):
        return f"\033[{SUMMARY_COLOR}m{line}\033[0m"
    return styled_line(line, index, width)


def lines_for(summary, counts, error, width):
    lines = []
    if summary is not None:
        inbox, in_progress, received, sent = summary
        progress = in_progress if in_progress is not None else "—"
        labels = (f"✉️ {inbox}", f"🚧 {progress}", f"⬇️ {received}", f"⬆️ {sent}")
        cell_width = max(map(fit.cells, labels)) + 2
        per_row = 2 if 2 * cell_width + len(BADGE_GAP) <= width else 1
        for pair in (labels[:2], labels[2:]):
            if lines:
                lines.append("")
            lines.extend(SummaryRow(pair[i:i + per_row], cell_width)
                         for i in range(0, len(pair), per_row))
        if error or any(count > 0 for count in (counts or {}).values()):
            lines.append("")
    if error:
        lines.append("! Inbox stale" if counts is not None else "! " + error)
    for name, count in (counts or {}).items():
        if count > 0:
            badge = str(count)
            lines.append(ColoredLine(f"{badge} {name}", "0", badge, SENDER_BADGE_COLOR))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print a single snapshot")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    summary, counts, error, next_refresh = None, None, None, 0
    fitter = fit.Fitter("email")
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        while True:
            if time.monotonic() >= next_refresh:
                senders = inbox_senders()
                try:
                    summary, counts = fetch_inbox(senders, datetime.now().astimezone())
                    error = None
                except FetchError as failure:
                    error = str(failure)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            lines = lines_for(summary, counts, error, shutil.get_terminal_size().columns)
            if args.once:
                print("\n".join(lines))
                return 1 if error else 0
            draw(lines, render_line)
            # Leave room for the shared renderer's bottom margin.
            fitter.update(lines_for(summary, counts, error, fit.UNWRAPPED), lines,
                          minimum_top_rows=len(lines) + 1)
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        if not args.once:
            sys.stdout.write("\033[?25h\033[?1049l")
            sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
