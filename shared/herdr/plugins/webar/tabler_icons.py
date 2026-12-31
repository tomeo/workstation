"""Raster masks derived from Tabler Icons (MIT). See icons/tabler/LICENSE."""

import base64
from functools import lru_cache
import zlib

import fit

ICON_SIZE = 18
FOREGROUND = (255, 247, 251)
ARCHIVE_GREEN = (167, 237, 183)

# The source SVGs are pinned in icons/tabler/README.md.
_MASKS = {
    "mail": (
        "eJxtkE0OQ1AUhc/z8xgIEzP2YC20GzEVqYQnUXsQTSzCHmzFrDV8ckuloj/f5OZ+g5t7DgB2ACsqDm"
        "yLYe0Yy8qUeqKdqVYZztQklXhRJQ2dgGzuvfcVr58z4CIflHKYJnhKd7mYQvotDQEQDNT6sgByMhCN"
        "FMc0RjAoX42twO2IOheKvRkLGhCGWIa1GUfTOQc41zVnNUIeU0gBRNSKcvuwFDeKwNSPFFeF/Sb928"
        "ZXY0+W61sa"
    ),
    "barrier-block": (
        "eJxtUL8vg1EUPe/d9yVdJN+C2az/gTBZCKOxo0lCk46Nya9djDUQgrkDUSSfLzV4bX1R7S4WQ9utTS"
        "iO93yLoWc4Nzn3nptzL+CggH9lBJTRgQTGONJGpbO5Vtpr57xRIcxb7m1u727t0OZDZ0GJgzeSP+R3"
        "nyUYQVI3RR6OTb105oPnJ4igEa3wGGF9MIfVrxuvRH2eYLz5MYsN8tYr1zzCRGs4g3XuP9a8YtuYrL"
        "1PY40HiBOIwRXvX9mJm84S8xJGI1vuMnpo2LuY3XIW2mctDNPMn4W/G1TmosdkSWQ5Ye88oxyCs2rF"
        "LgCLtlI9DdTol4hocfscuSzALzR7Zco="
    ),
    "arrow-big-down": (
        "eJxtzj0KwkAQBeA3myUgbHICy9xCGz2A4jH0COn8g3gDPUJqG7FIG1BIm6tYSJ67JhsVfNXuBzPzgH"
        "9RSNL1Ok3so41IWNOmDkU6QcTMmIwRejHNBtg05ku4F9nTi2gVcwfsGCst/tpzC2yf/lB8ut2ZAQfe"
        "b8dIRGPFqiwmwLQoKy6hA4wfuR/OHyMEtueC14GyGVy5eNcOMOPF1g0vnNmPi3Yk4kB34xpzns+c99"
        "DSD7hdw2G340M9vADjUT5L"
    ),
    "arrow-big-up": (
        "eJxtjjEKwkAQRf/srkogyQksvYVW2qvX8Ap2mgTiDfQIWltICi0DEWxzlRTid6ImKPhY2NnH/JkFXt"
        "jX+cKi3/9RHczImV4NTsXxqMq1YsqTMSdOP8rWoifSq1U9y2DOzDOKl3GuT4tRtW8GHqohrMOCt/w8"
        "BiaX/MYFnEi4K67cACmvxTYQebffIyC6N2FxJmQMxAyNe3cIfCYiCX18Imoea2D9+DIBU99PGbRGui"
        "WVstss0n8OlqvVcqDFX55ANj5U"
    ),
    "square-check": (
        "eJxlUEkOgkAQrBqYEM0wbxA5QeJXjMancOA88BqfYGLCzYNf4eYDaMfByGL1rdLdtYBYgH6yyrkmwL"
        "kqA5n3MkOfE7WUxpoAa0qpgXbQ0xc9tIATS0VSAYpWHNCIASOlsD0QRpqR+agm3StBOjIp9PUS3+T8"
        "2/HMQ55yQjRdUd/liHj2R2FT+I0vE9S9dOQNjOr/DmsplinWSfdctbELBa0aewNQHlpa"
    ),
    "user-plus": (
        "eNpNkLFqAlEQRe+8t6vsE0JI0qy9nZWtHxBCIJZ+R8BmsXB1jWT/QEHSWMXK/EDiH/gBsQ8saQMSdW"
        "/eSt7iLYZhZu7hMoCVqKIqQSlBK4pakLNBzDznoBxpdLgIwwUfbHuSwjIzgMmWUM70sYHvY/PubBoJ"
        "20CbiXMJwu3vdLb/DEu0QuPtcFg1HOY/31kn0LfDSTxIH31HMSseyZxfwd1LxbMHSNm7NDUTVDFmAB"
        "F4368FUnAfr5lG14Lqbo4LUwsw5/7In6ZdpxaTM6srPPNKF5G87lMymvSMRn9XOYWU8ik3TVv+AKl5"
        "Rk0="
    ),
    "user-minus": (
        "eNpNkDFuwkAQRf+sbZFdSwgplZFS0qWi9QFIA5RchAalwNjCEjlBItG5gopcIDmCDwAnsGiREHF2WA"
        "Nr+MVoNDPvz2gAIxJVFIRahO5k0gU9FCLWmqd1ycGQsyDIeGDSiwTWhQJUsYaw0G8Oz0P+YzEHCYdA"
        "yImlCMHu9Pn1tw1qa4HOd1luOtbmdh8ez3N6szSK0vjlShHUhv+ZWXMfT55nBrDgcUv5StaL3P2qsi"
        "S8fczi+fszoXFcoql8iSWXmg+vpr0wNpqLNnwpZaMC3dE8idOxun/DJnQRzl1dQH8="
    ),
}

