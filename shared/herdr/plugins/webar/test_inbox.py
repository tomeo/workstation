"""Offline checks for the E-mail pane and its Graph Inbox query."""

from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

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
        self.assertEqual(lines, [" ✉️ 42 · 🚧 3  ", "▀" * 15, " ⬇️ 11 · ⬆️ 5  ", "", " 2 FP "])
        self.assertEqual(inbox.render_line(lines[0], 0, 36),
                         "\033[1;38;2;255;255;255;48;2;184;23;89m ✉️ 42 · 🚧 3  \033[0m")
        self.assertEqual(inbox.render_line(lines[1], 1, 36), "\033[38;2;184;23;89m" + "▀" * 15 + "\033[0m")
        self.assertEqual(inbox.render_line(lines[-1], 4, 36), "\033[1;38;2;255;255;255;48;5;240m 2 FP \033[0m")
        self.assertEqual(inbox.lines_for(summary, counts, "Inbox unavailable", 36)[4], "! Inbox stale")

    def test_sender_badges_are_sorted_and_color_is_configurable(self):
        counts = {"First Person": 2, "Second Person": 10, "Third Person": 0, "Final Person": 2}
        rows = inbox.sender_rows(counts, 36, {"First Person", "Final Person"})
        self.assertEqual(rows, [" 10 SP   2 FP   2 FP "])
        rendered = inbox.render_line(rows[0], 0, 36)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;2;180;30;36m"), 2)
        self.assertEqual(rendered.count("\033[1;38;2;255;255;255;48;5;240m"), 1)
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

