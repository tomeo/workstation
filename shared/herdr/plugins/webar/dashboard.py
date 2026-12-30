"""Render the seven webar sections in a single scrollable terminal pane."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import os
import re
import sys
import time

import boarding
import fit
import inbox
import panel
import projects
import pulls
import pulse
import site_watch
from archive import ArchiveCounter
from badges import (OK_GREEN, PROJECT_BLUE, StyledRow, badge_strip, capsule,
                    padded_background, render_line)

TITLE_COLOR = "38;2;165;182;190"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SCROLL_KEYS = re.compile(r"\x1b\[(?:([ABHF])|([56])~|<(64|65);\d+;\d+M)|([jk])")


class Refresh:
    """Keep the last good result while one bounded provider fetch runs."""

    def __init__(self, interval, load, expected_error, unavailable):
        self.interval = interval
        self.load = load
        self.expected_error = expected_error
        self.unavailable = unavailable
        self.value = self.error = self.future = self.updated = None
        self.next_fetch = 0

    def poll(self, pool, now):
        clock = time.monotonic()
        if self.future is not None and self.future.done():
            try:
                self.value = self.future.result()
                self.error, self.updated = None, now
            except self.expected_error as failure:
                self.error = str(failure)
            except Exception:
                self.error = self.unavailable
            self.future = None
            self.next_fetch = clock + self.interval
        if self.future is None and clock >= self.next_fetch:
            self.future = pool.submit(self.load, now)


def load_sites(seen):
    problems, healthy = site_watch.fetch_problems()
    seen.update(problems, datetime.now(timezone.utc))
    return problems, healthy, dict(seen.since)


def load_pulse():
    data = pulse.fetch_summary()
    now = time.time()
    found = pulse.sync_problems(data.get("sync"), now)
    state = fit.state_dir()
    data["details"] = {"found": found,
                       "since": pulse.track(found, now, state / pulse.SINCE_FILE if state else None)}
    return data


def trim(text, width):
    if fit.cells(text) <= width:
        return text
    result, remaining = [], width - 1
    for char in text:
        remaining -= fit.cells(char)
        if remaining < 0:
            break
        result.append(char)
    return "".join(result) + "…" if width > 0 else ""


def row_spans(row):
    if isinstance(row, StyledRow):
        return list(row.spans)
    if isinstance(row, panel.ColoredLine):
        if row.badge and ";48;2;" in row.badge_color:
            color = row.badge_color.rsplit(";48;2;", 1)[1]
            return capsule(row.badge, color) + [(str(row)[len(row.badge):], row.color)]
        return [(str(row), row.color)]
    return [(str(row), None)]


def status_section(title, rows, width):
    heading = (title, TITLE_COLOR)
    rows = list(rows)
    while rows and not rows[-1]:
        rows.pop()
    indent = " " * max(2, 14 - len(title))
    if rows and rows[0] and not rows[0].startswith(("!", "…")):
        spans = [heading, (indent, None), *row_spans(rows[0])]
        joined = StyledRow(spans)
        if fit.cells(joined) <= width:
            return [joined, *rows[1:]]
    return [StyledRow([heading]), *rows]


def meeting_lines(source, now, width):
    events = source.value or []
    if source.updated is None or source.error:
        return panel.lines_for(events, now, source.updated, source.error, width)
    meetings = panel.remaining(events, now)
    if not meetings:
        return [badge_strip([("✓ All done", OK_GREEN)])]
    rows = []
    for start, _, subject in meetings:
        ongoing = start <= now
        badge = capsule(f"{start:%H:%M}" + (" NOW" if ongoing else ""),
                        OK_GREEN if ongoing else "22;111;115")
        available = width - fit.cells(StyledRow(badge)) - 1
        rows.append(StyledRow(badge + [(" " + trim(subject, available), None)]))
    return rows


def project_lines(data, error, width):
    if data is None or error:
        active, categories = data or (None, [])
        return status_section("Projects", projects.lines_for(active, error, width, categories), width)
    active, categories = data
    heading = [("Projects", TITLE_COLOR)]
    count = capsule(f"{len(active)} active", PROJECT_BLUE)
    gap = width - len("Projects") - sum(fit.cells(text) for text, _ in count)
    if active and gap > 0:
        heading += [(" " * gap, None), *count]
    rows = [StyledRow(heading)]
    if not categories:
        rows.extend("  " + trim(panel.clean(name), width - 2) for _, name in active)
        return rows if active else rows + ["No active projects"]
    for category, entries in projects.grouped(categories):
        rows.append(StyledRow([(trim(panel.clean(category), width), TITLE_COLOR)]))
        for name, priority in entries:
            mark = capsule("★", "143;83;22") if priority else [(" · ", TITLE_COLOR)]
            rows.append(StyledRow(mark + [(" " + trim(panel.clean(name), width - 4), None)]))
    return rows


def boarding_lines(data, error, width, today):
    if not data or error:
        return status_section("On/Offboarding", boarding.lines_for(data, error, width, today), width)
    rows = [StyledRow([("On/Offboarding", TITLE_COLOR)])]
    for direction, when, name in data:
        color = boarding.BACKGROUNDS[direction]
        label = "↗ Start" if direction == "on" else "↘ End"
        if when is None:
            timing = "Date unknown"
        else:
            days = (when - today).days
            date_label = f"{MONTHS[when.month - 1]} {when.day:02}"
            if when.year != today.year:
                date_label += f" {when.year}"
            relative = f"{days}d" if days > 0 else ("Today" if days == 0 else f"{-days}d ago")
            timing = f"{date_label} · {relative}"
        start, end = capsule(label, color), capsule(timing, color)
        available = width - fit.cells(StyledRow(start + end)) - 2
        if available < 7 and when is not None and when.year != today.year:
            timing = f"{when:%y-%m-%d} · {relative}"
            end = capsule(timing, color)
            available = width - fit.cells(StyledRow(start + end)) - 2
        if available < 7:
            rows.append(StyledRow(start + [(" " + trim(panel.clean(name), width - fit.cells(StyledRow(start)) - 1), None)]))
            rows.append(StyledRow(end if fit.cells(StyledRow(end)) <= width else [(trim(timing, width), TITLE_COLOR)]))
        else:
            shown = trim(panel.clean(name), available)
            rows.append(StyledRow(start + [(" " + shown + " " * (available - fit.cells(shown) + 1), None)] + end))
    return rows


class Dashboard:
    def __init__(self):
        seen = site_watch.FirstSeen()
        self.archive = ArchiveCounter()
        self.email = Refresh(inbox.REFRESH_SECONDS,
                             lambda now: inbox.fetch_inbox(inbox.inbox_senders(), now),
                             panel.FetchError, "Inbox unavailable")
        self.meetings = Refresh(panel.REFRESH_SECONDS, panel.fetch_events,
                                panel.FetchError, "Meetings unavailable")
        self.sites = Refresh(site_watch.REFRESH_SECONDS, lambda _: load_sites(seen),
                             site_watch.FetchError, "Site Watch unavailable")
        self.pulse = Refresh(pulse.REFRESH_SECONDS, lambda _: load_pulse(),
                             pulse.FetchError, "Vartex Pulse unavailable")
        self.pulls = Refresh(pulls.REFRESH_SECONDS, lambda _: pulls.fetch_pulls(),
                             pulls.FetchError, "PRs unavailable")
        self.projects = Refresh(projects.CHECK_SECONDS,
                                lambda _: (projects.read_projects(projects.todo_path()),
                                           projects.read_categories(projects.categories_path())),
                                projects.ReadError, "Projects unavailable")
        self.boarding = Refresh(boarding.CHECK_SECONDS, lambda _: boarding.read_items(boarding.boarding_path()),
                                boarding.ReadError, "On/Offboarding unavailable")

    def poll(self, pool, now, show_email):
        if self.meetings.updated and self.meetings.updated.date() != now.date():
            self.meetings.value = self.meetings.updated = None
            self.meetings.next_fetch = 0
        for source in (self.meetings, self.sites, self.pulse, self.pulls, self.projects, self.boarding):
            source.poll(pool, now)
        if show_email:
            self.email.poll(pool, now)

    def rows(self, now, width, settings, show_email):
        sections, blocks = [], []
        if show_email:
            summary, counts = self.email.value or (None, None)
            mail = inbox.lines_for(summary, counts, self.email.error, width,
                                   inbox.sender_selection(settings, "inbox_red_senders"),
                                   inbox.sender_selection(settings, "inbox_secondary_senders"),
                                   self.archive.label(settings, now))
            mail, blocks = inbox.padded_layout(mail or ["… Loading"])
            sections.append([StyledRow([("E-mail", TITLE_COLOR)]), *mail])
        sections.append(status_section("Meetings", meeting_lines(self.meetings, now, width), width))
        problems, healthy, seen = self.sites.value or (None, None, None)
        site_rows = ([badge_strip([(f"✓ {healthy} healthy", OK_GREEN)])]
                     if problems == [] and not self.sites.error else
                     site_watch.lines_for(problems, self.sites.error, width, now, seen, healthy))
        sections.append(status_section("Site Watch", site_rows, width))
        pulse_rows = pulse.lines_for(self.pulse.value, self.pulse.error, width, show_counts=True)
        if len(pulse_rows) == 2 and pulse_rows[-1] == "✓ Order flow OK":
            pulse_rows.pop()
        sections.append(status_section("Vartex Pulse", pulse_rows, width))
        sections.append([StyledRow([("PRs", TITLE_COLOR)]), *pulls.lines_for(
            self.pulls.value, self.pulls.error, width, show_counts=False)])
        sections.append(project_lines(self.projects.value, self.projects.error, width))
        sections.append(boarding_lines(self.boarding.value, self.boarding.error, width, now.date()))
        rows = []
        for section in sections:
            if rows and rows[-1]:
                rows.append("")
            rows.extend(section)
        return rows, [(position + 1, block) for position, block in blocks]


@contextmanager
def terminal_input():
    previous = None
    if os.name != "nt" and sys.stdin.isatty():
        import termios
        import tty
        previous = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)
    try:
        yield
    finally:
        if previous is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, previous)


def read_keys():
    if os.name == "nt":
        import msvcrt
        keys = []
        special = {"H": "\x1b[A", "P": "\x1b[B", "I": "\x1b[5~", "Q": "\x1b[6~",
                   "G": "\x1b[H", "O": "\x1b[F"}
        while msvcrt.kbhit():
            key = msvcrt.getwch()
            keys.append(special.get(msvcrt.getwch(), "") if key in ("\x00", "\xe0") else key)
        return "".join(keys)
    import select
    if sys.stdin.isatty() and select.select([sys.stdin], [], [], 0)[0]:
        return os.read(sys.stdin.fileno(), 4096).decode("ascii", "ignore")
    return ""


def scroll(keys, offset, page, last):
    for arrow, page_key, wheel, letter in SCROLL_KEYS.findall(keys):
        if arrow in ("H", "F"):
            offset = 0 if arrow == "H" else last
        else:
            direction = -1 if arrow == "A" or page_key == "5" or wheel == "64" or letter == "k" else 1
            offset = max(0, min(last, offset + direction * (page if page_key else 3 if wheel else 1)))
    return offset


def viewport(rows, height, offset, keys):
    overflow = len(rows) > height
    page = max(1, height - int(overflow))
    last = max(0, len(rows) - page)
    offset = scroll(keys, min(offset, last), page, last)
    visible = rows[offset:offset + page]
    if overflow:
        visible += [StyledRow([("↑↓ Scroll", TITLE_COLOR)])]
    return visible, offset, page


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    dashboard, fitter = Dashboard(), fit.Fitter("dashboard")
    offset = 0
    previous = None
    images = 0
    settings = inbox.inbox_settings()
    next_settings = 0
    sys.stdout.write("\033[?1049h\033[?25l\033[?1000h\033[?1006h")
    try:
        with terminal_input(), ThreadPoolExecutor(max_workers=4) as pool:
            while True:
                now = datetime.now().astimezone()
                if time.monotonic() >= next_settings:
                    settings = inbox.inbox_settings()
                    next_settings = time.monotonic() + 10
                show_email = bool(inbox.inbox_senders(settings))
                dashboard.poll(pool, now, show_email)
                size = fit.content_size()
                rows, blocks = dashboard.rows(now, size.columns, settings, show_email)
                visible, offset, page = viewport(rows, max(1, size.lines - 1), offset, read_keys())
                shown = [(position - offset, block) for position, block in blocks
                         if offset < position and position + len(block) + 1 <= offset + page]
                frame = (size, offset, [(str(row), getattr(row, "spans", None)) for row in visible],
                         [(position, [item.spans for item in block]) for position, block in shown])
                if frame != previous:
                    graphics = "".join(f"\033_Ga=d,d=I,i={inbox.FIRST_IMAGE_ID + i},q=2\033\\"
                                       for i in range(images))
                    graphics += "".join(padded_background(block, position, inbox.FIRST_IMAGE_ID + i)
                                        for i, (position, block) in enumerate(shown))
                    panel.draw(visible, render_line, graphics=graphics)
                    previous, images = frame, len(shown)
                if fit.wanted(keys=("dashboard",)) != size.columns + fit.LEFT_PADDING:
                    fitter.update(rows)
                time.sleep(0.15)
    except KeyboardInterrupt:
        return 0
    finally:
        dashboard.archive.close()
        sys.stdout.write("\033[?1006l\033[?1000l\033[?25h\033[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
