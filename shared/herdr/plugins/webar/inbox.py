"""Read-only mailbox totals, daily activity and selected sender counts."""

import argparse
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.parse
import zlib

import fit
from panel import (GRAPH, FetchError, clean, configured_account, day_bounds, draw,
                   read_json, styled_line)

REFRESH_SECONDS = 60
SUMMARY_PINK = "184;23;89"
SUMMARY_DARK_PINK = "143;18;72"
SENDER_GRAY = "88;88;88"
SENDER_RED = "180;30;36"
POWERLINE_TRIANGLE = "\ue0b0"
POWERLINE_CHEVRON = "\ue0b1"
ROUND_CAPS = ("\ue0b6", "\ue0b4")
CORNER_IMAGE_IDS = (31, 32)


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


class StyledRow(str):
    """One row of styled spans, with plain text for the fitter."""

    def __new__(cls, spans):
        row = super().__new__(cls, "".join(label for label, _ in spans))
        row.spans = tuple(spans)
        return row


def render_line(line, index, width):
    if isinstance(line, StyledRow):
        return "".join(f"\033[{color}m{label}\033[0m" if color else label
                       for label, color in line.spans)
    return styled_line(line, index, width)


def badge_color(background):
    return f"1;38;2;255;255;255;48;2;{background}"


def transition(left, right):
    if right == left:
        return POWERLINE_CHEVRON, f"38;2;255;180;185;48;2;{right}"
    return POWERLINE_TRIANGLE, f"38;2;{left};48;2;{right}"


def capped_row(spans, left_background, right_background, available):
    """Keep the rounded ends and add as much outer padding as fits."""
    spans = list(spans)
    padding = min(2, available // 2)
    label, color = spans[0]
    spans[0] = (" " * (padding - 1) + label if padding else label[1:]), color
    label, color = spans[-1]
    spans[-1] = (label + " " * (padding - 1) if padding else label[:-1]), color
    left, right = ROUND_CAPS
    return StyledRow([(left, f"38;2;{left_background}"), *spans,
                      (right, f"38;2;{right_background}")])


def summary_rows(summary, width):
    inbox, in_progress, received, sent = summary
    progress = in_progress if in_progress is not None else "—"
    labels = (f"✉️ {inbox}", f"🚧 {progress}", f"⬇️ {received}", f"⬆️ {sent}")
    cell_width = max(map(fit.cells, labels)) + 2
    cells = []
    for label in labels:
        padding = cell_width - fit.cells(label)
        left = padding // 2
        cells.append(" " * left + label + " " * (padding - left))
    light, dark = badge_color(SUMMARY_PINK), badge_color(SUMMARY_DARK_PINK)
    paired_width = 2 * cell_width + 1
    if paired_width > width:
        padding = " " * max(0, min(2, (width - cell_width) // 2))
        return [StyledRow([(padding + cell + padding, color)])
                for cell, color in zip(cells, (light, dark) * 2)]
    padding = " " * min(2, (width - paired_width) // 2)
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


def lines_for(summary, counts, error, width, red_senders=()):
    senders = sender_rows(counts, width, red_senders)
    lines = summary_rows(summary, width) if summary is not None else []
    if lines and (senders or error):
        lines.append("")
    if error:
        lines.append("! Inbox stale" if counts is not None else "! " + error)
    return lines + senders


def corner_graphics(column, *, right=False):
    """A transparent one-column, two-row strip with two rounded outside corners."""
    width, height, radius = 16, 48, 10
    background = SUMMARY_DARK_PINK if right else SUMMARY_PINK
    rgb = tuple(map(int, background.split(";")))
    pixels = bytearray()
    for y in range(height):
        dy = max(0, radius - min(y, height - 1 - y))
        for x in range(width):
            edge = width - 1 - x if right else x
            dx = max(0, radius - edge)
            distance = (dx * dx + dy * dy) ** 0.5
            alpha = round(255 * max(0, min(1, radius + 0.5 - distance)))
            pixels.extend((*rgb, alpha))
    payload = base64.b64encode(zlib.compress(pixels)).decode("ascii")
    return (f"\033[1;{column}H\033_Ga=T,f=32,o=z,s={width},v={height},c=1,r=2,"
            f"i={CORNER_IMAGE_IDS[int(right)]},q=2,C=1;{payload}\033\\")


def draw_inbox(lines, terminal_rows):
    graphics = "".join(f"\033_Ga=d,d=I,i={image_id},q=2\033\\" for image_id in CORNER_IMAGE_IDS)
    if (terminal_rows >= 4 and len(lines) >= 2 and
            all(isinstance(line, StyledRow) and len(line.spans) == 3 for line in lines[:2])):
        lines = list(lines)
        for index, line in enumerate(lines[:2]):
            (left, light), divider, (right, dark) = line.spans
            # Blank edge cells keep the fallback rectangular on text-only clients.
            lines[index] = StyledRow([(" ", None), (left[1:], light), divider,
                                      (right[:-1], dark), (" ", None)])
        # The Powerline divider takes one terminal cell.
        right_column = fit.cells(left) + 1 + fit.cells(right)
        graphics += corner_graphics(1) + corner_graphics(right_column, right=True)
    draw(lines, render_line, graphics=graphics)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print a single snapshot")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    summary, counts, error, next_refresh = None, None, None, 0
    red_senders = set()
    previous_frame = None
    fitter = fit.Fitter("email")
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        while True:
            if time.monotonic() >= next_refresh:
                settings = inbox_settings()
                senders = inbox_senders(settings)
                red = settings.get("inbox_red_senders", [])
                red_senders = {clean(name) for name in red if isinstance(name, str)} if isinstance(red, list) else set()
                try:
                    summary, counts = fetch_inbox(senders, datetime.now().astimezone())
                    error = None
                except FetchError as failure:
                    error = str(failure)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            size = shutil.get_terminal_size()
            lines = lines_for(summary, counts, error, size.columns, red_senders)
            if args.once:
                print("\n".join(lines))
                return 1 if error else 0
            frame = (size, summary, counts, error, red_senders)
            if frame != previous_frame:
                draw_inbox(lines, size.lines)
                previous_frame = frame
            # Leave room for the shared renderer's bottom margin.
            fitter.update(lines_for(summary, counts, error, fit.UNWRAPPED, red_senders), lines,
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
