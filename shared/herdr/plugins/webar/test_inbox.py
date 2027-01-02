"""Offline checks for the E-mail pane and its Graph Inbox query."""

import base64
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zlib

import inbox
from badges import badge_cells


def decode_graphic(graphic):
    frames = graphic.split("\033_G")[1:]
    header = frames[0].split(";", 1)[0]
    width = int(next(field[2:] for field in header.split(",") if field.startswith("s=")))
    encoded = "".join(frame.split(";", 1)[1].removesuffix("\033\\") for frame in frames)
    return width, zlib.decompress(base64.b64decode(encoded))


class InboxTests(unittest.TestCase):
    def test_counts_only_latest_inbox_sender_per_thread_across_pages(self):
        credentials = SimpleNamespace(returncode=0, stdout="test-token")
        def message(address, thread, identifier, cc=None):
            row = {"id": identifier, "conversationId": thread,
                   "from": {"emailAddress": {"address": address}}}
            if cc:
                row["ccRecipients"] = [{"emailAddress": {"address": cc}}]
            return row

        next_page = inbox.GRAPH + "/next"
        responses = [
            {"mail": "test@example.com"},
            {"value": [message("Sender@example.com", "shared", "newest"),
                       message("outsider@example.com", "other", "incoming", "sender@example.com"),
                       message("sender@example.com", None, "standalone")],
             "@odata.nextLink": next_page},
            {"value": [message("another@example.com", "shared", "older"),
                       message("another@example.com", "other", "older-other")]},
        ]
        senders = {"First Person": "sender@example.com", "Second Person": "another@example.com"}
        now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
        with patch.object(inbox.subprocess, "run", return_value=credentials), \
                patch.object(inbox, "configured_account", return_value="test@example.com"), \
                patch.object(inbox, "folder_thread_counts", return_value={"in progress": 3, "waiting": 7}), \
                patch.object(inbox, "daily_counts", return_value=(11, 5)), \
                patch.object(inbox, "read_json", side_effect=responses) as read:
            summary, counts = inbox.fetch_inbox(senders, now)
        self.assertIn("/me/mailFolders/inbox/messages?", read.call_args_list[1].args[0])
        options = parse_qs(urlsplit(read.call_args_list[1].args[0]).query)
        self.assertEqual(options["$orderby"], ["receivedDateTime desc"])
        self.assertNotIn("$filter", options)
        self.assertEqual(read.call_args_list[2].args[0], next_page)
        self.assertEqual(summary, (3, 3, 11, 5, 7))
        self.assertEqual(counts, {"First Person": 2, "Second Person": 0})
        lines = inbox.lines_for(summary, counts, None, 36)
        self.assertEqual(lines, ["  ✉️ 3  \ue0b0 🚧 3   ", "  ⬇️ 11 \ue0b0 ⬆️ 5   ", "", "\ue0b6 2 FP \ue0b4"])
        self.assertEqual(inbox.render_line(lines[0], 0, 36),
                         "\033[1;38;2;255;255;255;48;2;160;45;98m  ✉️ 3  \033[0m"
                         "\033[38;2;160;45;98;48;2;133;40;79m\ue0b0\033[0m"
                         "\033[1;38;2;255;255;255;48;2;133;40;79m 🚧 3   \033[0m")
        self.assertEqual(inbox.render_line(lines[-1], 3, 36),
                         "\033[38;2;52;73;82m\ue0b6\033[0m"
                         "\033[1;38;2;255;255;255;48;2;52;73;82m 2 FP \033[0m"
                         "\033[38;2;52;73;82m\ue0b4\033[0m")
        self.assertEqual(inbox.lines_for(summary, counts, "Inbox unavailable", 36)[3], "! Inbox stale")

    def test_sender_badges_are_sorted_and_color_is_configurable(self):
        counts = {"First Person": 2, "Second Person": 10, "Third Person": 0, "Final Person": 2}
        rows = inbox.sender_rows(counts, 36, {"First Person", "Final Person"})
        self.assertEqual(rows, ["\ue0b6 10 SP \ue0b0 2 FP \ue0b1 2 FP \ue0b4"])
        rendered = inbox.render_line(rows[0], 0, 36)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;2;168;58;68m"), 2)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;2;52;73;82m"), 1)
        self.assertIn("\033[38;2;52;73;82;48;2;168;58;68m\ue0b0", rendered)
        self.assertIn("\033[38;2;233;165;170;48;2;168;58;68m\ue0b1", rendered)
        self.assertEqual(len(inbox.sender_rows(counts, 14, set())), 2)

    def test_neutral_sender_divider_uses_cool_grey(self):
        row, = inbox.sender_rows({"First Person": 3, "Second Person": 1}, 36, set())
        self.assertIn("\033[38;2;154;180;189;48;2;52;73;82m\ue0b1", inbox.render_line(row, 0, 36))

    def test_secondary_senders_get_a_separately_sorted_row(self):
        counts = {"First Person": 1, "Second Person": 20, "Third Person": 5, "Last Person": 8}
        lines = inbox.lines_for(None, counts, None, 36, {"Third Person"}, {"Second Person", "Third Person"})
        self.assertEqual(lines, ["\ue0b6 8 LP \ue0b1 1 FP \ue0b4", "", "\ue0b6 20 SP \ue0b0 5 TP \ue0b4"])
        self.assertIn(inbox.badge_color(inbox.SENDER_RED), inbox.render_line(lines[2], 2, 36))
        self.assertNotIn(inbox.badge_color(inbox.SENDER_RED), inbox.render_line(lines[0], 0, 36))

    def test_sender_cloud_wraps_discrete_tags_in_one_sorted_list(self):
        counts = {"First Person": 5, "Second Person": 2, "Third Person": 4, "Zero Sender": 0}
        rows = inbox.lines_for(None, counts, None, 19, {"Third Person"},
                               {"Third Person"}, use_tag_cloud=True)
        self.assertEqual(rows, ["\ue0b6 5 FP \ue0b4 \ue0b6 4 TP \ue0b4", "\ue0b6 2 SP \ue0b4"])
        self.assertTrue(all(badge_cells(row.spans) <= 19 for row in rows))
        self.assertIn(inbox.badge_color(inbox.SENDER_RED), inbox.render_line(rows[0], 0, 19))

    def test_no_gap_when_only_one_sender_group_has_counts(self):
        rows = inbox.lines_for(None, {"First Person": 0, "Second Person": 2}, None, 36,
                               secondary_senders={"Second Person"})
        self.assertEqual(rows, ["\ue0b6 2 SP \ue0b4"])

    def test_folder_counts_deduplicate_threads_across_pages_per_folder(self):
        responses = [
            {"value": [{"displayName": "In Progress", "id": "progress/folder"},
                       {"displayName": "Waiting", "id": "waiting-folder"}]},
            {"value": [{"id": "one", "conversationId": "shared"}], "@odata.nextLink": inbox.GRAPH + "/next"},
            {"value": [{"id": "two", "conversationId": "shared"}, {"id": "standalone"}]},
            {"value": [{"id": "three", "conversationId": "shared"},
                       {"id": "four", "conversationId": "shared"}]},
        ]
        with patch.object(inbox, "read_json", side_effect=responses) as read:
            self.assertEqual(inbox.folder_thread_counts("token", 20), {"in progress": 2, "waiting": 1})
        urls = [urlsplit(call.args[0]) for call in read.call_args_list]
        self.assertIn("displayName eq 'Waiting'", parse_qs(urls[0].query)["$filter"][0])
        self.assertEqual(urls[1].path, "/v1.0/me/mailFolders/progress%2Ffolder/messages")
        self.assertEqual(parse_qs(urls[1].query)["$select"], ["id,conversationId"])

    def test_daily_counts_exclude_sent_copies_and_use_local_day_bounds(self):
        now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
        responses = [
            {"id": "sent-folder"},
            {"value": [{"id": "received"}], "@odata.nextLink": inbox.GRAPH + "/next"},
            {"value": [{"id": "another"}]}, {"value": [{"id": "sent"}]},
        ]
        with patch.object(inbox, "read_json", side_effect=responses) as read:
            self.assertEqual(inbox.daily_counts(now, "token", 20), (2, 1))
        requests = [urlsplit(call.args[0]) for call in read.call_args_list]
        self.assertEqual(requests[1].path, "/v1.0/me/messages")
        received = parse_qs(requests[1].query)["$filter"][0]
        self.assertIn("receivedDateTime ge ", received)
        self.assertIn("receivedDateTime lt ", received)
        self.assertIn("parentFolderId ne 'sent-folder'", received)
        self.assertEqual(requests[3].path, "/v1.0/me/mailFolders/sentitems/messages")
        self.assertIn("sentDateTime ge ", parse_qs(requests[3].query)["$filter"][0])

    def test_summary_keeps_all_numbers_in_a_narrow_pane(self):
        lines = inbox.lines_for((42, None, 0, 9), {}, None, 14)
        self.assertEqual([line.strip() for line in lines], ["✉️ 42", "🚧 —", "⬇️ 0", "⬆️ 9"])

    def test_archive_count_joins_daily_totals_and_keeps_even_graphics_rows(self):
        for label in ("0", "—"):
            rows = inbox.summary_rows((42, 3, 11, 5), 36, label)
            self.assertEqual(len(rows), 2)
            self.assertIn(f"✅ {label}", rows[1])
            self.assertEqual(len(rows[0].spans), 5)
            self.assertEqual(rows[0].spans[2][0].index("🚧"), rows[1].spans[2][0].index("⬆"))
            self.assertEqual(rows[0].spans[3], rows[1].spans[3])
            self.assertEqual(rows[0].spans[-1][1], rows[1].spans[-1][1])
            display, blocks = inbox.padded_layout(rows)
            self.assertEqual(len(display), 4)
            self.assertEqual(len(blocks), 1)
            self.assertTrue(blocks[0].render(31))

    def test_initial_groups_have_the_same_visible_gap_as_the_totals(self):
        counts = {"First Person": 2, "Second Person": 1}
        rows = inbox.lines_for((42, 3, 11, 5), counts, None, 36, secondary_senders={"Second Person"})
        with patch.object(inbox, "draw") as draw:
            self.assertEqual(inbox.draw_inbox(rows, 8), 3)
        display = draw.call_args.args[0]
        self.assertEqual(display[:4], ["", *rows[:2], ""])
        self.assertEqual(len(display[4:]), 3)
        self.assertEqual([row.strip() for row in display[4:]], ["2 FP", "", "1 SP"])
        self.assertEqual(inbox.padded_layout(rows[3:]), (rows[3:], []))
        graphics = draw.call_args.kwargs["graphics"]
        self.assertIn("\033[1;2H\033_Ga=T,", graphics)
        self.assertEqual(graphics.count("a=T,"), 3)
        pixels = decode_graphic(inbox.padded_layout(rows)[1][0].render(31))[1]
        width, height, rgb = 17 * 16, 4 * 24, (160, 45, 98)
        self.assertEqual(len(pixels), width * height * 4)
        for y, expected in ((15, bytes(4)), (16, bytes((*rgb, 128))),
                            (17, bytes((*rgb, 255))), (24, bytes(4)),
                            (height - 18, bytes((*rgb, 255)))):
            offset = (width * y + 16) * 4
            self.assertEqual(pixels[offset:offset + 4], expected)
        backgrounds = []
        for block in inbox.padded_layout(rows)[1]:
            pixel_width, decoded = decode_graphic(block.render(31))
            filled = [y for y in range(len(decoded) // (pixel_width * 4))
                      if decoded[(y * pixel_width + 12) * 4 + 3]]
            start = (block.position - 1) * 24
            backgrounds.append((start + filled[0], start + filled[-1]))
        totals, primary, secondary = backgrounds
        self.assertEqual(primary[0] - totals[1] - 1, 16)
        self.assertEqual(secondary[0] - primary[1] - 1, 16)
        with patch.object(inbox, "draw") as draw:
            self.assertEqual(inbox.draw_inbox(rows, 6, previous_images=2), 0)
        self.assertEqual(draw.call_args.args[0], rows)
        self.assertNotIn("a=T,", draw.call_args.kwargs["graphics"])

    def test_tabler_summary_overlays_five_icons_without_covering_the_numbers(self):
        rows = inbox.lines_for((42, 3, 11, 5), {}, None, 36, archive_label="8")
        _, blocks = inbox.padded_layout(rows)
        width, pixels = decode_graphic(blocks[0].render(31))

        def sample(x_start, x_end, y_start, y_end):
            return {pixels[(y * width + x) * 4:(y * width + x) * 4 + 4]
                    for y in range(y_start, y_end) for x in range(x_start, x_end)}

        for row_index, cells in enumerate(((1, 9), (1, 9, 17))):
            y = 24 * (row_index + 1)
            for cell in cells:
                colors = sample(cell * 16, cell * 16 + 32, y, y + 24)
                tint = (167, 237, 183) if cell == 17 else (255, 247, 251)
                self.assertIn(bytes((*tint, 255)), colors)
            numbers = sample(4 * 16, 6 * 16, y, y + 24)
            self.assertEqual(numbers, {bytes(4)})
        self.assertIn("🚧", rows[0])
        self.assertIn("✅", rows[1])

    def test_powerline_arrows_continue_through_the_vertical_padding(self):
        summary = inbox.summary_rows((42, 3, 11, 5), 36)
        senders = inbox.sender_rows({"First Person": 3, "Second Person": 2}, 36, {"Second Person"})
        for rows, column, left, right in (
            (summary, 8, (160, 45, 98), (133, 40, 79)),
            (senders, 7, (52, 73, 82), (168, 58, 68)),
        ):
            graphic = inbox.padded_background(rows, 1, 31)
            header, payload = graphic.split("\033_G", 1)[1].split(";", 1)
            width = int(next(field[2:] for field in header.split(",") if field.startswith("s=")))
            pixels = zlib.decompress(base64.b64decode(payload[:-2]))
            for y in (22, (len(rows) + 1) * 24 + 1):
                for x, rgb in ((0, left), (15, right)):
                    offset = (y * width + column * 16 + x) * 4
                    self.assertEqual(pixels[offset:offset + 4], bytes((*rgb, 255)))

