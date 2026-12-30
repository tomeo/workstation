"""Test cell measurements and icon aspect correction without a real TTY."""

import unittest

from tabler_icons import icon_dimensions
from terminal_cells import CellGeometry


class CellTests(unittest.TestCase):
    def test_size_reply_can_be_split_without_losing_scroll_input(self):
        geometry = CellGeometry()
        self.assertEqual(geometry.update("j\x1b[6;"), "j")
        self.assertEqual(geometry.update("18;9t\x1b[B"), "\x1b[B")
        self.assertEqual(geometry.size, (9, 18))
        self.assertEqual(geometry.update("\x1b[48;40;100;800;1100tk"), "k")
        self.assertEqual(geometry.size, (11, 20))
        self.assertEqual(geometry.update("\x1b[48;0;0;0;0t"), "")
        self.assertEqual(geometry.size, (11, 20))

    def test_image_space_is_corrected_for_narrow_and_wide_cells(self):
        for geometry in ((9, 18), (14, 20), (8, 23), (16, 24)):
            width, height = icon_dimensions(16, 24, 32, geometry)
            shown_width = width * geometry[0] / 16
            shown_height = height * geometry[1] / 24
            self.assertLess(abs(shown_width - shown_height), 0.8)
            self.assertLessEqual(width, 30)
        self.assertEqual(icon_dimensions(16, 24, 32, None), (24, 18))
