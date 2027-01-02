"""Offline rendering and navigation checks for the combined webar pane."""

import base64
import zlib
from datetime import date, datetime, timezone
import unittest
from unittest.mock import patch

import dashboard
import fit
from badges import CELL_HEIGHT, CELL_WIDTH, POWERLINE_TRIANGLE, badge_cells
from cards import (ATTENTION_BACKGROUND, CARD_BACKGROUND, CARD_INSET, CONTENT_PADDING, COUNT_BACKGROUND,
                   INNER_BACKGROUND, TAG_VERTICAL_PADDING, TITLE_BACKGROUND,
                   TITLE_PADDING, TITLE_ROW, RoundedCard, TagBackground, TitleIcons, TitleStrip,
                   contrast_ratio)


class DashboardTests(unittest.TestCase):
    def test_staff_titles_show_dated_unknown_and_past_events(self):
        rows, titles = dashboard.staff_groups([
            ("on", date(2027, 1, 4), "Alex"), ("off", date(2026, 12, 29), "Sam"),
            ("on", None, "Morgan"),
            ("off", date(2026, 12, 30), "Drew"),
        ], None, 34, 36, date(2026, 12, 30))
        self.assertEqual(rows, [["Alex"], ["Sam"], ["Morgan"], ["Drew"]])
        labels = [" ".join(title.row().split()) for title in titles]
        self.assertEqual(labels, ["↗ On Jan 04 2027 5d", "↘ Off Dec 29 1d ago", "↗ On Date unknown", "↘ Off Dec 30 Today"])
        self.assertEqual(titles[-1].parts[-1][1], ATTENTION_BACKGROUND)
        for title in titles[:2]:
            self.assertFalse(title.icons)
            self.assertEqual(title.parts[-1][1], COUNT_BACKGROUND)
            self.assertEqual(title.right_start, 2)
            self.assertEqual(fit.cells(title.row()), 36)
            self.assertNotEqual(title.parts[-2][1], title.parts[-1][1])
            self.assertEqual(title.parts[-2][1], dashboard.STAFF_DATE_BACKGROUND)
            self.assertNotEqual(title.parts[-2][1], INNER_BACKGROUND)

    def test_pr_card_has_a_single_header_above_its_description(self):
        view = dashboard.Dashboard()
        view.pulls.value = [{"repo": "workstation", "number": 5, "author": "example-long-username",
                            "title": "Review the changes and check all records before merging",
                            "needs_review": True}]
        rows, blocks = view.rows(datetime.now(timezone.utc), 34, {}, False)
        header = next(block for block in blocks if isinstance(block, RoundedCard) and block.column == 1)
        repo, number, username = [label.strip() for label, _ in header.title.parts]
        self.assertEqual((repo, number), ("workstation", "5!"))
        self.assertEqual(header.title.parts[1][1], ATTENTION_BACKGROUND)
        self.assertTrue(username.startswith("example-"))
        self.assertTrue(username.endswith("…"))
        self.assertLessEqual(fit.cells(header.title.row()), header.width)
        self.assertNotIn("#", header.title.row())
        self.assertNotIn("@", header.title.row())
        for (left, _), (right, _) in zip(header.title.parts, header.title.parts[1:]):
            self.assertTrue(left.endswith(" "))
            self.assertTrue(right.startswith(" "))
        description = header.position + TITLE_ROW + 1
        self.assertIn("Review the changes and check", rows[description])
        self.assertIn("all records before merging", rows[description + 1])
        self.assertNotIn("🔀", "\n".join(rows))
        self.assertNotIn("👀", "\n".join(rows))

    def test_pr_header_keeps_number_when_repo_and_username_are_too_long(self):
        parts = dashboard.pulls.card_parts({
            "repo": "wesports-order-sync-automation", "number": 127,
            "author": "viktorsoderberg-dotcom",
        }, 30)
        repo, number, username = [part.strip() for part, _ in parts]
        self.assertTrue(repo.startswith("ws-"))
        self.assertTrue(repo.endswith("…"))
        self.assertEqual(number, "127")
        self.assertEqual(username, "vs")
        self.assertEqual(parts[1][1], COUNT_BACKGROUND)
        self.assertLessEqual(sum(fit.cells(part) for part, _ in parts) + 2, 30)
        self.assertEqual([part.strip() for part, _ in dashboard.pulls.card_parts(
            {"repo": "libellus", "number": 48, "author": "example"}, 32)],
            ["libellus", "48", "example"])

    def test_pr_prefixes_are_replaced_without_changing_the_suffix(self):
        for original, expected in (("wesports-data", "ws-data"), ("VartexAPI", "vxAPI"),
                                   ("libellus", "libellus")):
            parts = dashboard.pulls.card_parts({"repo": original, "number": 48, "author": "example"}, 32)
            self.assertEqual(parts[0][0].strip(), expected)

    def test_pr_title_is_vertically_centered_and_leaves_space_before_the_description(self):
        view = dashboard.Dashboard()
        view.pulls.value = [
            {"repo": "wesports-data", "number": 1, "title": "A long description with two lines"},
            {"repo": "vartex-service", "number": 2, "title": "A short description"},
        ]
        rows, blocks = view.rows(datetime.now(timezone.utc), 34, {}, False)
        for card in (block for block in blocks if isinstance(block, RoundedCard) and block.column and block.title):
            title_index = card.position - 1 + TITLE_ROW
            self.assertEqual(rows[title_index + 1], "")
            end = card.position - 1 + card.height
            content = [index for index in range(title_index + 2, end) if rows[index]]
            self.assertTrue(content)
            for index in content:
                self.assertEqual(len(rows[index]) - len(rows[index].lstrip()), card.column + CARD_INSET)
                self.assertLessEqual(fit.cells(rows[index]), card.column + card.width - CARD_INSET)
            top = (content[0] - card.position + 1) * CELL_HEIGHT - card.title.end
            bottom = (end - content[-1] - 1) * CELL_HEIGHT - card.bottom
            self.assertEqual(top, CARD_INSET * CELL_WIDTH)
            self.assertEqual(bottom, top)
            self.assertEqual(TITLE_ROW * CELL_HEIGHT - card.title.start, TITLE_PADDING)
            self.assertEqual(card.title.end - (TITLE_ROW + 1) * CELL_HEIGHT, TITLE_PADDING)

    def test_pr_description_has_at_most_two_rows(self):
        text = "a useful opening sentence followed by several more long descriptions"
        rows = dashboard.pulls.card_description({"title": text}, 22)
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[-1].endswith("…"))
        self.assertTrue(all(fit.cells(row) <= 22 for row in rows))

    def test_prs_use_full_repo_and_place_descriptions_on_second_line(self):
        rows = dashboard.pulls.lines_for([
            {"repo": "wesports-arena", "number": 5, "author": "tomeo",
             "title": "Add a long title with 界界 and additional details"},
            {"repo": "libellus", "number": 6, "author": "tomeo", "title": "Short"},
        ], None, 34, show_counts=False, joined=True)
        self.assertEqual(len(rows), 4)
        self.assertIn("wesports-arena#5", rows[0])
        self.assertIn("Add a long title", rows[1])
        self.assertIn("libellus#6", rows[2])
        self.assertEqual(rows[3], "  Short")
        self.assertTrue(all(badge_cells(row.spans) <= 32 for row in rows))

    def test_project_groups_use_separate_tags_and_show_category_counts(self):
        rows, titles = dashboard.project_groups(([], [
            ("WSG", [("Arena", False), ("Data", True), ("Long reporting dashboard", False)]),
            ("VTX", [("Libellus", True), ("Pulse", False)]),
        ]), None, 34, 36)
        self.assertEqual(len(rows), 2)
        self.assertEqual([" ".join(title.row().split()) for title in titles], ["WSG 3", "Vartex 2"])
        flat = [row for group in rows for row in group if row]
        self.assertEqual([len(group) for group in rows], [5, 3])
        self.assertEqual(len(flat), 3)
        self.assertEqual(flat[0].split(), ["Data", "Arena"])
        self.assertTrue(flat[1].startswith("   Long reporting"))
        self.assertEqual(flat[2].split(), ["Libellus", "Pulse"])
        self.assertNotIn(POWERLINE_TRIANGLE, "".join(flat))
        self.assertTrue(all(badge_cells(row.spans) <= 34 for row in flat if row))

    def test_empty_configured_project_category_keeps_its_zero_count(self):
        rows, titles = dashboard.project_groups(([(1, "Unassigned")], [
            ("WSG", []), ("VTX", [("Example", False)]),
        ]), None, 34, 36)
        self.assertEqual(rows[0], ["No projects"])
        self.assertEqual([" ".join(title.row().split()) for title in titles], ["WSG 0", "Vartex 1"])

    def test_staff_keeps_long_name_and_date_when_header_is_narrow(self):
        rows, titles = dashboard.staff_groups([
            ("off", date(2027, 1, 4), "A Very Long Person Name"),
        ], None, 20, 20, date(2026, 12, 30))
        self.assertEqual(titles[0].row().strip(), "↘ Off")
        self.assertEqual(" ".join(rows[0][:2]), "A Very Long Person Name")
        self.assertEqual(rows[0][-2:], ["Jan 04 2027", "5d"])

    def test_arena_sign_in_banner_precedes_mail_and_hides_site_watch(self):
        view = dashboard.Dashboard()
        view.email.value = ((1, 0, 1, 0, 0), {})
        view.sites.value = ([], 42, {})
        view.pulse.error = dashboard.pulse.ARENA_SIGN_IN_NEEDED
        now = datetime.now(timezone.utc)
        rows, blocks = view.rows(now, 34, {}, True)
        self.assertIn("⚠ Arena sign-in needed", rows[0])
        self.assertIn(dashboard.ISSUE_RED, dashboard.render_line(rows[0], 0, 34))
        self.assertNotIn("42 healthy", "\n".join(rows))
        self.assertEqual(sum("Arena sign-in needed" in row for row in rows), 1)
        view.pulse.error = None
        restored, restored_blocks = view.rows(now, 34, {}, True)
        self.assertNotIn("42 healthy", "\n".join(restored))
        self.assertNotIn("Arena sign-in needed", "\n".join(restored))
        self.assertEqual(blocks[0].position, restored_blocks[0].position + 1)
        self.assertEqual(rows[1 + TITLE_ROW], restored[TITLE_ROW])
        self.assertIn("Mail", rows[1 + TITLE_ROW])

    def test_healthy_monitors_and_empty_meetings_are_hidden(self):
        view = dashboard.Dashboard()
        now = datetime.now(timezone.utc)
        view.meetings.value, view.meetings.updated = [], now
        view.sites.value = ([], 42, {})
        view.pulse.value = {"panels": [{"state": "ok", "title": "Healthy process"}]}
        rows, _ = view.rows(now, 34, {}, False)
        for hidden in ("All done", "healthy", "All clear", "Order flow OK", "Site Watch", "Vartex Pulse"):
            self.assertNotIn(hidden, "\n".join(rows))

    def test_site_and_pulse_incidents_are_alerts_above_email(self):
        view = dashboard.Dashboard()
        now = datetime.now(timezone.utc)
        view.email.value = ((1, 0, 1, 0, 0), {})
        view.sites.value = ([(0, "https://example.com", 0, 503, None)], 42, {})
        view.pulse.value = {"panels": [{"state": "issue", "title": "Orders", "summary": "Stopped"}]}
        rows, blocks = view.rows(now, 34, {}, True)
        self.assertIn("⚠ Site Watch", rows[0])
        self.assertIn("example.com", rows[1])
        self.assertIn("⚠ Vartex Pulse", rows[2])
        self.assertIn("Orders", rows[3])
        self.assertNotIn("42", "\n".join(rows[:blocks[0].position]))
        self.assertIn("Mail", rows[blocks[0].position - 1 + TITLE_ROW])

    def test_arena_cli_only_reports_sign_in_for_authentication_exit(self):
        with patch.object(dashboard.pulse.subprocess, "run") as run:
            run.return_value.stdout = ""
            run.return_value.returncode = 2
            with self.assertRaisesRegex(dashboard.pulse.FetchError, "^Arena sign-in needed$"):
                dashboard.pulse.arena_token()
            run.return_value.returncode = 1
            with self.assertRaisesRegex(dashboard.pulse.FetchError, "^Arena session check unavailable$"):
                dashboard.pulse.arena_token()

    def test_site_watch_error_remains_visible_for_unrelated_pulse_failure(self):
        view = dashboard.Dashboard()
        view.pulse.error = "Pulse access denied"
        view.sites.error = "Site Watch unavailable"
        rows, _ = view.rows(datetime.now(timezone.utc), 34, {}, False)
        self.assertIn("Site Watch unavailable", "\n".join(rows))
        self.assertNotIn("Arena sign-in needed", "\n".join(rows))

    def test_email_card_covers_totals_and_initials_and_keeps_alerts_outside(self):
        view = dashboard.Dashboard()
        view.email.value = ((3, 0, 1, 0, 0), {"First Person": 3})
        view.pulse.error = dashboard.pulse.ARENA_SIGN_IN_NEEDED
        settings = {"inbox_red_senders": ["First Person"]}
        rows, blocks = view.rows(datetime.now(timezone.utc), 34, settings, True)
        mail, today, today_icons, tag_background, title_icons = blocks[:5]
        self.assertEqual(mail.position, 2)
        self.assertEqual(mail.column, 0)
        self.assertEqual(today.column, 1)
        self.assertEqual(today.width, mail.width - 2)
        self.assertIsInstance(today.title, TitleStrip)
        self.assertEqual(today.height, 3)
        self.assertEqual(title_icons.column, mail.column)
        self.assertIn("Arena sign-in needed", rows[0])
        tag_row = next(line for line in rows[1:mail.height + 1] if "3 FP*" in line)
        self.assertIn(("  3 FP*  ", "1;38;2;24;35;44"), tag_row.spans)
        self.assertTrue(tag_row.startswith("    3 FP*"))
        self.assertIsInstance(tag_background, TagBackground)
        self.assertEqual(tag_background.fills[0][2], (236, 153, 157))
        self.assertEqual(tag_background.position, today.position + today.height - 1)
        self.assertEqual(today.bottom + tag_background.vertical_inset - CELL_HEIGHT, 14)
        self.assertGreater(tag_background.layer, mail.layer)
        mail_surfaces = [block for block in blocks if isinstance(block, RoundedCard)
                         and mail.position <= block.position < mail.position + mail.height
                         and (block is mail or block.column > mail.column)]
        self.assertEqual(mail_surfaces, [mail, today])
        self.assertTrue(all("PRs" not in line for line in rows[1:mail.height + 1]))
        self.assertTrue(today_icons.render(32).startswith(f"\033[{today.position + TITLE_ROW};3H"))
        payload = today.render(31).split(";", 2)[2].split("\033\\", 1)[0]
        pixels = zlib.decompress(base64.b64decode(payload))
        offset = ((CELL_HEIGHT + CELL_HEIGHT // 2) * today.width * CELL_WIDTH + CELL_WIDTH * 2) * 4
        self.assertEqual(pixels[offset:offset + 4], bytes((*dashboard.TODAY_BACKGROUND, 255)))
        self.assertEqual(len(pixels), today.width * CELL_WIDTH * CELL_HEIGHT * today.height * 4)
        self.assertEqual(today.top, today.bottom)
        tag_payload = tag_background.render(33).split(";", 2)[2].split("\033\\", 1)[0]
        caps = zlib.decompress(base64.b64decode(tag_payload))
        stride = tag_background.width * CELL_WIDTH * 4
        inset = tag_background.vertical_inset * stride
        self.assertFalse(any(caps[3:inset:4]))
        self.assertFalse(any(caps[-inset + 3::4]))
        self.assertIn(255, caps[inset + 3:-inset:4])
        visible = tag_background.visible(tag_background.position, 1)
        clipped = visible.render(34).split(";", 2)[2].split("\033\\", 1)[0]
        self.assertEqual(zlib.decompress(base64.b64decode(clipped)), caps[stride * CELL_HEIGHT:2 * stride * CELL_HEIGHT])

    def test_mail_separates_folder_counts_from_today_and_preserves_narrow_values(self):
        view = dashboard.Dashboard()
        view.email.value = ((42, 3, 11, 5, 7), {"First Person": 3})
        now = datetime.now(timezone.utc)
        with patch.object(view.archive, "label", return_value="8"):
            rows, blocks = view.rows(now, 34, {}, True, cell_size=(16, 34))
        mail, today = blocks[:2]
        self.assertEqual(" ".join(rows[TITLE_ROW].split()), "Mail ✉️42 🚧3 ⏳7")
        self.assertEqual(fit.cells(mail.title.row()), mail.width)
        self.assertEqual(mail.title.parts[1][1], dashboard.MAIL_INBOX_BACKGROUND)
        for (left, _), (right, _) in zip(mail.title.parts, mail.title.parts[1:]):
            self.assertTrue(left.endswith(" "))
            self.assertTrue(right.startswith(" "))
        self.assertEqual(" ".join(rows[today.position - 1 + TITLE_ROW].split()), "Today ⬇️11 ⬆️5 ✅8")
        icon_layer = next(block for block in blocks if isinstance(block, TitleIcons) and block.column == 0)
        self.assertEqual(icon_layer.title.cell_size, (16, 34))
        self.assertTrue(icon_layer.render(31))

        view.email.value = ((12345, 2345, 1111, 5123, 9999), {})
        with patch.object(view.archive, "label", return_value="6789"):
            narrow, _ = view.rows(now, 24, {}, True)
        joined = "\n".join(narrow)
        self.assertIn("Mail", joined)
        self.assertIn("Today", joined)
        self.assertNotIn("Coms", joined)
        for value in ("12345", "2345", "1111", "5123", "6789", "9999"):
            self.assertIn(value, joined)

    def test_mail_pads_today_and_sender_tags(self):
        for count in (1, 9):
            with self.subTest(senders=count):
                senders = {f"{letter} Example": 1 for letter in "ABCDEFGHI"[:count]}
                rows, blocks = dashboard.mail_section((3, 0, 1, 0, None), senders, None, None, 34, (), None)
                mail, today = blocks[:2]
                tags = [block for block in blocks if isinstance(block, TagBackground)
                        and block.position <= mail.height]
                self.assertEqual(len(tags) > 1, count > 1)
                self.assertIn("⏳—", rows[TITLE_ROW])
                today_start = (today.position - 1) * CELL_HEIGHT + today.top
                self.assertGreaterEqual(today_start - mail.title.end, CONTENT_PADDING)
                for first, second in zip(tags, tags[1:]):
                    delta = second.position - first.position - first.height
                    self.assertEqual(delta * CELL_HEIGHT + first.vertical_inset + second.vertical_inset, 12)
                last = tags[-1]
                tag_end = (last.position - 1 + last.height) * CELL_HEIGHT - last.vertical_inset
                self.assertEqual(mail.height * CELL_HEIGHT - mail.bottom - tag_end, today_start - mail.title.end)

    def test_card_title_fills_rounded_header_in_two_colors(self):
        title = dashboard.card_title("PRs", 20, [("7", (36, 98, 133))])
        block = dashboard.card_section(["Example"], [], 20, title=title)[1][0]
        pixels = zlib.decompress(base64.b64decode(block.render(31).split(";", 2)[2].split("\033\\", 1)[0]))
        stride = 20 * 16 * 4
        def pixel(x, y):
            start = y * stride + x * 4
            return pixels[start:start + 4]

        self.assertEqual(pixel(24, block.top - 1)[3], 0)
        self.assertEqual(pixel(0, block.top)[3], 0)
        self.assertEqual(pixel(24, block.top), bytes((*TITLE_BACKGROUND, 255)))
        self.assertEqual(pixel(20 * 16 - 24, block.top), bytes((36, 98, 133, 255)))
        self.assertEqual(pixel(24, title.end - 1), bytes((*TITLE_BACKGROUND, 255)))
        mid = (title.start + title.end) // 2
        arrow_tip = (fit.cells(title.parts[0][0]) + 1) * CELL_WIDTH - 1
        self.assertEqual(pixel(arrow_tip, mid), bytes((*TITLE_BACKGROUND, 255)))
        self.assertEqual(pixel(arrow_tip + 1, mid), bytes((36, 98, 133, 255)))
        self.assertEqual(pixel(24, title.end), bytes((*CARD_BACKGROUND, 255)))
        self.assertEqual(pixel(24, title.end + 1), bytes((*CARD_BACKGROUND, 255)))
        self.assertEqual(TITLE_ROW * CELL_HEIGHT - title.start,
                         title.end - (TITLE_ROW + 1) * CELL_HEIGHT)

    def test_round_card_clips_when_scrolling_and_keeps_rounded_corners(self):
        surface = dashboard.card_section(["", "Example", ""], [], 20)[1][0]
        full = surface.render(31)
        self.assertIn("z=-1073741825", full)
        payload = full.split(";", 2)[2].split("\033\\", 1)[0]
        rgba = zlib.decompress(base64.b64decode(payload))
        stride = 20 * 16 * 4
        self.assertEqual(rgba[surface.top * stride + 3], 0)
        self.assertEqual(rgba[surface.top * stride + stride // 2 + 3], 255)
        middle = (CELL_HEIGHT + CELL_HEIGHT // 2) * stride
        self.assertEqual(rgba[middle:middle + 4], bytes((*CARD_BACKGROUND, 255)))
        visible = surface.visible(1, 1)
        self.assertEqual((visible.position, visible.first_row, visible.visible_rows), (1, 1, 1))

    def test_card_pads_native_content_with_or_without_a_title(self):
        title = dashboard.card_title("Title", 20)
        for content in (["One"], ["One", "Two"], ["", "One", "", ""]):
            for header in (None, title):
                with self.subTest(content=content, header=header):
                    rows, (surface,) = dashboard.card_section(content, [], 20, inner=True, title=header)
                    first_body_row = TITLE_ROW + 1 if header else 0
                    occupied = [index for index, row in enumerate(rows) if row and index >= first_body_row]
                    above = occupied[0] * CELL_HEIGHT - (header.end if header else surface.top)
                    below = (surface.height - occupied[-1] - 1) * CELL_HEIGHT - surface.bottom
                    self.assertGreaterEqual(above, CONTENT_PADDING)
                    self.assertEqual(below, above)

    def test_nested_sections_keep_groups_inside_their_outer_surfaces(self):
        view = dashboard.Dashboard()
        view.pulls.value = [
            {"repo": "wesports-arena", "number": 5, "author": "tomeo", "title": "First"},
            {"repo": "libellus", "number": 8, "author": "tomeo", "title": "Second"},
        ]
        view.projects.value = ([], [("WSG", [("Arena", False)]), ("VTX", [("Libellus", False)])])
        view.boarding.value = [("on", date(2027, 1, 4), "Alex"), ("off", date(2027, 1, 8), "Sam")]
        rows, blocks = view.rows(datetime(2026, 12, 30, tzinfo=timezone.utc), 36, {}, False)
        headers = [" ".join(row.split()) for row in rows]
        self.assertIn("PRs 2", headers)
        self.assertIn("Projects 2", headers)
        self.assertIn("Staff ↗ 1 ↘ 1", headers)
        self.assertIn("↗ On Jan 04 2027 5d", headers)
        self.assertIn("↘ Off Jan 08 2027 9d", headers)
        self.assertFalse(any(isinstance(block, TitleIcons) for block in blocks))
        tag_backgrounds = [block for block in blocks if isinstance(block, TagBackground)]
        blocks = [block for block in blocks if isinstance(block, RoundedCard)]
        self.assertEqual(len(blocks), 9)
        self.assertEqual({(block.title.start, block.title.end) for block in blocks},
                         {(CELL_HEIGHT - TITLE_PADDING, 2 * CELL_HEIGHT + TITLE_PADDING)})
        for index in (0, 3, 6):
            outside, first, second = blocks[index:index + 3]
            self.assertEqual(outside.column, 0)
            self.assertEqual((first.column, second.column), (1, 1))
            self.assertEqual(outside.color, CARD_BACKGROUND)
            self.assertEqual(first.color, INNER_BACKGROUND)
            self.assertLess(outside.layer, first.layer)
            self.assertEqual(first.position + first.height - 1, second.position)
            self.assertLessEqual(second.position + second.height, outside.position + outside.height)
            outer_bottom = (outside.position + outside.height) * CELL_HEIGHT - outside.bottom
            last_inner_bottom = (second.position + second.height) * CELL_HEIGHT - second.bottom
            above = (first.position - outside.position) * CELL_HEIGHT + first.top - outside.title.end
            self.assertGreaterEqual(above, CONTENT_PADDING)
            self.assertEqual(outer_bottom - last_inner_bottom, above)
            self.assertEqual(first.bottom + second.top - CELL_HEIGHT, 4)
        first_staff = blocks[7]
        staff_title = first_staff.position - 1 + TITLE_ROW
        self.assertEqual(rows[staff_title + 1], "")
        self.assertEqual(rows[staff_title + 2], "  Alex")
        first_project = blocks[4]
        tag_index = next(index for index, row in enumerate(rows) if row.strip() == "Arena")
        tag_row = rows[tag_index]
        self.assertTrue(tag_row.startswith("     Arena"))
        self.assertIn(("  Arena  ", "1;38;2;24;35;44"), tag_row.spans)
        tag_background = next(block for block in tag_backgrounds if block.position == tag_index)
        self.assertEqual(tag_background.fills[0][2], (154, 195, 239))
        self.assertEqual(tag_background.height * CELL_HEIGHT - 2 * tag_background.vertical_inset,
                         CELL_HEIGHT + 2 * TAG_VERTICAL_PADDING)
        tag_start = (tag_index - first_project.position + 1) * CELL_HEIGHT
        above = tag_start - TAG_VERTICAL_PADDING - first_project.title.end
        below = first_project.height * CELL_HEIGHT - first_project.bottom - tag_start - CELL_HEIGHT - TAG_VERTICAL_PADDING
        self.assertEqual(above, below)
        for row in rows:
            if hasattr(row, "spans"):
                self.assertLessEqual(badge_cells(row.spans), 36)

        for email in (None, ((1, 0, 1, 0, 0), {}), ((1, 0, 1, 0, 0), {"First Person": 1})):
            view.email.value = email
            _, blocks = view.rows(datetime(2026, 12, 30, tzinfo=timezone.utc), 36, {}, True)
            for block in blocks:
                if isinstance(block, RoundedCard) and block.title:
                    colors = [color for _, color in block.title.parts]
                    for left, right in zip(colors, colors[1:]):
                        if left != right:
                            self.assertGreaterEqual(contrast_ratio(left, right), 3)
                    for (_, style), background in zip(block.title.row().spans[::2], colors):
                        ink = tuple(map(int, style.split("38;2;")[1].split(";")))
                        self.assertGreaterEqual(contrast_ratio(ink, background), 4.5)
            outer = [block for block in blocks if isinstance(block, RoundedCard) and block.column == 0]
            self.assertEqual(len(outer), 4)
            for block, color in zip(outer, dashboard.SECTION_TITLE_BACKGROUNDS.values()):
                self.assertEqual(block.title.parts[0][1], color)
                self.assertGreaterEqual(contrast_ratio(color, CARD_BACKGROUND), 3)
            gaps = [(right.position - left.position - left.height) * CELL_HEIGHT + left.bottom + right.top
                    for left, right in zip(outer, outer[1:])]
            self.assertEqual(gaps, [dashboard.SECTION_GAP] * 3)

    def test_scrolling_clamps_to_the_document_even_after_resize(self):
        rows = [str(i) for i in range(15)]
        visible, offset, _ = dashboard.viewport(rows, 5, 0, "\x1b[<65;4;3M")
        self.assertEqual((visible[0], offset), ("3", 3))
        visible, offset, _ = dashboard.viewport(rows, 5, offset, "\x1b[F")
        self.assertEqual((visible[-2], offset), ("14", 11))
        self.assertEqual(dashboard.viewport(rows, 20, offset, "")[0], rows)
