"""Read terminal cell dimensions and preserve keyboard input."""

from contextlib import contextmanager
import os
import re
import sys

_SIZE_REPORT = re.compile(r"\x1b\[(?:6;(\d+);(\d+)|48;(\d+);(\d+);(\d+);(\d+))t")
_INCOMPLETE = re.compile(r"\x1b(?:\[[<0-9;]*)?$")


class CellGeometry:
    def __init__(self):
        self.size = None
        self.pending = ""

    def update(self, keys):
        keys = self.pending + keys
        self.pending = ""
        if partial := _INCOMPLETE.search(keys):
            self.pending = partial.group()[-64:]
            keys = keys[:partial.start()]
        return _SIZE_REPORT.sub(self._report, keys)

    def _report(self, match):
        height, width, rows, columns, total_height, total_width = match.groups()
        try:
            if height is not None:
                cell = (int(width), int(height))
            else:
                cell = (int(total_width) / int(columns), int(total_height) / int(rows))
            if all(1 <= value <= 512 for value in cell):
                self.size = cell
        except (ValueError, ZeroDivisionError):
            pass
        return ""


@contextmanager
def terminal_input(enabled=True):
    """Request an initial size plus resize notifications in an interactive pane."""
    previous = None
    interactive = enabled and sys.stdin.isatty() and sys.stdout.isatty()
    if interactive and os.name != "nt":
        import termios
        import tty
        previous = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)
    try:
        if interactive:
            sys.stdout.write("\033[?2048h\033[16t")
            sys.stdout.flush()
        yield
    finally:
        if previous is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, previous)
        if interactive:
            sys.stdout.write("\033[?2048l")
            sys.stdout.flush()


def read_keys():
    if not sys.stdin.isatty():
        return ""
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
    if select.select([sys.stdin], [], [], 0)[0]:
        return os.read(sys.stdin.fileno(), 4096).decode("ascii", "ignore")
    return ""
