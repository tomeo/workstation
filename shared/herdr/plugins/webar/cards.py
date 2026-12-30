"""Reusable rounded surfaces behind content rendered on the terminal grid."""

from dataclasses import dataclass, replace

from badges import CELL_HEIGHT, CELL_WIDTH, StyledRow, capsule, draw_rgba
from panel import ColoredLine

CARD_BACKGROUND = (70, 97, 106)  # Cool grey-blue for the workstation's Solarized theme.
# Kitty draws negative layers below glyphs, and this range also sits behind
# ANSI cell backgrounds so that colored badge segments stay in front.
BEHIND_CELL_BACKGROUNDS = -1_073_741_825
CARD_INSET = 1
INNER_BACKGROUND = (52, 73, 82)


@dataclass(frozen=True)
class RoundedCard:
    position: int
    width: int
    height: int
    color: tuple
    column: int = 0
    top: int = 4
    bottom: int = 12
    radius: int = 14
    layer: int = BEHIND_CELL_BACKGROUNDS
    first_row: int = 0
    visible_rows: int = 0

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
        radius = self.radius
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
        return draw_rgba(pixels, self.width, rows, self.position, image_id,
                         column=self.column, layer=self.layer)


def card_section(rows, blocks, width, *, color=CARD_BACKGROUND, inner=False):
    """Wrap native text and optional child graphics in a rounded card."""
    if not rows or width < 4:
        return rows, blocks
    top = int(bool(rows[0]))
    bottom = int(bool(rows[-1]))
    body = [""] * top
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
        surface = RoundedCard(1, width, len(body), color, top=15, bottom=15, radius=10)
    else:
        nested = any(isinstance(block, RoundedCard) for block in blocks)
        surface = RoundedCard(1, width, len(body), color, bottom=4 if nested else 12,
                              layer=BEHIND_CELL_BACKGROUNDS - int(nested))
    children = [replace(block.shifted(top), column=block.column + CARD_INSET) for block in blocks]
    return body, [surface, *children]


def card_stack(groups, width):
    """Compose a common surface and one smaller rounded card per group."""
    rows, blocks = [], []
    for group in groups:
        if not group:
            continue
        if width < 8:
            rows.extend(group)
            continue
        body, surfaces = card_section(group, [], width - 2 * CARD_INSET,
                                      color=INNER_BACKGROUND, inner=True)
        shared_gap = bool(rows and not rows[-1] and not body[0])
        offset = len(rows) - int(shared_gap)
        rows.extend(body[int(shared_gap):])
        blocks.extend(block.shifted(offset) for block in surfaces)
    return card_section(rows, blocks, width)
