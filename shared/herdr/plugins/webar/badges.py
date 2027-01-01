"""Shared terminal badge formatting and Kitty graphics backgrounds."""

import base64
import zlib

import fit
from panel import styled_line

POWERLINE_TRIANGLE = "\ue0b0"
POWERLINE_CHEVRON = "\ue0b1"
OK_GREEN = "33;114;73"
WARNING_AMBER = "143;83;22"
ISSUE_RED = "180;30;36"
MUTED_PURPLE = "88;60;96"
PROJECT_BLUE = "53;68;103"
ROOMY_TAG_PADDING = 6


class StyledRow(str):
    """One row of styled spans, with plain text for the fitter."""

    def __new__(cls, spans):
        row = super().__new__(cls, "".join(label for label, _ in spans))
        row.spans = tuple(spans)
        return row


class TagRow(StyledRow):
    """Native tag labels with their backgrounds painted separately."""

    def __new__(cls, spans, fills, extension=0):
        row = super().__new__(cls, spans)
        row.fills = tuple(fills)
        row.extension = extension
        return row


def render_line(line, index, width):
    if isinstance(line, StyledRow):
        return "".join(f"\033[{color}m{label}\033[0m" if color else label
                       for label, color in line.spans)
    return styled_line(line, index, width)


def badge_color(background, foreground="255;255;255"):
    return f"1;38;2;{foreground};48;2;{background}"


def capsule(label, background, *, foreground="255;255;255"):
    cap_color = f"38;2;{background}"
    return [("\ue0b6", cap_color), (label, badge_color(background, foreground)), ("\ue0b4", cap_color)]


def badge_strip(items):
    spans = []
    for label, background in items:
        if spans:
            spans.append((" ", None))
        spans.extend(capsule(label, background))
    return StyledRow(spans)


def transition(left, right, *, chevron="255;180;185"):
    if right == left:
        return POWERLINE_CHEVRON, f"38;2;{chevron};48;2;{right}"
    return POWERLINE_TRIANGLE, f"38;2;{left};48;2;{right}"


def powerline(items, *, padding=" "):
    """Join colored segments with a Powerline arrow and rounded end caps."""
    first, first_color = items[0]
    spans = capsule(padding + first + padding, first_color)[:-1]
    previous = first_color
    for label, color in items[1:]:
        spans.extend([transition(previous, color), (padding + label + padding, badge_color(color))])
        previous = color
    spans.append(("\ue0b4", f"38;2;{previous}"))
    return spans


def badge_cells(spans):
    """Count the display cells, including the Powerline private-use glyphs."""
    glyphs = {"\ue0b6", "\ue0b4", POWERLINE_TRIANGLE, POWERLINE_CHEVRON}
    return sum(1 if text in glyphs else fit.cells(text) for text, _ in spans)


def tag_cloud(items, width, *, foreground="255;255;255", padded=False, roomy=False):
    """Pack separate rounded tags into whole rows without splitting a tag."""
    rows, spans, fills, used = [], [], [], 0
    padded = (padded or roomy) and width >= 3
    extension = ROOMY_TAG_PADDING if roomy and padded else 0
    for label, color in items:
        label = label.strip()
        if not label:
            continue
        if width < 3:
            tag = [(fit.split_cells(label, width)[0], badge_color(color, foreground))]
        elif roomy and fit.cells(label) + 6 <= width:
            tag = capsule(f"  {label}  ", color, foreground=foreground)
        elif fit.cells(label) + 4 <= width:
            tag = capsule(f" {label} ", color, foreground=foreground)
        elif fit.cells(label) + 2 <= width:
            tag = capsule(label, color, foreground=foreground)
        else:
            shown = fit.split_cells(label, width - 3)[0]
            tag = capsule(shown + "…", color, foreground=foreground)
        cells = badge_cells(tag)
        if spans and used + 1 + cells > width:
            rows.append(TagRow(spans, fills, extension) if padded else StyledRow(spans))
            spans, fills, used = [], [], 0
        if spans:
            spans.append((" ", None))
            used += 1
        if padded:
            fills.append((used, cells, tuple(map(int, color.split(";")))))
            spans.extend(((" ", None), (tag[1][0], f"1;38;2;{foreground}"), (" ", None)))
        else:
            spans.extend(tag)
        used += cells
    if spans:
        rows.append(TagRow(spans, fills, extension) if padded else StyledRow(spans))
    if extension and rows:
        return ["", *(row for tag in rows for row in (tag, ""))]
    return rows


