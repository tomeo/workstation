"""Offline checks for the E-mail pane and its Graph Inbox query."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

import inbox
from panel import styled_line


class InboxTests(unittest.TestCase):
    def test_counts_messages_across_pages_and_only_draws_positive_counts(self):
        credentials = SimpleNamespace(returncode=0, stdout="test-token")
        message = {"from": {"emailAddress": {"address": "Sender@example.com"}}}
        next_page = inbox.GRAPH + "/next"
        responses = [{"mail": "test@example.com"},
                     {"value": [message], "@odata.nextLink": next_page},
                     {"value": [message]}]
        senders = {"One": "sender@example.com", "Two": "another@example.com"}
        with patch.object(inbox.subprocess, "run", return_value=credentials), \
                patch.object(inbox, "configured_account", return_value="test@example.com"), \
                patch.object(inbox, "read_json", side_effect=responses) as read:
            counts = inbox.fetch_inbox_counts(senders)
        self.assertIn("/me/mailFolders/inbox/messages?", read.call_args_list[1].args[0])
        self.assertEqual(read.call_args_list[2].args[0], next_page)
        self.assertEqual(counts, {"One": 2, "Two": 0})
        line, = inbox.lines_for(counts, None)
        self.assertEqual(line, "2 One")
        self.assertTrue(styled_line(line, 0, 36).startswith("\033[1;37;48;5;240m 2 \033[0m"))
        self.assertEqual(inbox.lines_for(counts, "Inbox unavailable")[0], "! Inbox stale")

