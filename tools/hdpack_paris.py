#!/usr/bin/env python3
"""Makes an HD texture pack of Rugrats in Paris (a mod folder) from your own disc with an AI upscaling model.

    python tools/hdpack_paris.py <mod folder> --model <4x model file> [--grain-model <another>] --disc <your .bin> [<another>] [--extra <textures_dump>]
                                 [--only <n>] [--threads <n>]

Needs what the Search for Reptar tool needs (hdpack.py, which does the enlarging): PyTorch, NumPy, Pillow, spandrel.
Every texture is enlarged once, on its own and in its own colours; the blocks the game asks for are put together from
those. --extra adds a dump of what the game changes while it runs (blinking eyes, talking mouths, a texture in other
colours): each is laid out like the disc's block it comes from, and only the pieces that differ are enlarged anew.
What a dump shows of other textures, in colours that are not theirs, stays as it was: the game doesn't draw it.
The result is made of the game's pictures: for your own use, never share it."""
import argparse
import os
import sys
from functools import partial

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textures_paris import blocks, colours, disc_files, fnv, layouts  # noqa: E402
from hdpack import MOD_INI, PAD, SCALE, Upscaler, nothing_beside, write_list  # noqa: E402  (textures_paris added its folder)

BLEED = 4       # pixels a texture's edge goes on for, where the sheet has nothing: faces run a little over the edge


def beside(half, rect, palette, part, axis, side):
    """What lies next to a texture on its page, in the colours of the textures there."""
    u0, v0, u1, v1 = rect
    low, high = [v0, u0], [v1, u1]
    low[axis], high[axis] = (high[axis], high[axis] + PAD) if side else (low[axis] - PAD, low[axis])
    near = low[axis] if side else high[axis] - 1
    if not 0 <= near < 256:
        return
    rows, cols = (np.clip(np.arange(a, b), 0, n - 1) for a, b, n in zip(low, high, half.texels.shape))
    piece = np.moveaxis(half.texels[np.ix_(rows, cols)], axis, 0)
    low[axis], high[axis] = near, near + 1
    pals = {palette}
    for (a0, b0, a1, b1), own in half.rects.items():
        if a0 < high[1] and a1 > low[1] and b0 < high[0] and b1 > low[0]:
            pals.update(own)
    for p in pals:
        yield colours(p)[piece].astype(np.int16)


