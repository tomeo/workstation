"""Offline rendering and navigation checks for the combined webar pane."""

from datetime import date, datetime, timezone
import unittest

import dashboard
import fit


class DashboardTests(unittest.TestCase):
    def test_boarding_shows_date_and_countdown_including_unknown_and_past_dates(self):
        rows = dashboard.boarding_lines([
            ("on", date(2027, 1, 4), "Alex"), ("off", date(2026, 12, 29), "Sam"),
            ("on", None, "Morgan"),
        ], None, 34, date(2026, 12, 30))
        text = "\n".join(rows)
        self.assertIn("Jan 04 2027 · 5d", text)
        self.assertIn("Dec 29 · 1d ago", text)
        self.assertIn("Date unknown", text)
        self.assertTrue(all(fit.cells(row) <= 34 for row in rows))

    def test_prs_are_listed_without_summary_counts(self):
        view = dashboard.Dashboard()
        view.pulls.value = [{"repo": "workstation", "number": 5, "author": "example",
                            "title": "Review changes", "needs_review": True}]
        rows, _ = view.rows(datetime.now(timezone.utc), 45, {}, False)
        title = rows.index("PRs")
        self.assertIn("Review changes", rows[title + 1])
        self.assertNotIn("🔀", "\n".join(rows))
        self.assertNotIn("👀", "\n".join(rows))

    def test_scrolling_clamps_to_the_document_even_after_resize(self):
        rows = [str(i) for i in range(15)]
        visible, offset, _ = dashboard.viewport(rows, 5, 0, "\x1b[<65;4;3M")
        self.assertEqual((visible[0], offset), ("3", 3))
        visible, offset, _ = dashboard.viewport(rows, 5, offset, "\x1b[F")
        self.assertEqual((visible[-2], offset), ("14", 11))
        self.assertEqual(dashboard.viewport(rows, 20, offset, "")[0], rows)
