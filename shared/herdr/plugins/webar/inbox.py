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
from archive import ArchiveCounter
from badges import StyledRow, badge_color, padded_background, render_line, transition
from panel import (GRAPH, FetchError, clean, configured_account, day_bounds, draw,
                   read_json)

REFRESH_SECONDS = 60
SUMMARY_PINK = "184;23;89"
SUMMARY_DARK_PINK = "148;24;73"
ARCHIVE_PINK = "112;17;61"
SENDER_GRAY = "88;88;88"
SENDER_RED = "180;30;36"
ROUND_CAPS = ("\ue0b6", "\ue0b4")
FIRST_IMAGE_ID = 31


def inbox_settings():
    directory = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    if not directory:
        return {}
    try:
        settings = json.loads((Path(directory) / "settings.json").read_text(encoding="utf-8"))
        return settings if isinstance(settings, dict) else {}
    except (OSError, ValueError):
        return {}


def inbox_senders(settings=None):
    if settings is None:
        settings = inbox_settings()
    senders = settings.get("inbox_senders", {})
    if not isinstance(senders, dict):
        return {}
    return {clean(name): address.strip().casefold() for name, address in senders.items()
            if clean(name) and isinstance(address, str) and address.strip()}


def sender_selection(settings, key):
    names = settings.get(key, [])
    return {clean(name) for name in names if isinstance(name, str)} if isinstance(names, list) else set()


def query(path, options, token, deadline):
    return read_json(GRAPH + path + "?" + urllib.parse.urlencode(options), token, deadline)


def messages(path, filters, fields, token, deadline, *, orderby=None):
    options = {"$select": fields, "$top": 200}
    if filters:
        options["$filter"] = filters
    if orderby:
        options["$orderby"] = orderby
    url = GRAPH + path + "?" + urllib.parse.urlencode(options)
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


def sender_counts(senders, token, deadline):
    counts = dict.fromkeys(senders, 0)
    if not counts:
        return counts
    names_by_address = {}
    for name, address in senders.items():
        names_by_address.setdefault(address, name)
    seen = set()
    # Read all Inbox messages newest first. A sender outside the configured
    # list can still own the latest message and supersede an earlier sender.
    for message in messages("/me/mailFolders/inbox/messages", None,
                            "id,conversationId,from,receivedDateTime", token, deadline,
                            orderby="receivedDateTime desc"):
        thread = message.get("conversationId")
        key = ("thread", thread) if thread else ("message", message["id"])
        if key in seen:
            continue
        seen.add(key)
        email = (message.get("from") or {}).get("emailAddress") or {}
        name = names_by_address.get((email.get("address") or "").casefold())
        if name is not None:
            counts[name] += 1
    return counts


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
        return summary, sender_counts(senders, token, deadline)
    except FetchError:
        raise
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
        raise FetchError("Inbox unavailable") from None


def capped_row(spans, left_background, right_background, available):
    """Use the outside padding cells for the caps when space is tight."""
    spans = list(spans)
    if available < 2:
        label, color = spans[0]
        spans[0] = label[1:], color
        label, color = spans[-1]
        spans[-1] = label[:-1], color
    left, right = ROUND_CAPS
    return StyledRow([(left, f"38;2;{left_background}"), *spans,
                      (right, f"38;2;{right_background}")])


def summary_rows(summary, width, archive_label=""):
    inbox, in_progress, received, sent = summary
    progress = in_progress if in_progress is not None else "—"
    labels = (f"✉️ {inbox}", f"🚧 {progress}", f"⬇️ {received}", f"⬆️ {sent}")
    if archive_label:
        archive = f"✅ {archive_label}"
        cell_width = max(map(fit.cells, (*labels, archive))) + 2
        if 3 * cell_width + 2 <= width:
            colors = tuple(map(badge_color, (SUMMARY_PINK, SUMMARY_DARK_PINK, ARCHIVE_PINK)))
            first = transition(SUMMARY_PINK, SUMMARY_DARK_PINK)
            second = transition(SUMMARY_DARK_PINK, ARCHIVE_PINK)

            def aligned(label):
                return " " + label + " " * (cell_width - fit.cells(label) - 1)

            return [
                StyledRow([(aligned(labels[0]), colors[0]), first,
                           (aligned(labels[1]), colors[1]), second, (" " * cell_width, colors[2])]),
                StyledRow([(aligned(labels[2]), colors[0]), first,
                           (aligned(labels[3]), colors[1]), second, (aligned(archive), colors[2])]),
            ]
        return summary_rows(summary, width) + [StyledRow([(f" {archive} ", badge_color(ARCHIVE_PINK))])]
    cell_width = max(map(fit.cells, labels)) + 2
    cells = []
    for label in labels:
        padding = cell_width - fit.cells(label)
        left = padding // 2
        cells.append(" " * left + label + " " * (padding - left))
    light, dark = badge_color(SUMMARY_PINK), badge_color(SUMMARY_DARK_PINK)
    paired_width = 2 * cell_width + 1
    if paired_width > width:
        padding = " " if width >= cell_width + 2 else ""
        return [StyledRow([(padding + cell + padding, color)])
                for cell, color in zip(cells, (light, dark) * 2)]
    padding = " " if width >= paired_width + 2 else ""
    divider = transition(SUMMARY_PINK, SUMMARY_DARK_PINK)
    return [StyledRow([(padding + left, light), divider, (right + padding, dark)])
            for left, right in (cells[:2], cells[2:])]


