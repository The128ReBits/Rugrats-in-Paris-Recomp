"""Smooth shapes for the configurator's window: Tk's canvas draws edges in steps, so they are painted here and
handed over as PNG. Only the standard library."""
import functools
import math
import struct
import zlib

SUB = 4     # sub-lines per pixel line


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def png(w, h, rows):
    """rows: RGBA bytes, one per line"""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 1)) + chunk(b"IEND", b""))


def ellipse(x, y, rx, ry=None, a0=0, a1=360, n=48):
    ry = rx if ry is None else ry
    return [(x + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def rounded(x0, y0, x1, y1, r):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    return (ellipse(x1 - r, y0 + r, r, a0=-90, a1=0, n=10) + ellipse(x1 - r, y1 - r, r, a0=0, a1=90, n=10)
            + ellipse(x0 + r, y1 - r, r, a0=90, a1=180, n=10) + ellipse(x0 + r, y0 + r, r, a0=180, a1=270, n=10))


class Picture:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rows = [bytearray(w * 4) for _ in range(h)]

    def fill(self, points, color, alpha=1.0, color2=None):
        """a filled outline; with color2, shaded from color (top of the picture) to color2 (bottom)"""
        c1, c2 = rgb(color), rgb(color2 or color)
        edges = [(a, b) if a[1] < b[1] else (b, a) for a, b in zip(points, points[1:] + points[:1]) if a[1] != b[1]]
        if not edges:
            return
        for y in range(max(0, int(min(e[0][1] for e in edges))), min(self.h, math.ceil(max(e[1][1] for e in edges)))):
            cover = [0.0] * (self.w + 2)    # differences: running sum = how much of each pixel is inside
            for k in range(SUB):
                yy = y + (k + 0.5) / SUB
                xs = sorted(a[0] + (b[0] - a[0]) * (yy - a[1]) / (b[1] - a[1]) for a, b in edges if a[1] <= yy < b[1])
                for x0, x1 in zip(xs[::2], xs[1::2]):
                    for x, s in ((x0, 1), (x1, -1)):
                        x = min(max(x, 0), self.w)
                        i = int(x)
                        cover[i] += s * (i + 1 - x)
                        cover[i + 1] += s * (x - i)
            t = y / max(self.h - 1, 1)
            col = [c1[i] + (c2[i] - c1[i]) * t for i in range(3)]
            row, acc, x = self.rows[y], 0.0, 0
            solid = bytes(min(255, round(v)) for v in col) + b"\xff"
            edge = [i for i, v in enumerate(cover) if v] + [self.w]
            for n, i in enumerate(edge[:-1]):       # coverage only changes at these pixels: the runs between are even
                acc += cover[i]
                a, end = acc / SUB * alpha, min(edge[n + 1], self.w)
                if a <= 0.002 or i >= end:
                    continue
                if a >= 0.998:
                    row[i * 4:end * 4] = solid * (end - i)
                    continue
                was = made = None
                for x in range(i * 4, end * 4, 4):
                    now = row[x:x + 4]
                    if now != was:
                        was, under = now, now[3] / 255
                        out = a + under * (1 - a)
                        made = bytes([min(255, round((col[c] * a + now[c] * under * (1 - a)) / out)) for c in range(3)]
                                     + [min(255, round(out * 255))])
                    row[x:x + 4] = made

    def clip(self, points):
        """nothing outside the outline"""
        mask = Picture(self.w, self.h)
        mask.fill(points, "#ffffff")
        for row, m in zip(self.rows, mask.rows):
            if m[3::4].count(255) < self.w:
                row[3::4] = bytes(map(min, row[3::4], m[3::4]))
        return self

    def png(self):
        return png(self.w, self.h, self.rows)


@functools.lru_cache(None)
def panel(w, h, r, color, border="", line=1):
    """A rounded box. Its middle lines are all the same, and so are its middle columns: one of each is painted."""
    r = max(min(r, w // 2, h // 2), 1)
    n = 2 * r + 1
    p = Picture(n, n)
    p.fill(rounded(0, 0, n, n, r), border or color)
    if border:
        p.fill(rounded(line, line, n - line, n - line, max(r - line, 0)), color)
    rows = [row[:r * 4] + row[r * 4:r * 4 + 4] * (w - 2 * r) + row[r * 4 + 4:] for row in p.rows]
    return png(w, h, rows[:r] + [rows[r]] * (h - 2 * r) + rows[r + 1:])


# the game's "Look" option (present_d3d11.c), for the small pictures that show it
def look(n, r, g, b):
    v = r / 255, g / 255, b / 255
    light = 0.299 * v[0] + 0.587 * v[1] + 0.114 * v[2]

    def fade(t):
        return [light + (x - light) * t for x in v]

    def curve(c, t):
        return [x + (x * x * (3 - 2 * x) - x) * t for x in (min(max(x, 0), 1) for x in c)]
    if n == 1:
        v = curve(fade(1.28), 0.25)
    elif n == 2:
        v = [x + (1 - light) ** 2 * light * 2 * a + light * light * b for x, a, b in
             zip(curve(fade(0.92), 0.35), (-0.06, 0.015, 0.08), (0.045, 0.012, -0.05))]
    elif n == 3:
        v = [x * 0.9 + a for x, a in zip(fade(0.86), (0.075, 0.068, 0.066))]
    elif n == 4:
        v = [x * a for x, a in zip(fade(0.72), (0.62, 0.74, 1.02))]
    elif n == 5:
        v = [light] * 3
    elif n == 6:
        v = [x * 0.92 + a for x, a in zip(fade(0.82), (0.05, 0.035, 0.05))]
    return bytes(round(min(max(x, 0), 1) * 255) for x in v)


def looked(p, n):
    """a copy of a picture, seen through a look"""
    q, known = Picture(p.w, 0), {}
    q.h = p.h
    for row in p.rows:
        out = bytearray()
        for i in range(0, len(row), 4):
            c = bytes(row[i:i + 4])
            if c not in known:
                known[c] = look(n, *c[:3]) + c[3:]
            out += known[c]
        q.rows.append(out)
    return q


def reptar_art(w, h):
    """a green dinosaur behind a hill, for Search for Reptar"""
    p, u = Picture(w, h), w / 280
    def at(*pts):
        return [(x * u, h - y * u) for x, y in pts]
    def ball(x, y, rx, ry=None):
        return ellipse(x * u, h - y * u, rx * u, (ry or rx) * u)
    p.fill(rounded(0, 0, w, h, 16 * u), "#1d5a4a", color2="#0f2c33")
    p.fill(ball(205, 128, 62), "#f6d860", 0.16)
    p.fill(ball(205, 128, 46), "#f6d860", 0.9)
    skin, dark, light = "#5fbf52", "#3f9442", "#b9e08a"
    for x, y, s in ((92, 150, 15), (72, 126, 17), (58, 98, 19), (50, 66, 20)):      # back plates
        p.fill(at((x + s, y + s * 0.6), (x - s, y + s * 0.7), (x + s * 0.5, y - s)), "#2f6fd0")
    p.fill(at((62, 0), (62, 70), (76, 112), (100, 132), (134, 120), (146, 84), (150, 40), (152, 0)), skin)
    p.fill(ball(116, 142, 34, 30), skin)                                            # head
    p.fill(ball(142, 130, 28, 18), skin)
    p.fill(at((104, 0), (108, 60), (124, 96), (140, 90), (146, 50), (148, 0)), light)
    p.fill(at((120, 124), (168, 128), (160, 112), (128, 110)), "#7a2436")           # mouth, teeth
    for x in (128, 138, 148, 158):
        p.fill(at((x, 126), (x + 9, 126.5), (x + 4.5, 118)), "#ffffff")
    p.fill(ball(121, 154, 10, 11), "#ffffff")
    p.fill(ball(124, 153, 4.6, 5.6), "#1b1b26")
    p.fill(ball(158, 140, 2.4), dark)
    p.fill(at((138, 70), (166, 84), (174, 76), (150, 54)), skin)                    # arm
    for x, y in ((166, 86), (172, 82), (176, 76)):
        p.fill(ball(x, y, 3.4), light)
    p.fill(ellipse(w * 0.5, h + 40 * u, w * 0.78, 74 * u), "#0f2c33")
    return p.clip(rounded(0, 0, w, h, 16 * u))


def paris_art(w, h):
    """the tower at dusk, for Rugrats in Paris"""
    p, u = Picture(w, h), w / 280
    def at(*pts):
        return [(x * u, h - y * u) for x, y in pts]
    p.fill(rounded(0, 0, w, h, 16 * u), "#4a2f86", color2="#e0668f")
    for x, y, r in ((40, 168, 1.6), (84, 184, 1.2), (118, 160, 1.4), (244, 176, 1.6), (150, 186, 1), (262, 140, 1.2)):
        p.fill(ellipse(x * u, h - y * u, r * u), "#ffffff", 0.9)
    p.fill(ellipse(66 * u, h - 128 * u, 19 * u), "#ffe7b0", 0.95)
    for x, y, r in ((214, 92, 15), (232, 97, 19), (252, 91, 14), (22, 78, 11), (37, 83, 15), (54, 78, 11)):
        p.fill(ellipse(x * u, h - y * u, r * u, r * 0.62 * u), "#ffd9e4", 0.35)
    iron, c = "#2a1b4d", 140
    def both(*pts):
        for s in (1, -1):
            p.fill(at(*((c + s * x, y) for x, y in pts)), iron)
    both((58, 18), (30, 18), (22, 44), (16, 62), (30, 62), (38, 44))        # legs
    both((0, 60), (34, 60), (34, 68), (0, 68))
    both((28, 68), (13, 68), (8, 98), (17, 98))
    both((0, 97), (19, 97), (19, 103), (0, 103))
    both((14, 103), (4, 103), (1, 160), (4, 160))
    both((0, 158), (6, 158), (6, 164), (0, 164))
    both((0, 164), (1.6, 164), (0.8, 184), (0, 184))
    for y, a in ((76, 20), (86, 16), (112, 11), (126, 8), (140, 6)):
        both((0, y), (a, y), (a, y + 2.4), (0, y + 2.4))
    p.fill(ellipse(c * u, h - 18 * u, 30 * u, a0=180, a1=360) + ellipse(c * u, h - 18 * u, 25 * u, a0=360, a1=180), iron)
    p.fill(ellipse(w * 0.5, h + 52 * u, w * 0.8, 74 * u), "#2a1b4d")
    return p.clip(rounded(0, 0, w, h, 16 * u))


def room(w, h, light):
    """A ball in the corner of a room, lit with the given options: what each of the light presets is about"""
    p, u = Picture(w, h), h / 88
    floor, wide = h * 0.6, w / u
    x, y, r = wide * 0.56 * u, floor + 4 * u, 17 * u
    p.fill(rounded(0, 0, w, h, 8 * u), "#8a63b8", color2="#7a55a8")
    p.fill([(0, floor), (w, floor), (w, h), (0, h)], "#c48a54", color2="#b67c48")
    lamp = wide * 0.18 * u
    if light["bloom"]:
        for n in range(6):
            p.fill(ellipse(lamp, 24 * u, (14 + n * 5 * light["bloom"]) * u), "#ffe9a8", 0.13)
    p.fill([(lamp - 1 * u, 0), (lamp + 1 * u, 0), (lamp + 1 * u, 18 * u), (lamp - 1 * u, 18 * u)], "#4a3560")
    p.fill(ellipse(lamp, 24 * u, 8 * u), "#fff3c4")
    for n in range(8 if light["ao"] else 0):                                        # the corner and the ball's foot
        d, a = (8 - n) * 1.5 * u, 0.045 * light["ao"]
        p.fill([(0, floor - d), (w, floor - d), (w, floor + d), (0, floor + d)], "#1a1026", a)
        p.fill(ellipse(x, y + r * 0.92, r * (0.5 + n * 0.09), r * (0.1 + n * 0.035)), "#1a1026", a)
    if light["gi"]:
        for n in range(6):
            p.fill(ellipse(x, y + r, r * (0.9 + n * 0.17), r * (0.22 + n * 0.09)), "#ff4a3a", 0.05 * light["gi"])
    if light["reflect"]:
        p.fill(ellipse(x, y + r * 2.65, r * 0.94, r * 0.8), "#d8402f", 0.17 + 0.13 * light["reflect"])
    if light["shadows"]:
        for n in range(4):
            p.fill(ellipse(x + r * 0.75, y + r * 0.95, r * (1.25 - n * 0.14), r * (0.3 - n * 0.045)), "#1a1026", 0.13 * light["shadows"])
    if light["outline"]:
        line = 1.3 * u * light["outline"]
        p.fill(ellipse(x, y, r + line), "#160c1e")
        p.fill([(0, floor - line / 2), (w, floor - line / 2), (w, floor + line / 2), (0, floor + line / 2)], "#160c1e")
        p.fill(ellipse(x, y, r + line), "#160c1e")
    p.fill(ellipse(x, y, r), "#f0503c", color2="#c93527")
    p.fill(ellipse(x, y, r, r * 0.3), "#ffd75e")
    p.fill(ellipse(x - r * 0.35, y - r * 0.55, r * 0.26, r * 0.16), "#ffffff", 0.75)
    return p.clip(rounded(0, 0, w, h, 8 * u))
