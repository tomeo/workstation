"""Render the seven webar sections in a single scrollable terminal pane."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import re
import sys
import time

import boarding
from cards import (CARD_INSET, INNER_BACKGROUND, TITLE_PADDING, CardTitle, MetricStrip, RoundedCard,
                   card_section, card_stack, card_title)
import fit
import inbox
import panel
import projects
import pulls
import pulse
import site_watch
from archive import ArchiveCounter
from terminal_cells import CellGeometry, read_keys, terminal_input
from badges import (ISSUE_RED, OK_GREEN, StyledRow, capsule, render_line,
                    tag_cloud)

PROJECT_GROUP_STYLES = {
    "wsg": ("WSG", (28, 103, 153)),
    "vtx": ("Vartex", (88, 60, 96)),
    "vartex": ("Vartex", (88, 60, 96)),
}
PROJECT_COLORS = ("56;82;113", "44;91;88", "82;69;101")
STAFF_COLORS = {direction: tuple(map(int, color.split(";")))
                for direction, color in boarding.BACKGROUNDS.items()}
STAFF_DAYS_COLOR = (60, 89, 111)
MUTED_COLOR = "38;2;165;182;190"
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

    def poll(self, pool, now, *, retry_interval=None):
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
            delay = (retry_interval if self.error == pulse.ARENA_SIGN_IN_NEEDED
                     and retry_interval is not None else self.interval)
            self.next_fetch = clock + delay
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


def meeting_lines(source, now, width):
    events = source.value or []
    if source.error:
        return [row for row in panel.lines_for(events, now, source.updated, source.error, width)
                if row != "No saved meetings"]
    if source.updated is None:
        return []
    meetings = panel.remaining(events, now)
    rows = []
    for start, _, subject in meetings:
        ongoing = start <= now
        badge = capsule(f"{start:%H:%M}" + (" NOW" if ongoing else ""),
                        OK_GREEN if ongoing else "22;111;115")
        available = width - fit.cells(StyledRow(badge)) - 1
        rows.append(StyledRow(badge + [(" " + trim(subject, available), None)]))
    return rows


def project_groups(data, error, width, header_width):
    active, categories = data or (None, [])
    notices = projects.lines_for(None, error, width) if error or data is None else []
    if data is None:
        return [notices], []
    groups = projects.grouped(categories, include_empty=True)
    if not groups:
        groups = [("", [(name, False) for _, name in active])]
    rows, titles = ([notices], [None]) if notices else ([], [])
    for category, entries in groups:
        tags = ((panel.clean(name), PROJECT_COLORS[index % len(PROJECT_COLORS)])
                for index, (name, _) in enumerate(entries))
        rows.append(tag_cloud(tags, width) or ["No projects"])
        name = panel.clean(category)
        label, color = PROJECT_GROUP_STYLES.get(name.casefold(), (name, (22, 111, 115)))
        titles.append(card_title(label, header_width, [(str(len(entries)), color)]) if label else None)
    return rows, titles


def staff_groups(data, error, width, header_width, today):
    if not data:
        return [boarding.lines_for(data, error, width, today)], []
    groups, titles = ([[f"! {error} · stale"]], [None]) if error else ([], [])
    for direction, when, name in data:
        label = "↗ On" if direction == "on" else "↘ Off"
        if when is None:
            details = [("Date unknown", STAFF_COLORS[direction])]
        else:
            days = (when - today).days
            date_label = f"{MONTHS[when.month - 1]} {when.day:02}"
            if when.year != today.year:
                date_label += f" {when.year}"
            relative = f"{days}d" if days > 0 else ("Today" if days == 0 else f"{-days}d ago")
            details = [(date_label, STAFF_COLORS[direction]), (relative, STAFF_DAYS_COLOR)]
        title = card_title(label, header_width, details)
        remaining = panel.clean(name) or "Name unknown"
        rows = []
        while remaining:
            line, remaining = fit.split_cells(remaining, max(2, width), at_word=True)
            rows.append(line)
        if len(title.parts) == 1:
            for detail, _ in details:
                rows.append(StyledRow([(trim(detail, width), MUTED_COLOR)]))
        groups.append(rows)
        titles.append(title)
    return groups, titles


def pr_groups(source, width, header_width):
    data = source.value
    active = [pull for pull in data or [] if not pull.get("draft")]
    if not active:
        return [pulls.lines_for(data, source.error, width, show_counts=False)], []
    groups, titles = [], []
    if source.error:
        groups.append(pulls.lines_for(None, source.error, width, show_counts=False))
        titles.append(None)
    for pull in active:
        groups.append(pulls.card_description(pull, width))
        titles.append(CardTitle(pulls.card_parts(pull, header_width)))
    return groups, titles


def mail_metrics(summary, archived, width, cell_size, *, tags_follow):
    opened, progress, received, sent = summary
    parts = [(f" ✉️{opened}", inbox.SUMMARY_PINK),
             (f"🚧{progress if progress is not None else '—'}", inbox.SUMMARY_DARK_PINK),
             (f"⬇️{received}", inbox.SUMMARY_PINK), (f"⬆️{sent}", inbox.SUMMARY_DARK_PINK),
             (f"✅{archived}", inbox.ARCHIVE_PINK)]
    colors = tuple((label, tuple(map(int, color.split(";")))) for label, color in parts)
    if sum(fit.cells(label) for label, _ in parts) + len(parts) - 1 <= width:
        strip = MetricStrip(colors, icons=True, cell_size=cell_size,
                            vertical_padding=16 if tags_follow else 6)
        return card_section([], [], width, color=INNER_BACKGROUND, inner=True, title=strip)
    rows = inbox.summary_rows(summary, max(1, width - 2 * CARD_INSET), archived)
    rows, blocks = inbox.padded_layout(rows, cell_size=cell_size)
    return card_section(rows, blocks, width, color=INNER_BACKGROUND, inner=True)


def coms_section(summary, counts, error, archived, width, red_senders, cell_size):
    body_width = max(1, width - 2 * CARD_INSET)
    tags = inbox.lines_for(None, counts, error, body_width, red_senders, use_tag_cloud=True)
    title = card_title("Coms", width)
    if summary is None:
        return card_section(tags or ["… Loading"], [], width, title=title, body_bottom=8)
    stats, blocks = mail_metrics(summary, archived or "—", body_width, cell_size,
                                 tags_follow=bool(tags))
    return card_section(stats + tags, blocks, width, title=title, body_bottom=8)


def project_total(data):
    active, categories = data
    groups = projects.grouped(categories, include_empty=True)
    return sum(len(entries) for _, entries in groups) if groups else len(active)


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
                                boarding.ReadError, "Staff unavailable")

    def poll(self, pool, now, show_email):
        if self.meetings.updated and self.meetings.updated.date() != now.date():
            self.meetings.value = self.meetings.updated = None
            self.meetings.next_fetch = 0
        was_signed_out = self.pulse.error == pulse.ARENA_SIGN_IN_NEEDED
        self.pulse.poll(pool, now, retry_interval=15)
        if self.pulse.error != pulse.ARENA_SIGN_IN_NEEDED:
            if was_signed_out:
                self.sites.next_fetch = 0
            self.sites.poll(pool, now)
        for source in (self.meetings, self.pulls, self.projects, self.boarding):
            source.poll(pool, now)
        if show_email:
            self.email.poll(pool, now)

    def monitor_alerts(self, now, width, signed_out):
        rows = []
        if not signed_out:
            problems, _, seen = self.sites.value or (None, None, None)
            if problems or self.sites.error:
                rows.append(StyledRow(capsule(" ⚠ Site Watch ", ISSUE_RED)))
                rows.extend(row for row in site_watch.lines_for(
                    problems, self.sites.error, width, now, seen)
                    if row and row not in ("✓ All clear", "No saved issues"))
        pulse_problem = self.pulse.value is not None and bool(pulse.problems(self.pulse.value))
        pulse_error = ("Vartex Pulse" if pulse_problem else None) if signed_out else self.pulse.error
        if pulse_problem or pulse_error:
            rows.append(StyledRow(capsule(" ⚠ Vartex Pulse ", ISSUE_RED)))
            rows.extend(row for row in pulse.lines_for(self.pulse.value, pulse_error, width)
                        if row and row != "✓ Order flow OK")
        return rows

    def rows(self, now, width, settings, show_email, *, cell_size=None):
        sections = []
        signed_out = self.pulse.error == pulse.ARENA_SIGN_IN_NEEDED
        prefix = []
        if signed_out:
            label = "⚠ " + pulse.ARENA_SIGN_IN_NEEDED
            if fit.cells(label) + 4 <= width:
                prefix = [StyledRow(capsule(" " + label + " ", ISSUE_RED))]
            else:
                prefix = [StyledRow(capsule("⚠ Arena", ISSUE_RED)),
                          StyledRow(capsule("Sign-in needed", ISSUE_RED))]
        prefix.extend(self.monitor_alerts(now, width, signed_out))
        if show_email:
            summary, counts = self.email.value or (None, None)
            archived = self.archive.label(settings, now)
            red_senders = inbox.sender_selection(settings, "inbox_red_senders")
            sections.append(coms_section(summary, counts, self.email.error, archived,
                                         width, red_senders, cell_size))
        sections.append((meeting_lines(self.meetings, now, width), []))
        nested_width = max(1, width - 4 * CARD_INSET) if width >= 8 else width
        item_inset = CARD_INSET + int(width >= 12)
        item_width = nested_width - 2 * (item_inset - CARD_INSET)
        header_width = max(4, width - 2 * CARD_INSET)
        pr_status = [(str(sum(not pr.get("draft") for pr in self.pulls.value)), (36, 98, 133))] if self.pulls.value is not None else []
        pr_rows, pr_titles = pr_groups(self.pulls, item_width, header_width)
        sections.append(card_stack(pr_rows, width, title=card_title("PRs", width, pr_status),
                                   item_titles=pr_titles, item_inset=item_inset,
                                   item_body_gap=True, item_body_bottom=TITLE_PADDING - 1))
        project_status = [(str(project_total(self.projects.value)), (66, 107, 95))] if self.projects.value is not None else []
        project_rows, project_titles = project_groups(self.projects.value, self.projects.error,
                                                      item_width, header_width)
        sections.append(card_stack(project_rows, width, title=card_title("Projects", width, project_status),
                                   item_titles=project_titles, item_inset=item_inset,
                                   item_body_gap=True, item_body_bottom=6))
        staff_status = []
        if self.boarding.value is not None:
            incoming = sum(direction == "on" for direction, _, _ in self.boarding.value)
            outgoing = len(self.boarding.value) - incoming
            staff_status = [(f"↗ {incoming}", STAFF_COLORS["on"]), (f"↘ {outgoing}", STAFF_COLORS["off"])]
        staff_rows, staff_titles = staff_groups(self.boarding.value, self.boarding.error,
                                                item_width, header_width, now.date())
        sections.append(card_stack(staff_rows, width, title=card_title("Staff", width, staff_status),
                                   item_titles=staff_titles, item_inset=item_inset,
                                   item_body_gap=True, item_body_bottom=TITLE_PADDING - 1))
        rows, graphics = prefix.copy(), []
        previous_title = False
        for section, blocks in sections:
            if not section:
                continue
            has_card = blocks and isinstance(blocks[0], RoundedCard)
            has_title = bool(has_card and blocks[0].title)
            if rows and rows[-1] and section[0] and not has_card:
                rows.append("")
            # The first and last partial rows of adjacent cards share a cell.
            shared_edge = previous_title and has_title and not rows[-1] and not section[0]
            graphics.extend(block.shifted(len(rows) - int(shared_edge)) for block in blocks)
            rows.extend(section[int(shared_edge):])
            previous_title = has_title
        return rows, graphics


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
        visible += [StyledRow([("↑↓ Scroll", MUTED_COLOR)])]
    return visible, offset, page


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    dashboard, fitter = Dashboard(), fit.Fitter("dashboard")
    offset = 0
    geometry = CellGeometry()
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
                keys = geometry.update(read_keys())
                rows, blocks = dashboard.rows(now, size.columns, settings, show_email,
                                              cell_size=geometry.size)
                visible, offset, page = viewport(rows, max(1, size.lines - 1), offset, keys)
                shown = [clip for block in blocks if (clip := block.visible(offset, page)) is not None]
                frame = (size, offset, [(str(row), getattr(row, "spans", None)) for row in visible],
                         [block.frame_key for block in shown])
                if frame != previous:
                    graphics = "".join(f"\033_Ga=d,d=I,i={inbox.FIRST_IMAGE_ID + i},q=2\033\\"
                                       for i in range(images))
                    graphics += "".join(block.render(inbox.FIRST_IMAGE_ID + i)
                                        for i, block in enumerate(shown))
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