_ALPHA = {name: zlib.decompress(base64.b64decode(mask)) for name, mask in _MASKS.items()}

TABLER_ICONS = {
    "✉️": ("mail", FOREGROUND),
    "🚧": ("barrier-block", FOREGROUND),
    "⬇️": ("arrow-big-down", FOREGROUND),
    "⬆️": ("arrow-big-up", FOREGROUND),
    "✅": ("square-check", ARCHIVE_GREEN),
    "↗": ("user-plus", FOREGROUND),
    "↘": ("user-minus", FOREGROUND),
}


def icon_dimensions(cell_width, cell_height, space, cell_size):
    """Compensate for the Kitty image's independent horizontal and vertical scales."""
    actual_width, actual_height = cell_size or (1, 2)
    correction = (cell_width * actual_height) / (cell_height * actual_width)
    height = min(ICON_SIZE, max(1, (space - 2) / correction))
    return max(1, round(height * correction)), max(1, round(height))


@lru_cache(maxsize=80)
def resize_mask(name, width, height):
    source = _ALPHA[name]
    pixels = bytearray()
    for y in range(height):
        vertical = y * (ICON_SIZE - 1) / max(1, height - 1)
        y0 = int(vertical)
        y1 = min(y0 + 1, ICON_SIZE - 1)
        fy = vertical - y0
        for x in range(width):
            horizontal = x * (ICON_SIZE - 1) / max(1, width - 1)
            x0 = int(horizontal)
            x1 = min(x0 + 1, ICON_SIZE - 1)
            fx = horizontal - x0
            top = source[y0 * ICON_SIZE + x0] * (1 - fx) + source[y0 * ICON_SIZE + x1] * fx
            bottom = source[y1 * ICON_SIZE + x0] * (1 - fx) + source[y1 * ICON_SIZE + x1] * fx
            pixels.append(round(top * (1 - fy) + bottom * fy))
    return bytes(pixels)


def paint_tabler_icons(pixels, pixel_width, rows, cell_width, cell_height, *, cell_size=None,
                       first_row=1):
    """Cover fallback glyphs with SVG-derived icons, preserving adjacent text."""
    for index, row in enumerate(rows):
        column = 0
        for label, style in row.spans:
            for glyph, (icon, foreground) in TABLER_ICONS.items():
                before, found, _ = label.partition(glyph)
                if not found:
                    continue
                start = (column + fit.cells(before)) * cell_width
                width = fit.cells(glyph) * cell_width
                background = tuple(map(int, style.rsplit(";48;2;", 1)[1].split(";")))
                icon_width, icon_height = icon_dimensions(cell_width, cell_height, width, cell_size)
                mask = resize_mask(icon, icon_width, icon_height)
                left = (width - icon_width) // 2
                top = (cell_height - icon_height) // 2
                for y in range(cell_height):
                    for x in range(width):
                        alpha = (mask[(y - top) * icon_width + x - left]
                                 if top <= y < top + icon_height and left <= x < left + icon_width else 0)
                        rgb = [(bg * (255 - alpha) + fg * alpha + 127) // 255
                               for bg, fg in zip(background, foreground)]
                        offset = (((index + first_row) * cell_height + y) * pixel_width + start + x) * 4
                        pixels[offset:offset + 4] = bytes((*rgb, 255))
            column += fit.cells(label) or 1
