#!/usr/bin/env python3
"""Every texture of Rugrats in Paris, straight from your own disc, under its texture pack name.

    python tools/textures_paris.py <folder> --disc <your .bin>

Same block rule, hashes and colours as the engine's texpack.c. The pictures are the game's: for your own use, never
share them.

Layout: MISCx/FILEnnnn.DAT starts with "DB\\0\\1" (16 bytes), then sections: {u32 type, u32 size, char name[32]}, data.
0x20080 / 0x20082  textures: u32 n; (0x20082: u32 g, g x {u32 group, u32 textures}); n x {u8 u, v, page, 4-bit flag 0x80,
                   u8 w, h, u16, u16, u16 palette}; u32 pages; pages x {u32 width in 128 bytes, 256 rows}. u counts bytes,
                   so a 4-bit texture may start in the right half of a page.
0x20081            its palettes: u32 n; n x {u16 colours, colours x u16}. The game sets bit 15 of every colour but 0 and
                   leaves the rest of a short palette's row as it was."""
import argparse
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "reptar-recomp", "recomp", "tools"))
from modkit import _png  # noqa: E402
from textures import fnv, span  # noqa: E402

TEXTURES, PALETTES = (0x20080, 0x20082), 0x20081


def disc_files(path):
    """(name, data) of every MISC*/FILE*.DAT on the disc (2352-byte sectors)."""
    with open(path, "rb") as f:
        def read(lba, size):
            out = b""
            for i in range((size + 2047) // 2048):
                f.seek((lba + i) * 2352 + 24)
                out += f.read(2048)
            return out[:size]

        def walk(lba, size, folder=""):
            d, at = read(lba, size), 0
            while at < len(d):
                if not d[at]:
                    at = (at // 2048 + 1) * 2048
                    continue
                r = d[at:at + d[at]]
                at += d[at]
                lba2, size2 = struct.unpack_from("<I", r, 2)[0], struct.unpack_from("<I", r, 10)[0]
                name = r[33:33 + r[32]]
                if name in (b"\0", b"\1"):
                    continue
                name = folder + name.decode("latin1").split(";")[0]
                if r[25] & 2:
                    yield from walk(lba2, size2, name + "/")
                elif name.startswith("MISC") and name.endswith(".DAT"):
                    yield name, read(lba2, size2)
        root = read(16, 2048)[156:190]
        yield from walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0])


def sections(d):
    at = 16
    while d[:2] == b"DB" and at + 40 <= len(d):
        kind, size = struct.unpack_from("<2I", d, at)
        if kind >> 12 != 0x20 or at + 40 + size > len(d):
            return
        yield kind, d[at + 8:at + 40].split(b"\0")[0].decode("latin1"), d[at + 40:at + 40 + size]
        at += 40 + size


def textures(kind, b):
    """[(u, v, page, is 4-bit, w, h, palette)], [page as 256 rows of bytes], [(palette group, textures)] in order"""
    n, at, groups = struct.unpack_from("<I", b)[0], 4, None
    if kind == 0x20082:
        count = struct.unpack_from("<I", b, at)[0]
        groups = [struct.unpack_from("<2I", b, at + 4 + 8 * i) for i in range(count)]
        at += 4 + 8 * count
    entries = []
    for i in range(n):
        u, v, page, flag, w, h, _, _, pal = struct.unpack_from("<6B3H", b, at + 12 * i)
        entries.append((u, v, page, flag >> 7, w or 256, h or 256, pal))
    at += 12 * n
    count = struct.unpack_from("<I", b, at)[0]
    at += 4
    pages = []
    for _ in range(count):
        width = 128 * struct.unpack_from("<I", b, at)[0]     # bytes per row: 1 = half a page, 2 = a whole one
        pages.append(np.frombuffer(b, np.uint8, width * 256, at + 4).reshape(256, width))
        at += 4 + width * 256
    if at != len(b):
        raise ValueError(f"{len(b) - at} bytes left after the pages")
    return entries, pages, groups


def palettes(b):
    n, at, out = struct.unpack_from("<I", b)[0], 4, []
    for _ in range(n):
        c = struct.unpack_from("<H", b, at)[0]
        p = np.frombuffer(b, "<u2", c, at + 2)
        out.append(np.where(p, p | 0x8000, 0).astype("<u2"))
        at += 2 + 2 * c
    return out


class Half:
    """A 4-bit half page or an 8-bit page: 256 x 256 texels and the textures on it."""
    def __init__(self, page, four, left):
        self.four, self.bytes = four, page[:, left:left + 128] if four else page
        self.texels = np.stack([self.bytes & 15, self.bytes >> 4], -1).reshape(256, 256) if four else self.bytes
        self.rects = {}      # (u0, v0, u1, v1): [palette as bytes]


def halves(files):
    """Every texture of the disc, as Half pages with their rectangles and palettes."""
    for _, d in files:
        found, pals, last = {}, {}, None
        for kind, group, b in sections(d):
            if kind in TEXTURES:
                found[group], last = textures(kind, b), group
            elif kind == PALETTES:
                pals.setdefault(last, {})[group] = palettes(b)
        for group, (entries, pages, groups) in found.items():
            out, sets = {}, pals.get(group, {})
            owner = [g for g, n in groups for _ in range(n)] if groups else [group] * len(entries)
            for (u, v, page, four, w, h, pal), g in zip(entries, owner):
                colours = sets.get(str(g), ())
                if pal >= len(colours):
                    continue
                left = 0
                if four:
                    left, u = u & 128, u % 128 * 2
                key = page, four, left
                if key not in out:
                    out[key] = Half(pages[page], four, left)
                used = out[key].rects.setdefault((u, v, min(u + w, 256), min(v + h, 256)), [])
                if colours[pal].tobytes() not in used:
                    used.append(colours[pal].tobytes())
            yield from out.values()