BADGE_PADDING = 8
CELL_WIDTH = 16
CELL_HEIGHT = 24


def padded_background(rows, position, image_id, *, top_padding=BADGE_PADDING,
                      bottom_padding=BADGE_PADDING, column=0, overlay=None):
    """Paint fractional-row padding and rounded edges around preserved terminal text."""
    cell_width, cell_height, radius = CELL_WIDTH, CELL_HEIGHT, 10
    palettes, transitions = [], []
    for row in rows:
        colors, dividers = [], {}
        for text, style in row.spans:
            rgb = bytes(map(int, style.rsplit(";48;2;", 1)[-1].removeprefix("38;2;").split(";")))
            if text in (POWERLINE_TRIANGLE, POWERLINE_CHEVRON):
                foreground = bytes(map(int, style.split(";48;2;", 1)[0].removeprefix("38;2;").split(";")))
                dividers[len(colors)] = foreground, text == POWERLINE_CHEVRON
            colors.extend([rgb] * (fit.cells(text) or 1))
        palettes.append(colors)
        transitions.append(dividers)
    columns = len(palettes[0])
    width, height = columns * cell_width, (len(rows) + 2) * cell_height
    top = cell_height - top_padding
    bottom = height - cell_height + bottom_padding
    pixels = bytearray()
    for y in range(height):
        if not top <= y < bottom:
            pixels.extend(bytes(width * 4))
            continue
        row_index = min(len(rows) - 1, max(0, y // cell_height - 1))
        colors, dividers = palettes[row_index], transitions[row_index]
        # Each arrow covers its own text row and any adjoining vertical padding.
        arrow_top = top if row_index == 0 else (row_index + 1) * cell_height
        arrow_bottom = bottom if row_index == len(rows) - 1 else (row_index + 2) * cell_height
        half = (arrow_bottom - arrow_top) / 2
        tip = cell_width * (1 - abs(y + 0.5 - arrow_top - half) / half)
        dy = max(0, radius - min(y - top, bottom - 1 - y))
        text_row = cell_height <= y < height - cell_height
        for x in range(width):
            cell, column_x = divmod(x, cell_width)
            if cell in dividers:
                foreground, chevron = dividers[cell]
                offset = tip - column_x - 0.5
                coverage = 1.3 - abs(offset) if chevron else offset + 0.5
                coverage = max(0, min(1, coverage))
                pixels.extend(round(bg + (fg - bg) * coverage)
                              for fg, bg in zip(foreground, colors[cell]))
                pixels.append(255)
                continue
            edge = min(x, width - 1 - x)
            if text_row and edge >= cell_width:
                pixels.extend(b"\0\0\0\0")
                continue
            dx = max(0, radius - edge)
            distance = (dx * dx + dy * dy) ** 0.5
            alpha = round(255 * max(0, min(1, radius + 0.5 - distance)))
            pixels.extend(colors[cell] + bytes([alpha]))
    if overlay is not None:
        overlay(pixels, width, rows, cell_width, cell_height)
    return draw_rgba(pixels, columns, len(rows) + 2, position, image_id, column=column)


def draw_rgba(pixels, columns, rows, position, image_id, *, column=0, layer=0):
    """Place cell-aligned RGBA pixels relative to the pane's left padding."""
    payload = base64.b64encode(zlib.compress(pixels)).decode("ascii")
    chunks = [payload[i:i + 4096] for i in range(0, len(payload), 4096)]
    width, height = columns * CELL_WIDTH, rows * CELL_HEIGHT
    header = f"a=T,f=32,o=z,s={width},v={height},c={columns},r={rows},i={image_id},C=1,z={layer},"
    return f"\033[{position};{fit.LEFT_PADDING + column + 1}H" + "".join(
        f"\033_G{header if i == 0 else ''}q=2,m={int(i + 1 < len(chunks))};{chunk}\033\\"
        for i, chunk in enumerate(chunks))


