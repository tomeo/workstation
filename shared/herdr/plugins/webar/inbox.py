"""Read-only mailbox totals, daily activity and selected sender counts."""

import argparse
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import partial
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
from badges import (BADGE_PADDING, StyledRow, badge_color, padded_background,
                    render_line, tag_cloud, transition)
from tabler_icons import paint_email_icons
from terminal_cells import CellGeometry, read_keys, terminal_input
from panel import (GRAPH, FetchError, clean, configured_account, day_bounds, draw,
                   read_json)

REFRESH_SECONDS = 60
SUMMARY_PINK = "160;45;98"
SUMMARY_DARK_PINK = "133;40;79"
ARCHIVE_PINK = "106;37;71"
SENDER_GRAY = "52;73;82"
SENDER_RED = "168;58;68"
SENDER_DIVIDERS = {SENDER_GRAY: "154;180;189", SENDER_RED: "233;165;170"}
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


def folder_thread_counts(token, deadline):
    folders = query("/me/mailFolders", {
        "$filter": "displayName eq 'In Progress' or displayName eq 'Waiting'",
        "$select": "displayName,id", "$top": 4,
    }, token, deadline)
    if folders.get("@odata.nextLink"):
        return {}
    folder_ids = {}
    for folder in folders["value"]:
        name = folder["displayName"].casefold()
        folder_ids[name] = None if name in folder_ids else folder["id"]
    counts = {}
    for name, folder_id in folder_ids.items():
        if folder_id:
            path = f"/me/mailFolders/{urllib.parse.quote(folder_id, safe='')}/messages"
            items = messages(path, None, "id,conversationId", token, deadline)
            counts[name] = sum(1 for _ in distinct_threads(items))
    return counts


def daily_counts(now, token, deadline):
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
    return received, sent


def distinct_threads(items):
    seen = set()
    for message in items:
        thread = message.get("conversationId")
        key = ("thread", thread) if thread else ("message", message["id"])
        if key not in seen:
            seen.add(key)
            yield message


def inbox_thread_counts(senders, token, deadline):
    counts = dict.fromkeys(senders, 0)
    names_by_address = {}
    for name, address in senders.items():
        names_by_address.setdefault(address, name)
    # Read all Inbox messages newest first. A sender outside the configured
    # list can still own the latest message and supersede an earlier sender.
    fields = "id,conversationId,from,receivedDateTime" if senders else "id,conversationId"
    order = "receivedDateTime desc" if senders else None
    items = messages("/me/mailFolders/inbox/messages", None, fields, token, deadline, orderby=order)
    total = 0
    for message in distinct_threads(items):
        total += 1
        email = (message.get("from") or {}).get("emailAddress") or {}
        name = names_by_address.get((email.get("address") or "").casefold())
        if name is not None:
            counts[name] += 1
    return total, counts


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
        total, senders_by_thread = inbox_thread_counts(senders, token, deadline)
        folders = folder_thread_counts(token, deadline)
        received, sent = daily_counts(now, token, deadline)
        summary = total, folders.get("in progress"), received, sent, folders.get("waiting")
        return summary, senders_by_thread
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
    inbox, in_progress, received, sent = summary[:4]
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


def sender_badges(counts, red_senders, *, red=SENDER_RED, gray=SENDER_GRAY, priority_mark=""):
    for name, count in sorted((counts or {}).items(), key=lambda entry: -entry[1]):
        if count > 0:
            initials = "".join(part[0].upper() for part in name.split())
            priority = name in red_senders
            yield f" {count} {initials}{priority_mark if priority else ''} ", red if priority else gray


def sender_rows(counts, width, red_senders):
    rows, spans, used, first, previous = [], [], 0, None, None

    def finish_row():
        return capped_row(spans, first, previous, width - used)

    for badge, color in sender_badges(counts, red_senders):
        cells = fit.cells(badge)
        if spans and used + 1 + cells > width:
            rows.append(finish_row())
            spans, used = [], 0
        if spans:
            spans.append(transition(previous, color, chevron=SENDER_DIVIDERS[color]))
            used += 1
        else:
            first = color
        spans.append((badge, badge_color(color)))
        used += cells
        previous = color
    if spans:
        rows.append(finish_row())
    return rows