def spans(a, b):
    """Every span() of a piece of a..b: a face may show only part of its texture."""
    b = min(b, 255)          # not b - 1: faces run up to the texel after the last
    return {(s // p * p, p) for p in (64, 128, 256) for s in range(a // p * p, b + 1, p)
            if p == 64 or max(a, s) // (p // 2) != min(b, s + p - 1) // (p // 2)}


def colours(palette):
    """RGBA of the 256 values of a texel, as texpack.c dumps them."""
    c = np.zeros(256, np.uint16)
    p = np.frombuffer(palette, "<u2")
    c[:len(p)] = p
    return np.stack([(c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8, (c != 0) * 255], -1).astype(np.uint8)


class Block:
    """A piece of a page the game can ask the texture pack for. Pages mix 4-bit and 8-bit textures and a file name
    doesn't tell them apart, so columns are counted in half bytes: an 8-bit texel is two of them wide."""
    def __init__(self, raw):
        self.raw, self.h, self.w = raw, raw.shape[0], raw.shape[1] * 2
        self.parts = {}      # (u0, v0, u1, v1) inside the block: {palette: [(Half, its whole rectangle, u, v)]}

    @property
    def step(self):
        """Half bytes per column of its picture."""
        return 1 if any(o[0].four for p in self.parts.values() for own in p.values() for o in own) else 2

    def paint(self, part, palette):
        u0, v0, u1, v1 = part
        raw = self.raw[v0:v1]
        four = self.parts[part][palette][0][0].four
        texels = np.stack([raw & 15, raw >> 4], -1).reshape(v1 - v0, -1) if four else np.repeat(raw, 2, 1)
        return colours(palette)[texels[:, u0:u1:self.step]]


def blocks(files):
    """{block hash: Block}: everything the game can ask the texture pack for."""
    out = {}
    for half in halves(files):
        names, k = {}, 1 if half.four else 2
        for u0, v0, u1, v1 in half.rects:
            for u, w in spans(u0, u1):
                for v, h in spans(v0, v1):
                    if (u, v, w, h) not in names:
                        raw = half.bytes[v:v + h, u * k // 2:(u + w) * k // 2]
                        if raw.shape[1] != w * k // 2:
                            continue
                        name = fnv(struct.pack("<HH", raw.shape[1] // 2, h) + raw.tobytes())
                        names[u, v, w, h] = name
                        if name not in out:
                            out[name] = Block(raw)
        for (u, v, w, h), name in names.items():
            for (u0, v0, u1, v1), pals in half.rects.items():
                part = max(u0 - u, 0) * k, max(v0 - v, 0), min(u1 - u, w) * k, min(v1 - v, h)
                if part[0] < part[2] and part[1] < part[3]:
                    for p in pals:
                        out[name].parts.setdefault(part, {}).setdefault(p, []).append((half, (u0, v0, u1, v1), u, v))
    return {name: b for name, b in out.items() if b.parts}


def is_full(palette, owners):
    """Shorter palettes leave old colours behind them in memory: what their hash will be can't be known."""
    return len(palette) == (32 if owners[0][0].four else 512)


def layouts(block):
    """The pictures a block needs: (name ending, [(part, palette)] in drawing order). One for any palette, each
    texture in its own colours, and one more for every full palette that shares its texels with another."""
    order = draw_order(block.parts)
    first = [(part, min(block.parts[part], key=lambda p: is_full(p, block.parts[part][p]))) for part in order]
    yield "", first
    full = {p for pals in block.parts.values() for p, own in pals.items() if is_full(p, own)}
    for p in sorted(full):
        mine = [part for part in order if p in block.parts[part]]
        if any(q != p and a[0] < m[2] and m[0] < a[2] and a[1] < m[3] and m[1] < a[3]
               for m in mine for a, pals in block.parts.items() for q in pals):
            yield "-%016x" % fnv(p), first + [(part, p) for part in mine]


def draw_order(parts):
    """Larger ones first, smaller ones on top."""
    return sorted(parts, key=lambda p: (p[0] - p[2]) * (p[3] - p[1]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--disc", required=True, help="your Rugrats in Paris .bin")
    a = ap.parse_args()
    os.makedirs(a.folder, exist_ok=True)
    count = 0
    for name, b in blocks(disc_files(a.disc)).items():
        for end, layout in layouts(b):
            pic = np.zeros((b.h, b.w // b.step, 4), np.uint8)
            for part, palette in layout:
                u0, v0, u1, v1 = part
                pic[v0:v1, u0 // b.step:u1 // b.step] = b.paint(part, palette)
            with open(os.path.join(a.folder, "%016x%s.png" % (name, end)), "wb") as f:
                f.write(_png(pic.shape[1], b.h, 6, [r.tobytes() for r in pic]))
            count += 1
    print(f"{count} textures in {a.folder}")


if __name__ == "__main__":
    main()
