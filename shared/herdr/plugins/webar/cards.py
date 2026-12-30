"""Reusable rounded surfaces behind content rendered on the terminal grid."""

from dataclasses import dataclass, replace

import fit
from badges import CELL_HEIGHT, CELL_WIDTH, StyledRow, capsule, draw_rgba
from panel import ColoredLine
from tabler_icons import paint_email_icons

CARD_BACKGROUND = (70, 97, 106)  # Cool grey-blue for the workstation's Solarized theme.
# Kitty draws negative layers below glyphs, and this range also sits behind
# ANSI cell backgrounds so that colored badge segments stay in front.
BEHIND_CELL_BACKGROUNDS = -1_073_741_825
CARD_INSET = 1
INNER_BACKGROUND = (52, 73, 82)
TITLE_BACKGROUND = (37, 61, 70)
TITLE_PADDING = 8
TITLE_ROW = 1
TITLE_BAR_TOP = TITLE_ROW * CELL_HEIGHT - TITLE_PADDING
TITLE_BAR_END = (TITLE_ROW + 1) * CELL_HEIGHT + TITLE_PADDING
TITLE_CARD_EDGE = CELL_HEIGHT - TITLE_PADDING


@dataclass(frozen=True)
class CardTitle:
    parts: tuple
    icons: bool = False
    cell_size: tuple | None = None
    continuation: tuple = ()

    @property
    def lines(self):
        return self.parts, *self.continuation

    @property
    def end(self):
        return TITLE_BAR_END + len(self.continuation) * CELL_HEIGHT

    def row(self, index=0, *, colors=False):
        spans = []
        for part, (label, color) in enumerate(self.lines[index]):
            if part:
                spans.append((" ", None))
            style = "1;38;2;244;248;250" if part == 0 else "38;2;236;245;247"
            if colors:
                style += ";48;2;" + ";".join(map(str, color))
            spans.append((label, style))
        return StyledRow(spans)

    def paint(self, pixels, width, first_row):
        first_pixel = first_row * CELL_HEIGHT
        last_pixel = first_pixel + len(pixels) // (width * 4)
        for index, parts in enumerate(self.lines):
            start_y = TITLE_BAR_TOP if index == 0 else (TITLE_ROW + index) * CELL_HEIGHT
            end_y = self.end if index == len(self.continuation) else (TITLE_ROW + index + 1) * CELL_HEIGHT
            bands = []
            boundary = 0
            for part, (label, color) in enumerate(parts):
                if part:
                    bands.append((boundary, bytes(color)))
                    boundary += CELL_WIDTH
                boundary += fit.cells(label) * CELL_WIDTH
            half = (end_y - start_y) / 2
            for y in range(max(first_pixel, start_y), min(last_pixel, end_y)):
                current, start = bytes(parts[0][1]), 0
                tip = round(CELL_WIDTH * (1 - abs((y - start_y + 0.5) / half - 1)))
                for boundary, next_color in bands:
                    end = boundary + tip
                    for x in range(start, end):
                        offset = ((y - first_pixel) * width + x) * 4
                        pixels[offset:offset + 3] = current
                    start, current = end, next_color
                for x in range(start, width):
                    offset = ((y - first_pixel) * width + x) * 4
                    pixels[offset:offset + 3] = current


def card_title(title, width, parts=(), *, icons=False, cell_size=None):
    """Build a full-width header and keep a compact variant for crowded counters."""
    label = "  " + title[:max(0, width - 2)]
    required = fit.cells(label) + sum(1 + fit.cells(value) for value, _ in parts)
    if parts and required <= width:
        spare = width - required
        if spare > len(parts):
            label += " "
        values = tuple((" " * (index < spare) + value, color)
                       for index, (value, color) in enumerate(parts))
        return CardTitle(((label, TITLE_BACKGROUND), *values), icons, cell_size)
    return CardTitle(((label, TITLE_BACKGROUND),))


def wrapped_card_title(parts, width):
    """Keep identifiers whole whenever possible and wrap them without truncation."""
    lines, line, used = [], [], 0
    for label, color in parts:
        if not label:
            continue
        while label:
            prefix = 2 if line else 1
            cells = fit.cells(label)
            if line and used + prefix + cells > width:
                lines.append(tuple(line))
                line, used = [], 0
                continue
            shown, label = fit.split_cells(label, max(2, width - used - prefix))
            line.append((" " + shown, color))
            used += prefix + fit.cells(shown)
            if label:
                lines.append(tuple(line))
                line, used = [], 0
    if line:
        lines.append(tuple(line))
    return CardTitle(lines[0], continuation=tuple(lines[1:]))


@dataclass(frozen=True)
class TitleIcons:
    position: int
    width: int
    title: CardTitle
    column: int = 0

    @property
    def frame_key(self):
        return self

    def shifted(self, offset):
        return replace(self, position=self.position + offset)

    def visible(self, offset, height):
        if offset < self.position <= offset + height:
            return self.shifted(-offset)
        return None

    def render(self, image_id):
        pixel_width = self.width * CELL_WIDTH
        pixels = bytearray(pixel_width * CELL_HEIGHT * 4)
        paint_email_icons(pixels, pixel_width, (self.title.row(colors=True),),
                          CELL_WIDTH, CELL_HEIGHT, cell_size=self.title.cell_size, first_row=0)
        return draw_rgba(pixels, self.width, 1, self.position, image_id, column=self.column)