def lines_for(summary, counts, error, width, red_senders=(), secondary_senders=(), archive_label="",
              *, use_tag_cloud=False, sender_colors=(SENDER_RED, SENDER_GRAY),
              sender_foreground="255;255;255", priority_mark="", padded_tags=False):
    if use_tag_cloud:
        red, gray = sender_colors
        badges = sender_badges(counts, red_senders, red=red, gray=gray, priority_mark=priority_mark)
        senders = tag_cloud(badges, width, foreground=sender_foreground, padded=padded_tags)
    else:
        primary, secondary = {}, {}
        for name, count in (counts or {}).items():
            group = secondary if name in secondary_senders else primary
            group[name] = count
        primary_rows = sender_rows(primary, width, red_senders)
        secondary_rows = sender_rows(secondary, width, red_senders)
        gap = [""] if primary_rows and secondary_rows else []
        senders = primary_rows + gap + secondary_rows
    lines = summary_rows(summary, width, archive_label) if summary is not None else []
    if lines and (senders or error):
        lines.append("")
    if error:
        lines.append("! Inbox stale" if counts is not None else "! " + error)
    return lines + senders


@dataclass(frozen=True)
class BadgeBlock:
    position: int
    rows: tuple
    top_padding: int = BADGE_PADDING
    bottom_padding: int = BADGE_PADDING
    column: int = 0
    mail_icons: bool = False
    cell_size: tuple | None = None

    @property
    def frame_key(self):
        return (self.position, self.column, self.top_padding, self.bottom_padding, self.mail_icons,
                self.cell_size, tuple(row.spans for row in self.rows))

    def visible(self, offset, height):
        if offset < self.position and self.position + len(self.rows) + 1 <= offset + height:
            return self.shifted(-offset)
        return None

    def shifted(self, offset):
        return replace(self, position=self.position + offset)

    def render(self, image_id):
        overlay = partial(paint_email_icons, cell_size=self.cell_size) if self.mail_icons else None
        return padded_background(self.rows, self.position, image_id,
                                 top_padding=self.top_padding, bottom_padding=self.bottom_padding,
                                 column=self.column,
                                 overlay=overlay)


def graphic_text(row):
    (left, light), *middle, (right, dark) = row.spans
    return StyledRow([(" ", None), (left[1:], light), *middle,
                      (right[:-1], dark), (" ", None)])


def is_initial_row(row):
    return isinstance(row, StyledRow) and row.startswith(ROUND_CAPS[0])


def padded_layout(lines, *, cell_size=None):
    """Give the two gaps the same visible size while keeping the native text rows."""
    summary = lines[:2]
    has_summary = len(summary) == 2 and all(
        isinstance(row, StyledRow) and len(row.spans) in (3, 5) and not is_initial_row(row)
        for row in summary
    )
    if has_summary:
        tail = lines[2:]
        if tail and tail[0] == "":
            tail = tail[1:]
        display = ["", *map(graphic_text, summary), "", *tail]
        blocks = [BadgeBlock(1, tuple(summary), mail_icons=True, cell_size=cell_size)]
    else:
        return lines, []
    for gap in range(5, len(display) - 1):
        if display[gap] == "" and is_initial_row(display[gap - 1]) and is_initial_row(display[gap + 1]):
            # The pink totals occupy one third of their following blank row.
            # Share the same reduction between the two edges of the sender gap.
            padding = BADGE_PADDING // 2
            blocks += [BadgeBlock(gap - 1, (display[gap - 1],), 0, padding),
                       BadgeBlock(gap + 1, (display[gap + 1],), padding, 0)]
            for index in (gap - 1, gap + 1):
                display[index] = graphic_text(display[index])
            break
    return display, blocks


def draw_inbox(lines, terminal_rows, previous_images=0, *, cell_size=None):
    display, blocks = padded_layout(lines, cell_size=cell_size)
    graphics = "".join(f"\033_Ga=d,d=I,i={FIRST_IMAGE_ID + i},q=2\033\\"
                       for i in range(previous_images))
    if len(display) >= terminal_rows:
        draw(lines, render_line, graphics=graphics)
        return 0
    graphics += "".join(block.render(FIRST_IMAGE_ID + i) for i, block in enumerate(blocks))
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
    geometry = CellGeometry()
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        with terminal_input(enabled=not args.once):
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
                geometry.update(read_keys())
                frame = (size, summary, counts, error, red_senders, secondary_senders, archive_label,
                         geometry.size)
                if frame != previous_frame:
                    previous_images = draw_inbox(lines, size.lines, previous_images,
                                                 cell_size=geometry.size)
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