def sender_rows(counts, width, red_senders):
    badges = []
    for name, count in sorted((counts or {}).items(), key=lambda entry: -entry[1]):
        if count > 0:
            initials = "".join(part[0].upper() for part in name.split())
            badges.append((f" {count} {initials} ", SENDER_RED if name in red_senders else SENDER_GRAY))
    rows, spans, used, first, previous = [], [], 0, None, None

    def finish_row():
        return capped_row(spans, first, previous, width - used)

    for badge, color in badges:
        cells = fit.cells(badge)
        if spans and used + 1 + cells > width:
            rows.append(finish_row())
            spans, used = [], 0
        if spans:
            spans.append(transition(previous, color))
            used += 1
        else:
            first = color
        spans.append((badge, badge_color(color)))
        used += cells
        previous = color
    if spans:
        rows.append(finish_row())
    return rows


def lines_for(summary, counts, error, width, red_senders=(), secondary_senders=(), archive_label=""):
    primary, secondary = {}, {}
    for name, count in (counts or {}).items():
        group = secondary if name in secondary_senders else primary
        group[name] = count
    senders = sender_rows(primary, width, red_senders) + sender_rows(secondary, width, red_senders)
    lines = summary_rows(summary, width, archive_label) if summary is not None else []
    if lines and (senders or error):
        lines.append("")
    if error:
        lines.append("! Inbox stale" if counts is not None else "! " + error)
    return lines + senders


def padded_layout(lines):
    """Reserve space for the background graphics while retaining ordinary text rows."""
    display, blocks = [], []
    index = 0
    while index < len(lines):
        line = lines[index]
        if index == 0 and len(lines) >= 2 and all(
                isinstance(row, StyledRow) and len(row.spans) in (3, 5) for row in lines[:2]):
            rows = lines[:2]
        elif isinstance(line, StyledRow) and line.startswith(ROUND_CAPS[0]):
            rows = [line]
        else:
            display.append(line)
            index += 1
            continue
        if not display or display[-1] != "":
            display.append("")
        blocks.append((len(display), rows))
        for row in rows:
            (left, light), *middle, (right, dark) = row.spans
            display.append(StyledRow([(" ", None), (left[1:], light), *middle,
                                      (right[:-1], dark), (" ", None)]))
        display.append("")
        index += len(rows)
        if index < len(lines) and lines[index] == "":
            index += 1
    return display, blocks


def draw_inbox(lines, terminal_rows, previous_images=0):
    display, blocks = padded_layout(lines)
    graphics = "".join(f"\033_Ga=d,d=I,i={FIRST_IMAGE_ID + i},q=2\033\\"
                       for i in range(previous_images))
    if len(display) >= terminal_rows:
        draw(lines, render_line, graphics=graphics)
        return 0
    graphics += "".join(padded_background(rows, position, FIRST_IMAGE_ID + i)
                        for i, (position, rows) in enumerate(blocks))
    draw(display, render_line, graphics=graphics)
    return len(blocks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print a single snapshot")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    summary, counts, error, next_refresh = None, None, None, 0
    settings = {}
    red_senders, secondary_senders = set(), set()
    previous_frame = None
    previous_images = 0
    archive = ArchiveCounter()
    fitter = fit.Fitter("email")
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        while True:
            now = datetime.now().astimezone()
            if time.monotonic() >= next_refresh:
                settings = inbox_settings()
                senders = inbox_senders(settings)
                red_senders = sender_selection(settings, "inbox_red_senders")
                secondary_senders = sender_selection(settings, "inbox_secondary_senders")
                try:
                    summary, counts = fetch_inbox(senders, now)
                    error = None
                except FetchError as failure:
                    error = str(failure)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            size = fit.content_size()
            archive_label = archive.label(settings, now)
            lines = lines_for(summary, counts, error, size.columns, red_senders, secondary_senders, archive_label)
            if args.once:
                print("\n".join(lines))
                return 1 if error else 0
            frame = (size, summary, counts, error, red_senders, secondary_senders, archive_label)
            if frame != previous_frame:
                previous_images = draw_inbox(lines, size.lines, previous_images)
                previous_frame = frame
            # Leave room for the shared renderer's bottom margin.
            padded, _ = padded_layout(lines)
            unwrapped = lines_for(summary, counts, error, fit.UNWRAPPED, red_senders, secondary_senders, archive_label)
            fitter.update(unwrapped, padded,
                          minimum_top_rows=len(padded) + 1)
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        archive.close()
        if not args.once:
            sys.stdout.write("\033[?25h\033[?1049l")
            sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