@dataclass(frozen=True)
class RoundedCard:
    position: int
    width: int
    height: int
    color: tuple
    column: int = 0
    top: int = 4
    bottom: int = 4
    radius: int = 14
    layer: int = BEHIND_CELL_BACKGROUNDS
    first_row: int = 0
    visible_rows: int = 0
    title: CardTitle | None = None

    @property
    def frame_key(self):
        return self

    def shifted(self, offset):
        return replace(self, position=self.position + offset)

    def visible(self, offset, height):
        start = max(self.position, offset + 1)
        end = min(self.position + self.height, offset + height + 1)
        if start < end:
            return replace(self, position=start - offset, first_row=start - self.position,
                           visible_rows=end - start)
        return None

    def render(self, image_id):
        width = self.width * CELL_WIDTH
        height = self.height * CELL_HEIGHT
        top, bottom = self.top, height - self.bottom
        radius = min(self.radius, (bottom - top) // 2)
        rows = self.visible_rows or self.height
        pixels = bytearray()
        rgb = bytes(self.color)
        opaque = rgb + b"\xff"
        for y in range(self.first_row * CELL_HEIGHT, (self.first_row + rows) * CELL_HEIGHT):
            if not top <= y < bottom:
                pixels.extend(bytes(width * 4))
                continue
            dy = max(0, radius - min(y - top, bottom - 1 - y))
            if dy == 0:
                pixels.extend(opaque * width)
                continue
            edge = bytearray()
            for x in range(radius):
                distance = ((radius - x) ** 2 + dy ** 2) ** 0.5
                alpha = round(255 * max(0, min(1, radius + 0.5 - distance)))
                edge.extend(rgb + bytes([alpha]))
            pixels.extend(edge)
            pixels.extend(opaque * (width - 2 * radius))
            for x in range(radius - 1, -1, -1):
                pixels.extend(edge[x * 4:(x + 1) * 4])
        if self.title and self.first_row * CELL_HEIGHT < self.title.end:
            self.title.paint(pixels, width, self.first_row)
        return draw_rgba(pixels, self.width, rows, self.position, image_id,
                         column=self.column, layer=self.layer)


def card_section(rows, blocks, width, *, color=CARD_BACKGROUND, inner=False, title=None):
    """Wrap native text and optional child graphics in a rounded card."""
    if width < 4 or (not rows and not title):
        return rows, blocks
    bottom = int(bool(rows[-1])) if rows else int(bool(title))
    if title:
        body = [""] * TITLE_ROW + [title.row(index) for index in range(len(title.lines))]
        if rows and rows[0]:
            body.append("")
    else:
        body = [""] if rows and rows[0] else []
    top = len(body)
    for row in rows:
        if not row:
            body.append("")
        elif isinstance(row, StyledRow):
            body.append(StyledRow([(" " * CARD_INSET, None), *row.spans]))
        elif isinstance(row, ColoredLine):
            inset = [(" " * CARD_INSET, None)]
            if row.badge and ";48;2;" in row.badge_color:
                badge = capsule(row.badge, row.badge_color.rsplit(";48;2;", 1)[1])
                body.append(StyledRow(inset + badge + [(row[len(row.badge):], row.color)]))
            else:
                body.append(StyledRow(inset + [(row, row.color)]))
        else:
            color_code = "33" if row.startswith("!") else None
            body.append(StyledRow([(" " * CARD_INSET, None), (row, color_code)]))
    body.extend([""] * bottom)
    if inner:
        surface = RoundedCard(1, width, len(body), color, top=TITLE_BAR_TOP if title else 15,
                              bottom=15, radius=10, title=title)
    else:
        nested = any(isinstance(block, RoundedCard) for block in blocks)
        edge = TITLE_CARD_EDGE if title else 4
        surface = RoundedCard(1, width, len(body), color, top=edge, bottom=edge,
                              layer=BEHIND_CELL_BACKGROUNDS - int(nested), title=title)
    children = [replace(block.shifted(top), column=block.column + CARD_INSET) for block in blocks]
    if title and title.icons:
        children.append(TitleIcons(1 + TITLE_ROW, width, title))
    return body, [surface, *children]


def card_stack(groups, width, *, title=None, item_titles=None):
    """Compose a common surface and one smaller rounded card per group."""
    rows, blocks = [], []
    for index, group in enumerate(groups):
        if not group:
            continue
        item_title = item_titles[index] if item_titles else None
        if width < 8:
            if item_title:
                rows.extend(item_title.row(i) for i in range(len(item_title.lines)))
            rows.extend(group)
            continue
        body, surfaces = card_section(group, [], width - 2 * CARD_INSET,
                                      color=INNER_BACKGROUND, inner=True, title=item_title)
        shared_gap = bool(rows and not rows[-1] and not body[0])
        offset = len(rows) - int(shared_gap)
        rows.extend(body[int(shared_gap):])
        blocks.extend(block.shifted(offset) for block in surfaces)
    if title and blocks:
        # The final inner card shares the outer card's last grid row.
        blocks[-1] = replace(blocks[-1], bottom=TITLE_CARD_EDGE + TITLE_PADDING)
    return card_section(rows, blocks, width, title=title)
