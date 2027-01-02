"""Reusable rounded surfaces behind content rendered on the terminal grid."""

from dataclasses import dataclass, replace
from functools import lru_cache
from math import ceil
from typing import ClassVar

import fit
from badges import CELL_HEIGHT, CELL_WIDTH, DARK_TEXT, StyledRow, TagRow, capsule, draw_rgba
from panel import ColoredLine
from tabler_icons import paint_email_icons

CARD_BACKGROUND = (61, 83, 94)
# Kitty draws negative layers below glyphs, and this range also sits behind
# ANSI cell backgrounds so that colored badge segments stay in front.
BEHIND_CELL_BACKGROUNDS = -1_073_741_825
CARD_INSET = 1
INNER_BACKGROUND = (31, 46, 57)
TITLE_BACKGROUND = (131, 158, 177)
COUNT_BACKGROUND = (37, 61, 77)
ATTENTION_BACKGROUND = (104, 67, 26)
LIGHT_CARD_TEXT = (236, 245, 247)
CARD_TEXT = "38;2;" + ";".join(map(str, LIGHT_CARD_TEXT))
CARD_WARNING_TEXT = "38;2;255;224;168"
TITLE_PADDING = 8
TITLE_EDGE_INSET = 4
CONTENT_PADDING = 12
PADDING_TOLERANCE = 2
TAG_VERTICAL_PADDING = 6
TITLE_ROW = 1


@lru_cache(maxsize=64)
def luminance(color):
    channels = [component / 255 for component in color]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
              for value in channels]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast_ratio(a, b):
    dark, light = sorted((luminance(a), luminance(b)))
    return (light + 0.05) / (dark + 0.05)


def title_foreground(background):
    if background == ATTENTION_BACKGROUND:
        return CARD_WARNING_TEXT
    ink = max((DARK_TEXT, LIGHT_CARD_TEXT), key=lambda color: contrast_ratio(color, background))
    return "38;2;" + ";".join(map(str, ink))


