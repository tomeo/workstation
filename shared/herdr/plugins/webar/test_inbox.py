"""Offline checks for the E-mail pane and its Graph Inbox query."""

import base64
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zlib

import inbox


class InboxTests(unittest.TestCase):
    def test_counts_messages_across_pages_and_only_draws_positive_counts(self):
        credentials = SimpleNamespace(returncode=0, stdout="test-token")
        message = {"from": {"emailAddress": {"address": "Sender@example.com"}}}
        next_page = inbox.GRAPH + "/next"
        responses = [{"mail": "test@example.com"},
                     {"value": [message], "@odata.nextLink": next_page},
                     {"value": [message]}]
        senders = {"First Person": "sender@example.com", "Second Person": "another@example.com"}
        now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
        with patch.object(inbox.subprocess, "run", return_value=credentials), \
                patch.object(inbox, "configured_account", return_value="test@example.com"), \
                patch.object(inbox, "mailbox_counts", return_value=(42, 3, 11, 5)), \
                patch.object(inbox, "read_json", side_effect=responses) as read:
            summary, counts = inbox.fetch_inbox(senders, now)
        self.assertIn("/me/mailFolders/inbox/messages?", read.call_args_list[1].args[0])
        self.assertEqual(read.call_args_list[2].args[0], next_page)
        self.assertEqual(counts, {"First Person": 2, "Second Person": 0})
        lines = inbox.lines_for(summary, counts, None, 36)
        self.assertEqual(lines, ["   ✉️ 42 \ue0b0 🚧 3    ", "   ⬇️ 11 \ue0b0 ⬆️ 5    ", "", "\ue0b6  2 FP  \ue0b4"])
        self.assertEqual(inbox.render_line(lines[0], 0, 36),
                         "\033[1;38;2;255;255;255;48;2;184;23;89m   ✉️ 42 \033[0m"
                         "\033[38;2;184;23;89;48;2;143;18;72m\ue0b0\033[0m"
                         "\033[1;38;2;255;255;255;48;2;143;18;72m 🚧 3    \033[0m")
        self.assertEqual(inbox.render_line(lines[-1], 3, 36),
                         "\033[38;2;88;88;88m\ue0b6\033[0m"
                         "\033[1;38;2;255;255;255;48;2;88;88;88m  2 FP  \033[0m"
                         "\033[38;2;88;88;88m\ue0b4\033[0m")
        self.assertEqual(inbox.lines_for(summary, counts, "Inbox unavailable", 36)[3], "! Inbox stale")

    def test_sender_badges_are_sorted_and_color_is_configurable(self):
        counts = {"First Person": 2, "Second Person": 10, "Third Person": 0, "Final Person": 2}
        rows = inbox.sender_rows(counts, 36, {"First Person", "Final Person"})
        self.assertEqual(rows, ["\ue0b6  10 SP \ue0b0 2 FP \ue0b1 2 FP  \ue0b4"])
        rendered = inbox.render_line(rows[0], 0, 36)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;2;180;30;36m"), 2)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;2;88;88;88m"), 1)
        self.assertIn("\033[38;2;88;88;88;48;2;180;30;36m\ue0b0", rendered)
        self.assertIn("\033[38;2;255;180;185;48;2;180;30;36m\ue0b1", rendered)
        self.assertEqual(len(inbox.sender_rows(counts, 14, set())), 2)

    def test_mailbox_totals_exclude_sent_copies_and_use_local_day_bounds(self):
        now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
        responses = [
            {"totalItemCount": 42}, {"value": [{"totalItemCount": 3}]}, {"id": "sent-folder"},
            {"value": [{"id": "received"}], "@odata.nextLink": inbox.GRAPH + "/next"},
            {"value": [{"id": "another"}]}, {"value": [{"id": "sent"}]},
        ]
        with patch.object(inbox, "read_json", side_effect=responses) as read:
            self.assertEqual(inbox.mailbox_counts(now, "token", 20), (42, 3, 2, 1))
        requests = [urlsplit(call.args[0]) for call in read.call_args_list]
        self.assertEqual(requests[3].path, "/v1.0/me/messages")
        received = parse_qs(requests[3].query)["$filter"][0]
        self.assertIn("receivedDateTime ge ", received)
        self.assertIn("receivedDateTime lt ", received)
        self.assertIn("parentFolderId ne 'sent-folder'", received)
        self.assertEqual(requests[5].path, "/v1.0/me/mailFolders/sentitems/messages")
        self.assertIn("sentDateTime ge ", parse_qs(requests[5].query)["$filter"][0])

    def test_summary_keeps_all_numbers_in_a_narrow_pane(self):
        lines = inbox.lines_for((42, None, 0, 9), {}, None, 14)
        self.assertEqual([line.strip() for line in lines], ["✉️ 42", "🚧 —", "⬇️ 0", "⬆️ 9"])

    def test_corner_graphics_leaves_a_straight_text_fallback(self):
        rows = inbox.summary_rows((42, 3, 11, 5), 36)
        with patch.object(inbox, "draw") as draw:
            inbox.draw_inbox(rows, 8)
        fallback = draw.call_args.args[0]
        self.assertEqual([row.spans[0] for row in fallback], [(" ", None), (" ", None)])
        self.assertEqual([row.spans[-1] for row in fallback], [(" ", None), (" ", None)])
        self.assertEqual([str(row) for row in fallback], [str(row) for row in rows])
        graphics = draw.call_args.kwargs["graphics"]
        self.assertIn("\033[1;1H\033_Ga=T,", graphics)
        self.assertIn("\033[1;19H\033_Ga=T,", graphics)
        left, right = [
            zlib.decompress(base64.b64decode(command.split(";", 1)[1].split("\033\\", 1)[0]))
            for command in graphics.split("a=T,")[1:]
        ]
        for strip, rgb, edge in ((left, (184, 23, 89), 0), (right, (143, 18, 72), 15)):
            self.assertEqual(len(strip), 16 * 48 * 4)
            for y, alpha in ((0, 0), (24, 128), (47, 0)):
                offset = (16 * y + edge) * 4
                self.assertEqual(strip[offset:offset + 4], bytes((*rgb, alpha)))