class Maker:
    def __init__(self, model, grain_model=None):
        self.up, self.keys = Upscaler(model, grain_model), {}

    def want(self, half, rect, palette):
        key = id(half), rect, palette
        if key not in self.keys:
            u0, v0, u1, v1 = rect
            pic = colours(palette)[half.texels[v0:v1, u0:u1]]
            self.keys[key] = self.up.add(pic, partial(beside, half, rect, palette), (0, 0, u1 - u0, v1 - v0))

    def want_picture(self, pic):
        key = pic.shape, pic.tobytes()
        if key not in self.keys:
            self.keys[key] = self.up.add(pic, nothing_beside, (0, 0, pic.shape[1], pic.shape[0]))
        return key

    def piece(self, block, part, palette):
        """The enlarged part of a texture that shows in this block."""
        half, rect, u, v = block.parts[part][palette][0]
        k = 1 if half.four else 2
        u0, v0, u1, v1 = part[0] // k + u - rect[0], part[1] + v - rect[1], part[2] // k + u - rect[0], part[3] + v - rect[1]
        big = self.up.done[self.keys[id(half), rect, palette]][v0 * SCALE:v1 * SCALE, u0 * SCALE:u1 * SCALE]
        return np.repeat(big, k // block.step, 1)


class Changed:
    """Finds which of the disc's blocks a dumped picture was before the game changed it: the most alike of those with
    a texture in the dump's palette."""
    def __init__(self, found):
        self.blocks, self.known, self.full = {}, {}, {}
        for b in found.values():
            for pals in b.parts.values():
                for p, own in pals.items():
                    half, rect, _, _ = own[0]
                    self.full[fnv(p)] = p
                    self.blocks.setdefault((b.h, b.w, p), {})[id(b)] = b
                    self.known[id(half), rect, p] = half
        for (_, rect, p), half in list(self.known.items()):
            u0, v0, u1, v1 = rect
            pic = colours(p)[half.texels[v0:v1, u0:u1]]
            self.known[pic.shape, pic.tobytes()] = half, rect, p

    def recoloured(self, name, pic, b):
        """The same as find() for a block that is as on the disc, if the game shows it in colours of its own: every
        texture there in those colours, as nothing tells which of them the game draws. None if the colours are the
        disc's (a short palette's name in a dump is not known: its picture tells)."""
        if len(name) <= 32 or int(name[17:33], 16) == 0:        # 0: a palette the engine doesn't tell from others
            return None
        k = b.w // pic.shape[1]
        clut, first = int(name[17:33], 16), dict(next(layouts(b))[1])
        if k < b.step or any(fnv(p) == clut for pals in b.parts.values() for p in pals):
            return None
        for part, palette in first.items():
            u0, v0, u1, v1 = part
            own = b.paint(part, palette)[:, ::k // b.step]
            if own[..., 3].any() and np.array_equal(own, pic[v0:v1, u0 // k:u1 // k]):
                return None
        return b, k, [(part, None) for part in first]

    def find(self, name, pic):
        """(block, pixels per byte column, [(part, palette or None = not as on the disc)]) or None"""
        palette = self.full.get(int(name[17:33], 16)) if len(name) > 32 else None
        if palette is None:
            return None
        four = len(palette) == 32
        k = 1 if four else 2
        best = None
        for b in self.blocks.get((pic.shape[0], pic.shape[1] * k, palette), {}).values():
            index = np.stack([b.raw & 15, b.raw >> 4], -1).reshape(b.h, -1) if four else b.raw
            same = (colours(palette)[index] == pic).all(-1)
            if best is None or same.sum() > best[0]:
                best = same.sum(), b, same
        if best is None:
            return None
        _, b, same = best
        layout = []
        for part, own in b.parts.items():
            u0, v0, u1, v1 = part
            alike = same[v0:v1, u0 // k:u1 // k].all()
            if palette in own:
                layout.append((part, palette if alike else None))
            elif not alike:
                layout.insert(0, (part, None))
        return b, k, layout


def put_together(block, pieces, under=None):
    """pieces [(part, enlarged picture)] in drawing order -> the block's picture. under: the picture the game had
    there, which shows as it was wherever no piece goes: nothing the game may draw is ever left out."""
    h, w = block.h * SCALE, block.w // block.step * SCALE
    out = np.zeros((h + 2 * BLEED, w + 2 * BLEED, 4), np.uint8)
    for grow in (BLEED, 0):
        for (u0, v0, _, _), big in pieces:
            y, x = v0 * SCALE + BLEED - grow, u0 // block.step * SCALE + BLEED - grow
            big = np.pad(big, ((grow, grow), (grow, grow), (0, 0)), mode="edge")
            out[y:y + big.shape[0], x:x + big.shape[1]] = big
        if grow and under is not None:      # a piece's edge may only grow over what was empty
            under = under.repeat(SCALE, 0).repeat(w // under.shape[1], 1)
            out[BLEED:-BLEED, BLEED:-BLEED][under[..., 3] > 0] = under[under[..., 3] > 0]
    return out[BLEED:-BLEED, BLEED:-BLEED]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--model", required=True)
    ap.add_argument("--grain-model", help="another 4x model for speckled and softly shaded spots, such as 4x-UltraSharpV2")
    ap.add_argument("--disc", required=True, nargs="+", help="your Rugrats in Paris .bin (several: one pack for all)")
    ap.add_argument("--extra", help="a textures_dump folder: what the game changes while it runs")
    ap.add_argument("--only", type=int, help="only the first n blocks (a quick look)")
    ap.add_argument("--threads", type=int, help="processor threads (default: all)")
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    out = os.path.join(a.folder, "textures")
    os.makedirs(out, exist_ok=True)

    def save(name, picture):
        part = os.path.join(out, name + ".part")
        Image.fromarray(picture, "RGBA").save(part, "PNG", compress_level=4)
        os.replace(part, os.path.join(out, name + ".png"))

    found, plan = {}, {}
    for disc in a.disc:
        for name, b in list(blocks(disc_files(disc)).items())[:a.only]:
            found.setdefault(name, b)
            for end, layout in layouts(b):
                plan.setdefault("%016x%s" % (name, end), (b, layout))
    maker = Maker(a.model, a.grain_model)
    for b, layout in plan.values():
        for part, palette in layout:
            half, rect, _, _ = b.parts[part][palette][0]
            maker.want(half, rect, palette)
    changed = []
    if a.extra:
        disc = Changed(found)
        for file in sorted(os.listdir(a.extra)):
            if not file.endswith(".png"):
                continue
            pic = np.array(Image.open(os.path.join(a.extra, file)).convert("RGBA"))
            block = found.get(int(file[:16], 16))
            was = disc.recoloured(file, pic, block) if block else disc.find(file, pic)
            if block and was is None:       # just as on the disc
                continue
            if was is None:     # not a picture of the disc's, or in colours the game makes up: as it is
                changed.append((file[:-4], None, maker.want_picture(pic)))
                continue
            b, k, layout = was
            pieces = []
            for part, palette in layout:
                u0, v0, u1, v1 = part
                if palette:
                    maker.want(*b.parts[part][palette][0][:2], palette)
                    pieces.append((part, palette, None))
                    continue
                pic_part = pic[v0:v1, u0 // k:u1 // k]
                known = disc.known.get((pic_part.shape, pic_part.tobytes()))
                if known:
                    maker.want(*known)
                    pieces.append((part, None, (id(known[0]), *known[1:])))
                else:
                    pieces.append((part, None, maker.want_picture(pic_part)))
            changed.append((file[:-4], (b, k), pieces))
        print(f"{len(changed)} blocks that change while the game runs", flush=True)
    print(f"{len(maker.up.todo)} textures for {len(plan)} blocks, on {maker.up.device}", flush=True)
    maker.up.run()
    print("enlarged", flush=True)
    for name, (b, layout) in plan.items():
        save(name, put_together(b, [(part, maker.piece(b, part, p)) for part, p in layout]))
    for name, was, pieces in changed:
        if was is None:
            save(name, maker.up.done[maker.keys[pieces]])
            continue
        b, k = was
        under = np.array(Image.open(os.path.join(a.extra, name + ".png")).convert("RGBA"))
        save(name, put_together(b, [(part, maker.piece(b, part, p) if p else
                                     np.repeat(maker.up.done[maker.keys[key]], k // b.step, 1))
                                    for part, p, key in pieces], under))
    with open(os.path.join(a.folder, "mod.ini"), "w", encoding="utf-8") as f:
        f.write(MOD_INI)
    if not a.only:
        write_list(a.folder, "paris", {n + ".png" for n in [*plan, *(c[0] for c in changed)]})
    print("done")


if __name__ == "__main__":
    main()