@dataclass(frozen=True)
class CardTitle:
    parts: tuple
    icons: bool = False
    cell_size: tuple | None = None
    right_start: int | None = None
    row_index: ClassVar[int] = TITLE_ROW
    vertical_padding: ClassVar[int] = TITLE_PADDING

    @property
    def start(self):
        return self.row_index * CELL_HEIGHT - self.vertical_padding

    @property
    def end(self):
        return (self.row_index + 1) * CELL_HEIGHT + self.vertical_padding

    def row(self, *, colors=False):
        spans = []
        for part, (label, color) in enumerate(self.parts):
            if part:
                spans.append((" ", None))
            emphasized = part == 0 or (self.right_start is not None and part >= self.right_start)
            foreground = title_foreground(color)
            style = "1;" + foreground if emphasized else foreground
            if colors:
                style += ";48;2;" + ";".join(map(str, color))
            spans.append((label, style))
        return StyledRow(spans)

    def paint(self, pixels, width, first_row):
        bands = []
        boundary = 0
        for part, (label, color) in enumerate(self.parts):
            if part:
                bands.append((boundary, bytes(color), part == self.right_start))
                boundary += CELL_WIDTH
            boundary += fit.cells(label) * CELL_WIDTH
        first_pixel = first_row * CELL_HEIGHT
        last_pixel = min(self.end, first_pixel + len(pixels) // (width * 4))
        half = (self.end - self.start) / 2
        for y in range(max(first_pixel, self.start), last_pixel):
            current, start = bytes(self.parts[0][1]), 0
            tip = round(CELL_WIDTH * (1 - abs((y - self.start + 0.5) / half - 1)))
            for boundary, next_color, reverse in bands:
                end = boundary + (CELL_WIDTH - tip if reverse else tip)
                for x in range(start, end):
                    offset = ((y - first_pixel) * width + x) * 4
                    pixels[offset:offset + 3] = current
                start, current = end, next_color
            for x in range(start, width):
                offset = ((y - first_pixel) * width + x) * 4
                pixels[offset:offset + 3] = current


def pad_powerline(parts, width):
    """Add one cell on both sides of painted dividers when the labels fit."""
    spare = width - sum(fit.cells(label) for label, _ in parts) - len(parts) + 1
    padded = list(parts)
    for index, ((_, left_color), (right, right_color)) in enumerate(zip(parts, parts[1:])):
        if left_color != right_color and spare >= 2:
            padded_left, _ = padded[index]
            padded[index] = (padded_left + " ", left_color)
            padded[index + 1] = (" " + right, right_color)
            spare -= 2
    return tuple(padded)


def card_title(title, width, parts=(), *, icons=False, cell_size=None, right=0,
               background=TITLE_BACKGROUND, inset=CARD_INSET):
    """Build a full-width header with optional colored segments."""
    label = " " * inset + title[:max(0, width - inset)]
    required = fit.cells(label) + sum(1 + fit.cells(value) for value, _ in parts)
    if parts and required <= width:
        (label, _), *segments = pad_powerline(((label, background), *parts), width)
        spare = width - fit.cells(label) - sum(1 + fit.cells(value) for value, _ in segments)
        if right:
            left = len(segments) - right
            values = [value for value, _ in segments]
            right_inset = min(inset, spare)
            values[-1] += " " * right_inset
            spare -= right_inset
            if left:
                values[left - 1] += " " * spare
            else:
                label += " " * spare
            padded_segments = tuple((value, color) for value, (_, color) in zip(values, segments))
            return CardTitle(((label, background), *padded_segments), icons, cell_size, left + 1)
        return CardTitle(((label, background), *segments), icons, cell_size)
    return CardTitle(((label, background),), cell_size=cell_size)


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
        row_start = self.title.row_index * CELL_HEIGHT
        stride = pixel_width * 4
        top = stride * max(0, self.title.start - row_start)
        bottom = stride * min(CELL_HEIGHT, self.title.end - row_start)
        pixels[:top] = bytes(top)
        pixels[bottom:] = bytes(len(pixels) - bottom)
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

    def rgba(self):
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
        return pixels

    def render(self, image_id):
        return draw_rgba(self.rgba(), self.width, self.visible_rows or self.height, self.position, image_id,
                         column=self.column, layer=self.layer)


@dataclass(frozen=True)
class TagBackground:
    """Paint an entire row of inset capsules behind the native text."""

    position: int
    width: int
    fills: tuple
    column: int = 0
    first_row: int = 0
    visible_rows: int = 0
    layer: ClassVar[int] = BEHIND_CELL_BACKGROUNDS

    height: ClassVar[int] = 3
    vertical_inset: ClassVar[int] = CELL_HEIGHT - TAG_VERTICAL_PADDING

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
        stride = self.width * CELL_WIDTH * 4
        rows = self.visible_rows or self.height
        pixels = bytearray(stride * rows * CELL_HEIGHT)
        for column, width, color in self.fills:
            tag = RoundedCard(1, width, self.height, color, top=self.vertical_inset,
                              bottom=self.vertical_inset, radius=15, first_row=self.first_row,
                              visible_rows=rows).rgba()
            row_bytes = width * CELL_WIDTH * 4
            for row in range(rows * CELL_HEIGHT):
                start = row * stride + column * CELL_WIDTH * 4
                pixels[start:start + row_bytes] = tag[row * row_bytes:(row + 1) * row_bytes]
        return draw_rgba(pixels, self.width, rows, self.position, image_id, column=self.column, layer=self.layer)


@dataclass(frozen=True)
class TitleStrip(CardTitle):
    """Use the title renderer on a single row without allocating card body space."""

    vertical_padding: ClassVar[int] = 4

    @classmethod
    def from_title(cls, title):
        return cls(title.parts, icons=title.icons, cell_size=title.cell_size, right_start=title.right_start)

    def layout(self, width):
        rows = ["", self.row(), ""]
        if width < 4:
            return rows, []
        surface = RoundedCard(1, width, len(rows), self.parts[0][1], top=self.start,
                              bottom=len(rows) * CELL_HEIGHT - self.end, radius=8, title=self)
        blocks = [surface]
        if self.icons:
            blocks.append(TitleIcons(1 + self.row_index, width, self))
        return rows, blocks


def card_section(rows, blocks, width, *, color=CARD_BACKGROUND, inner=False, title=None):
    """Wrap native text and optional child graphics in a rounded card."""
    if width < 4 or (not rows and not title):
        return rows, blocks
    occupied = [index for index, row in enumerate(rows) if row]
    if not occupied and not title:
        return rows, blocks

    content_top = occupied[0] * CELL_HEIGHT if occupied else 0
    content_bottom = (occupied[-1] + 1) * CELL_HEIGHT if occupied else 0
    for index in occupied:
        if isinstance(rows[index], TagRow):
            content_top = min(content_top, index * CELL_HEIGHT - TAG_VERTICAL_PADDING)
            content_bottom = max(content_bottom, (index + 1) * CELL_HEIGHT + TAG_VERTICAL_PADDING)
    nested = [block for block in blocks if isinstance(block, RoundedCard)]
    for block in nested:
        start = (block.position - 1) * CELL_HEIGHT
        content_top = min(content_top, start + block.top)
        content_bottom = max(content_bottom, start + block.height * CELL_HEIGHT - block.bottom)

    if title:
        body = [""] * TITLE_ROW + [title.row()]
        if content_bottom:
            # A small rounding difference should not cost a whole terminal row.
            gap = title.end + CONTENT_PADDING - PADDING_TOLERANCE - (len(body) * CELL_HEIGHT + content_top)
            body.extend([""] * max(0, ceil(gap / CELL_HEIGHT)))
    else:
        body = [""] if rows and rows[0] else []
    content_offset = len(body)
    tag_backgrounds = []
    for row in rows:
        if isinstance(row, TagRow):
            tag_width = max(column + cells for column, cells, _ in row.fills)
            tag_backgrounds.append(TagBackground(len(body), tag_width, row.fills, column=CARD_INSET))
        if not row:
            body.append("")
        elif isinstance(row, StyledRow):
            body.append(StyledRow([(" " * CARD_INSET, None), *row.spans]))
        elif isinstance(row, ColoredLine):
            indent = [(" " * CARD_INSET, None)]
            if row.badge and ";48;2;" in row.badge_color:
                badge = capsule(row.badge, row.badge_color.rsplit(";48;2;", 1)[1])
                body.append(StyledRow(indent + badge + [(row[len(row.badge):], row.color)]))
            else:
                body.append(StyledRow(indent + [(row, row.color)]))
        else:
            color_code = CARD_WARNING_TEXT if row.startswith("!") else CARD_TEXT
            body.append(StyledRow([(" " * CARD_INSET, None), (row, color_code)]))
    children = [replace(block.shifted(content_offset), column=block.column + CARD_INSET)
                for block in blocks]
    children.extend(tag_backgrounds)
    content_start = content_offset * CELL_HEIGHT + content_top
    top = title.start + TITLE_EDGE_INSET if title else content_start - CONTENT_PADDING
    # Match the bottom inset to the space above the body after terminal-row alignment.
    padding = content_start - title.end if title and content_bottom else CONTENT_PADDING
    bottom = (content_offset * CELL_HEIGHT + content_bottom + padding
              if content_bottom else title.end)
    # Reserve whole terminal rows for fractional padding; neighboring cards can share the blank row.
    body.extend([""] * max(0, ceil(bottom / CELL_HEIGHT) - len(body)))
    surfaces = [*nested, *tag_backgrounds]
    layer = min((block.layer - 1 for block in surfaces), default=BEHIND_CELL_BACKGROUNDS)
    surface = RoundedCard(1, width, len(body), color, top=top,
                          bottom=len(body) * CELL_HEIGHT - bottom,
                          radius=10 if inner else 14,
                          layer=layer, title=title)
    if title and title.icons:
        children.append(TitleIcons(1 + TITLE_ROW, width, title))
    return body, [surface, *children]


def card_stack(groups, width, *, title, item_titles):
    """Stack independent cards below a standalone section heading."""
    rows, blocks = TitleStrip.from_title(title).layout(width)
    for index, group in enumerate(groups):
        if not group:
            continue
        item_title = item_titles[index] if item_titles else None
        if width < 4:
            if item_title:
                rows.append(item_title.row())
            rows.extend(group)
            continue
        body, surfaces = card_section(group, [], width,
                                      color=INNER_BACKGROUND, inner=True, title=item_title)
        append_card(rows, blocks, body, surfaces)
    return rows, blocks


def append_card(rows, blocks, body, surfaces, *, gap=None):
    """Stack cards and optionally align the gap between their painted edges."""
    previous_index = next((index for index in range(len(blocks) - 1, -1, -1)
                           if isinstance(blocks[index], RoundedCard) and blocks[index].column == 0), None)
    previous = blocks[previous_index] if previous_index is not None else None
    first = surfaces[0] if surfaces else None
    shared_gap = 0
    if (previous and isinstance(first, RoundedCard) and rows and body
            and not rows[-1] and not body[0]
            and previous.position + previous.height - 1 == len(rows)
            and previous.bottom + first.top >= CELL_HEIGHT):
        shared_gap = 1
    offset = len(rows) - shared_gap
    if gap is not None and previous and isinstance(first, RoundedCard):
        origin = (previous.position - 1) * CELL_HEIGHT
        edge = origin + previous.height * CELL_HEIGHT - previous.bottom
        next_edge = (offset + first.position - 1) * CELL_HEIGHT + first.top
        extra_rows = max(0, ceil((gap + edge - next_edge) / CELL_HEIGHT))
        rows.extend([""] * extra_rows)
        offset += extra_rows
        # Extend the preceding background into any part of the spacer row left over.
        bottom_edge = next_edge + extra_rows * CELL_HEIGHT - gap - origin
        height = ceil(bottom_edge / CELL_HEIGHT)
        blocks[previous_index] = replace(previous, height=height, bottom=height * CELL_HEIGHT - bottom_edge)
    rows.extend(body[shared_gap:])
    blocks.extend(block.shifted(offset) for block in surfaces)
