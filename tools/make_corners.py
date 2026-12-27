#!/usr/bin/env python3
"""Draw SystemUI's screen_round_corner_* art for the 9 Pro into overlays/op9p-systemui.

HyperOS paints these over every screen. The donor's top image also contains its
centre punch hole; the 9 Pro's camera is top-left and is a real hole.
"""
import os
import struct
import zlib

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "overlays", "op9p-systemui", "res")
RADIUS = 105  # px on the 1440 wide panel, from ColorOS's own RoundedCorners
# the donor's qualifiers, so that none of its images wins on a better match
CONFIGS = {"drawable": 1440, "drawable-nodpi": 1440, "drawable-2400x1200": 1440, "drawable-nodpi-2400x1200": 1440,
           "drawable-1200x600": 1080, "drawable-nodpi-1200x600": 1080}


def alpha(w, h, r):
    """Top corners: opaque outside a quarter circle, antialiased."""
    rows = [[0] * w for _ in range(h)]
    for y in range(r):
        for x in range(r):
            d = ((r - x - .5) ** 2 + (r - y - .5) ** 2) ** .5
            rows[y][x] = rows[y][w - 1 - x] = max(0, min(255, round((d - r + .5) * 255)))
    return rows


def png(path, rows):
    raw = b"".join(b"\0" + b"".join(bytes((0, a)) for a in row) for row in rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 4, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def turn(rows):
    return [list(r) for r in zip(*rows)][::-1]  # counter-clockwise, like the donor


for config, width in CONFIGS.items():
    os.makedirs(os.path.join(RES, config), exist_ok=True)
    top = alpha(width, 354 if width == 1440 else 266, round(RADIUS * width / 1440))
    for edge, art in (("top", top), ("bottom", top[::-1])):
        for suffix in ("", "_rot90", "_rot180", "_rot270"):
            png(os.path.join(RES, config, "screen_round_corner_%s%s.png" % (edge, suffix)), art)
            art = turn(art)
