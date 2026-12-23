"""The configurator's window. It draws a State (configurator.py) on three canvases: the list of pages, the page and the
bar at the bottom. After a change, what may look different is drawn again. All sizes are for a 96 dpi screen."""
import ctypes
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox

import configurator as c
import options
import shapes

tr, base = c.tr, c.base
W, H, SIDE, FOOT = 1180, 760, 236, 84           # the window, the list of pages, the bar
LEFT, WIDE = 32, 864                            # a page's margin, and how wide things on it are
BG, SIDE_BG, BOX, OVER, LINE = "#15111d", "#1b1626", "#221b30", "#30264a", "#3a2f55"
TEXT, DIM, ACCENT, ACCENT_HI, PICKED = "#f1edf9", "#a59bbd", "#8b5cf6", "#a57ff9", "#33255c"
GOOD, WARN = "#6fd18a", "#ffc861"
ART = {"reptar": shapes.reptar_art, "paris": shapes.paris_art}


def one(names):
    """(Spanish, English) -> the one to show"""
    return tr(*names)


def word(key, name):
    """a value's name"""
    if not c.SPANISH:
        return name
    return options.SPECIAL.get(key, {}).get(name) or options.VALUES.get(name) or name.replace("Cold", "Fría").replace("Warm", "Cálida")


def key_word(name):
    return options.KEYS.get(name, name) if c.SPANISH else name


class Area:
    """something on a board that can be pressed. slide: called with the mouse's x while it is dragged; nudge: with -1 or
    1 by the arrow keys"""

    def __init__(self, box, act, item=None, plain=None, over=None, slide=None, nudge=None):
        self.box, self.act, self.item, self.plain, self.over, self.slide, self.nudge = box, act, item, plain, over, slide, nudge


class Board(tk.Canvas):
    def __init__(self, win, w, h, bg):
        super().__init__(win.root, width=win.px(w), height=win.px(h), bg=bg, highlightthickness=0)
        self.win, self.px, self.areas, self.at, self.held = win, win.px, [], None, None
        self.bind("<Motion>", lambda e: self.point(self.under(e)))
        self.bind("<Leave>", lambda e: self.point(None))
        self.bind("<Button-1>", self.down)
        self.bind("<B1-Motion>", lambda e: self.held and self.held.slide(self.canvasx(e.x) / win.s))
        self.bind("<ButtonRelease-1>", self.up)

    # ---- drawing
    def text(self, x, y, s, size=13, color=TEXT, bold=False, anchor="w", width=0, tag=""):
        return self.create_text(self.px(x), self.px(y), text=s, fill=color, anchor=anchor, width=self.px(width),
                                font=self.win.font(size, bold), tags=tag)

    def icon(self, x, y, s, size, color):
        return self.create_text(self.px(x), self.px(y), text=s, fill=color, font=self.win.font(size, icon=True))

    def bottom(self, item):
        return self.bbox(item)[3] / self.win.s

    def right(self, item):
        return self.bbox(item)[2] / self.win.s

    def picture(self, x, y, image, tag=""):
        return self.create_image(self.px(x), self.px(y), image=image, anchor="nw", tags=tag)

    def panel(self, x, y, w, h, r, color, border="", line=1.0, tag=""):
        return self.picture(x, y, self.win.panel(w, h, r, color, border, line), tag)

    def button(self, x, y, w, h, act, picked=False, r=10, look=None):
        """A box; when it can be pressed it lights up under the mouse. look = (colour, lit colour, border)"""
        color, lit, border = look or ((PICKED, PICKED, ACCENT) if picked else (BOX, OVER, LINE))
        line = 2 if picked else 1
        plain, over = self.win.panel(w, h, r, color, border, line), self.win.panel(w, h, r, lit, ACCENT_HI, line)
        item = self.picture(x, y, plain)
        if act and not self.win.busy:
            self.areas.append(Area((x, y, x + w, y + h), act, item, plain, over))

    def link(self, x, y, s, act, size=12.5, color=ACCENT_HI, bg=BG, anchor="w", tail=""):
        """words that can be pressed; returns where they end"""
        w = self.win.font(size).measure(s) / self.win.s + 16
        left = x - 8 if anchor == "w" else x - w + 8
        self.button(left, y - 12, w, 24, act, r=8, look=(bg, OVER, bg))
        self.text(left + 8, y, s, size, color)
        return left + w - 8

    def dot(self, x, y, r, color, tag=""):
        n = self.px(2 * r)

        def make():
            p = shapes.Picture(n, n)
            p.fill(shapes.ellipse(n / 2, n / 2, n / 2), color)
            return p.png()
        return self.create_image(self.px(x), self.px(y), image=self.win.image(("dot", n, color), make), tags=tag)

    def switch(self, x, y, on):
        self.panel(x, y, 44, 24, 12, ACCENT if on else LINE)
        self.dot(x + (32 if on else 12), y + 12, 9, "#ffffff" if on else DIM)

    def start(self):
        """empty it to draw it again; returns what was pointed at"""
        was, self.areas, self.at = self.at, [], None
        self.delete("all")
        return was

    def finish(self, was):
        if was is not None and was < len(self.areas):
            self.point(was)
        else:
            self.configure(cursor="")

    # ---- mouse
    def under(self, e):
        x, y = self.canvasx(e.x) / self.win.s, self.canvasy(e.y) / self.win.s
        return next((i for i in range(len(self.areas) - 1, -1, -1)
                     if self.areas[i].box[0] <= x < self.areas[i].box[2] and self.areas[i].box[1] <= y < self.areas[i].box[3]), None)

    def point(self, i):
        if i == self.at or self.held:
            return
        for n, lit in ((self.at, False), (i, True)):
            if n is not None and n < len(self.areas) and self.areas[n].item:
                self.itemconfigure(self.areas[n].item, image=self.areas[n].over if lit else self.areas[n].plain)
        self.at = i
        self.configure(cursor="hand2" if i is not None else "")
        if i is not None:
            for b in self.win.boards:           # the keyboard goes on from here
                if b is not self:
                    b.point(None)

    def down(self, e):
        self.focus_set()
        if self.win.waiting is not None:
            self.win.stop_waiting()
            return
        i = self.under(e)
        if i is None:
            return
        self.point(i)
        a = self.areas[i]
        if a.slide:
            self.held = a
            a.slide(self.canvasx(e.x) / self.win.s)
        else:
            a.act()

    def up(self, e):
        a, self.held = self.held, None
        if a:
            a.act()


class Window:
    def __init__(self, root, state):
        self.root, self.state = root, state
        screen = root.winfo_screenwidth(), root.winfo_screenheight()
        self.s = min(ctypes.windll.user32.GetDpiForSystem() / 96, screen[0] * 0.96 / W, screen[1] * 0.86 / H)
        self.images, self.fonts, self.packs = {}, {}, {}
        self.busy = self.game = self.waiting = None
        self.note, self.news, self.art = ("", DIM), queue.Queue(), False
        self.mods, self.seen, self.looked = {}, state.seen(), time.monotonic()
        have = tkfont.families(root)
        self.glyphs = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in have), "Segoe UI Symbol")
        self.page = "play"
        self.side = Board(self, SIDE, H, SIDE_BG)
        self.view = Board(self, W - SIDE, H - FOOT, BG)
        self.foot = Board(self, W - SIDE, FOOT, SIDE_BG)
        self.boards = [self.side, self.view, self.foot]
        self.side.grid(row=0, column=0, rowspan=2)
        self.view.grid(row=0, column=1)
        self.foot.grid(row=1, column=1)
        root.bind("<Tab>", lambda e: self.step(1))
        root.bind("<Shift-Tab>", lambda e: self.step(-1))
        root.bind("<MouseWheel>", lambda e: self.scroll(-e.delta / 120 * 90))
        root.bind("<Prior>", lambda e: self.scroll(-H * 0.7))
        root.bind("<Next>", lambda e: self.scroll(H * 0.7))
        root.bind("<Key>", self.key)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.view.focus_set()
        self.draw()

    # ---- pictures and letters: made once ---------------------------------------------------------------------------
    def px(self, v):
        return round(v * self.s)

    def image(self, key, make):
        if key not in self.images:
            self.images[key] = tk.PhotoImage(master=self.root, data=make())
        return self.images[key]

    def panel(self, w, h, r, color, border="", line=1.0):
        key = (self.px(w), self.px(h), self.px(r), color, border, max(1, self.px(line)))
        return self.image(key, lambda: shapes.panel(*key))

    def font(self, size, bold=False, icon=False):
        if (size, bold, icon) not in self.fonts:
            family = self.glyphs if icon else "Segoe UI Semibold" if bold else "Segoe UI"
            self.fonts[size, bold, icon] = tkfont.Font(self.root, family=family, size=-self.px(size))
        return self.fonts[size, bold, icon]

    # ---- the list of pages -------------------------------------------------------------------------------------------
    def draw(self):
        self.draw_side()
        self.draw_page()
        self.draw_foot()

    def draw_side(self):
        b, was = self.side, self.side.start()
        b.text(24, 40, "Rugrats", 28, TEXT, True)
        b.text(24, 68, tr("Configurador", "Configurator"), 13, DIM)
        for i, (key, glyph, name, _, _) in enumerate(options.PAGES):
            y, on = 96 + i * 44, key == self.page
            b.button(12, y, SIDE - 24, 40, lambda k=key: self.show(k), look=(PICKED, PICKED, PICKED) if on else (SIDE_BG, OVER, SIDE_BG))
            if on:
                b.panel(12, y + 10, 4, 20, 2, ACCENT)
            b.icon(38, y + 21, glyph, 17, ACCENT_HI if on else DIM)
            b.text(62, y + 20, one(name), 14, TEXT if on else "#cfc7e0", on)
        y = H - 178
        b.text(24, y, tr("Los ajustes son para", "Settings are for"), 12.5, DIM)
        for i, (scope, name) in enumerate([("", tr("Los dos juegos", "Both games"))] + [(g.key, g.title) for g in c.GAMES]):
            on = scope == self.state.scope
            b.button(16, y + 16 + i * 44, SIDE - 32, 38, lambda s=scope: self.do(self.state.choose_scope, s, all=True), on)
            b.text(32, y + 35 + i * 44, name, 13, TEXT if on else DIM, on)
        b.finish(was)

    def show(self, page):
        self.page, self.waiting = page, None
        self.note = ("", DIM)
        self.view.yview_moveto(0)
        self.view.at = None
        self.draw()

    # ---- a page ------------------------------------------------------------------------------------------------------
    def draw_page(self):
        b, was = self.view, self.view.start()
        key, _, name, about, sections = next(p for p in options.PAGES if p[0] == self.page)
        b.text(LEFT, 38, one(name), 24, TEXT, True)
        b.text(LEFT, 66, one(about), 13, DIM)
        y = getattr(self, "top_" + key, lambda y: y)(92)
        for title, rows in sections:
            rows = [o for o in rows if self.state.games(o.key)]
            if rows:
                y = self.section(y, one(title), rows)
        y = getattr(self, "end_" + key, lambda y: y)(y)
        everything = self.on_page()
        if everything:
            for label, values, x in ((tr("Poner lo recomendado", "Use what's recommended"), {o.key: self.best(o) for o in everything}, LEFT),
                                     (tr("Valores de fábrica", "Factory settings"), self.factory(everything), LEFT + 200)):
                b.button(x, y, 188, 36, lambda v=values: self.change(v))
                b.text(x + 94, y + 18, label, 13, anchor="center")
            y += 60
        view = H - FOOT
        b.configure(scrollregion=(0, 0, self.px(W - SIDE), self.px(max(y, view))))
        self.tall = max(y, view)
        self.draw_bar()
        b.finish(was)

    def on_page(self):
        """the options of this page the shown games have"""
        page = next(p for p in options.PAGES if p[0] == self.page)
        return [o for _, rows in page[4] for o in rows if self.state.games(o.key)] if self.page != "textures" else []

    def factory(self, rows):
        values = {o.key: c.default(o.key) for o in rows}
        if self.page == "screen":
            values[c.SHAPE] = c.default(c.SHAPE)
        if self.page == "colour":
            values[c.LOOK] = c.default(c.LOOK)
        if self.page == "controls":
            values.update({("bindings", k + r[1]): r[2 if k == "key_" else 3] for r in base.BINDINGS for k in ("key_", "pad_")})
        return values

    @staticmethod
    def best(o):
        return c.default(o.key) if o.best is None else o.best

    def scroll(self, d):
        if self.tall > H - FOOT:
            self.view.yview_moveto(max(0, self.view.canvasy(0) / self.s + d) / self.tall)
            self.draw_bar()

    def draw_bar(self):
        b, view = self.view, H - FOOT
        b.delete("bar")
        if self.tall > view:
            top, n = b.canvasy(0) / self.s, view * view / self.tall
            b.panel(W - SIDE - 14, top + 6 + (view - 12 - n) * top / (self.tall - view), 6, n, 3, LINE, tag="bar")

    def heading(self, y, s, more="", color=DIM):
        i = self.view.text(LEFT, y, s, 15, TEXT, True)
        if more:
            self.view.text(self.view.right(i) + 12, y + 1, more, 12.5, color)

    def section(self, y, title, rows):
        """a box with a row for each option; returns where the next thing goes"""
        b = self.view
        self.heading(y + 12, title)
        y = top = y + 32
        for n, o in enumerate(rows):
            y = self.row(y, o, n > 0)
        b.tag_lower(b.panel(LEFT, top, WIDE, y - top, 12, BOX, LINE))
        return y + 26

    def row(self, y, o, line):
        b, st = self.view, self.state
        games = st.games(o.key)
        now = st.get(games[0], o.key)
        row = c.TABLE[o.key]
        if line:
            b.create_line(self.px(LEFT + 18), self.px(y), self.px(LEFT + WIDE - 18), self.px(y), fill=LINE)
        name = b.text(LEFT + 18, y + 22, tr(o.name, row[1]), 14, TEXT, True)
        x = b.right(name) + 10
        tags = ([tr("Solo ", "Only ") + games[0].title] if len(o.games) == 1 and not st.scope else []) + \
               ([tr("Al reiniciar el juego", "After restarting the game")] if o.restart else [])
        for s in tags:
            w = self.font(11).measure(s) / self.s + 16
            b.panel(x, y + 13, w, 19, 9, OVER)
            b.text(x + 8, y + 22, s, 11, DIM)
            x += w + 6
        y1 = b.bottom(b.text(LEFT + 18, y + 36, tr(o.about, row[7]), 12.5, DIM, anchor="nw", width=440))
        more = []
        best = self.best(o)
        if now != best:
            b.link(LEFT + 18, y1 + 11, tr("Recomendado: ", "Recommended: ") + self.value(o.key, best), lambda: self.change({o.key: best}), bg=BOX)
            y1 += 22
        for g in games[1:]:
            if st.get(g, o.key) != now:
                more.append("%s: %s" % (g.title, self.value(o.key, st.get(g, o.key))))
        if more:
            b.text(LEFT + 18, y1 + 10, tr("Ahora mismo, en ", "Right now, in ") + ", ".join(more), 12.5, WARN)
            y1 += 20
        h = max(y1 + 12 - y, 60)
        self.control(o.key, y + h / 2, now)
        return y + h

    def value(self, key, v):
        row = c.TABLE[key]
        if key == ("video", "scale"):
            return tr("%dx (%d líneas)", "%dx (%d lines)") % (v, 240 * v)
        s = word(key, base.value_text(row, v))
        if key[0] in ("video", "audio", "game") and s.endswith("%") and c.SPANISH:
            s = s[:-1] + " %"
        return " ".join(s.split())

    def control(self, key, y, now):
        """what changes the option, at the right end of its row; y is its middle"""
        b, values, right = self.view, c.TABLE[key][5], LEFT + WIDE - 18
        names = [self.value(key, v) for v in values]
        if values == [0, 1] and names == [word(key, "Off"), word(key, "On")]:
            b.switch(right - 44, y - 12, now)
            if not self.busy:
                b.areas.append(Area((right - 60, y - 24, right + 10, y + 24), lambda: self.change({key: int(not now)})))
            return
        if len(values) > 8:
            return self.slider(key, y, now, values, right)
        widths = [max(self.font(12.5, True).measure(s) / self.s + 20, 40) for s in names]
        if sum(widths) + 6 <= 366:
            x = right - sum(widths) - 6
            b.panel(x, y - 17, sum(widths) + 6, 34, 10, BG, LINE)
            x += 3
            for v, s, w in zip(values, names, widths):
                on = v == now
                b.button(x, y - 14, w, 28, lambda v=v: self.change({key: v}), r=8, look=(ACCENT, ACCENT, ACCENT) if on else (BG, OVER, BG))
                b.text(x + w / 2, y, s, 12.5, "#ffffff" if on else DIM, on, "center")
                x += w
            return
        i = values.index(now) if now in values else sum(v < now for v in values)
        w = 230
        b.panel(right - w, y - 17, w, 34, 10, BG, LINE)
        b.text(right - w / 2, y, self.value(key, now), 13, TEXT, True, "center")
        for d, x, glyph in ((-1, right - w + 3, "\ue76b"), (1, right - 35, "\ue76c")):
            can = 0 <= i + d < len(values)
            b.button(x, y - 14, 32, 28, (lambda v=values[i + d]: self.change({key: v})) if can else None, r=8, look=(BG, OVER, BG))
            b.icon(x + 16, y + 1, glyph, 11, TEXT if can else LINE)

    def slider(self, key, y, now, values, right):
        b, wide, tag = self.view, 230, ".".join(key)
        most = max(self.font(13, True).measure(self.value(key, v)) for v in values) / self.s
        x0 = right - max(74, most + 22) - wide
        state = dict(v=now, saved=0.0)

        def draw(v):
            i = min(range(len(values)), key=lambda n: abs(values[n] - v))
            x = x0 + wide * i / (len(values) - 1)
            b.delete(tag)
            b.panel(x0 - 3, y - 3, wide + 6, 6, 3, LINE, tag=tag)
            middle = x0 + wide * values.index(0) / (len(values) - 1) if values[0] < 0 else x0 - 3
            a, z = sorted((middle, x))
            if z - a > 6:
                b.panel(a, y - 3, z - a, 6, 3, ACCENT, tag=tag)
            b.dot(x, y, 9, "#ffffff", tag)
            b.text(right, y, self.value(key, v), 13, TEXT, True, "e", tag=tag)

        def slide(x):
            v = values[min(max(round((x - x0) / wide * (len(values) - 1)), 0), len(values) - 1)]
            if v != state["v"]:
                state["v"] = v
                draw(v)
                if time.monotonic() - state["saved"] > 0.25:        # a running game follows the mouse
                    state["saved"] = time.monotonic()
                    self.save({key: v})

        def nudge(d):
            i = min(range(len(values)), key=lambda n: abs(values[n] - state["v"])) + d
            if 0 <= i < len(values):
                self.change({key: values[i]})
        draw(now)
        if not self.busy:
            b.areas.append(Area((x0 - 12, y - 17, right, y + 17), lambda: self.change({key: state["v"]}), slide=slide, nudge=nudge))

    # ---- the pages' own parts ------------------------------------------------------------------------------------------
    def drawing(self, game, w, h):
        """the game's picture; a plain box until the window is up, as the first one takes a moment"""
        if not self.art:
            return self.panel(w, h, 12, OVER)
        size = self.px(w), self.px(h)
        return self.image((game, *size), lambda: ART[game](*size).png())

    def top_play(self, y):
        b, st = self.view, self.state
        for i, g in enumerate(c.GAMES):
            x, on = LEFT + i * 438, g is st.game
            b.button(x, y, 426, 134, lambda g=g: self.do(st.choose_game, g), on, 16)
            b.picture(x + 8, y + 8, self.drawing(g.key, 157, 118))
            b.text(x + 184, y + 44, g.title, 18, TEXT if on else DIM, True)
            ready = sum(bool(g.installed(k)) for k in g.discs)
            isos = sum(bool(st.disc(k)) for k in g.discs)
            b.text(x + 184, y + 72, tr("%d de %d discos encontrados", "%d of %d discs found") % (isos, len(g.discs)), 12.5, DIM)
            b.dot(x + 189, y + 95, 4, GOOD if ready else LINE)
            b.text(x + 200, y + 94, (tr("%d idioma listo", "%d language ready") if ready == 1 else tr("%d idiomas listos", "%d languages ready")) % ready, 12.5, DIM)
        y += 162
        g = st.game
        self.heading(y, tr("Idioma", "Language"), tr("Lo da el disco. Con punto verde, listo para jugar.", "It comes from the disc. Green dot: ready to play."))
        for i, boot in enumerate([*g.discs, None]):
            x, y1 = LEFT + i % 4 * 219, y + 18 + i // 4 * 58
            if boot is None:
                b.button(x, y1, 207, 50, self.add_disc, look=(BG, OVER, LINE))
                b.text(x + 103, y1 + 25, tr("+  Añadir ISO…", "+  Add a disc image…"), 13, DIM, anchor="center")
                continue
            _, language, country = g.discs[boot]
            ready, disc = g.installed(boot), st.disc(boot)
            b.button(x, y1, 207, 50, (lambda k=boot: self.do(st.choose, k)) if ready or disc else self.add_disc, boot == st.boot)
            b.text(x + 14, y1 + 17, language, 14, TEXT if ready or disc else DIM, True)
            b.text(x + 14, y1 + 35, country if ready or disc else tr("%s · falta la ISO", "%s · no image") % country, 11.5, DIM)
            if ready:
                b.dot(x + 190, y1 + 17, 4, GOOD)
        y += 18 + (len(g.discs) // 4 + 1) * 58 + 22
        y = self.cards(y, tr("Calidad", "Quality"), options.QUALITY, self.whose())
        full = all(st.get(k, ("video", "fullscreen")) for k in st.games())
        have, on = bool(st.pack(g)), st.pack_on(g)
        for x, label, value, act in (
                (LEFT, tr("Pantalla completa", "Full screen"), full, lambda: self.change({("video", "fullscreen"): int(not full)})),
                (LEFT + 438, tr("Texturas HD de ", "HD textures of ") + g.title, have and on,
                 (lambda: self.do(st.set_pack, g, not on)) if have else lambda: self.pick_pack(g))):
            b.button(x, y, 426, 46, act)
            b.text(x + 16, y + 23, label, 13.5)
            b.switch(x + 366, y + 11, value)
        return y + 66

    def whose(self):
        s = self.state.scope
        return tr("Para los dos juegos", "For both games") if not s else tr("Solo para ", "Only for ") + next(g.title for g in c.GAMES if g.key == s)

    def cards(self, y, title, presets, more=""):
        b, st = self.view, self.state
        now, n = st.chosen(presets), len(presets)
        self.heading(y, title, more if now else more + (" · " if more else "") + tr("ahora, a tu manera", "now, your own mix"))
        w = (WIDE - 12 * (n - 1)) / n
        scene = presets is options.LIGHTS
        h = 58 + (92 if scene else 0)
        for i, (key, name, what, values) in enumerate(presets):
            x = LEFT + i * (w + 12)
            b.button(x, y + 18, w, h, lambda v=values: self.change(c.video(v)), key == now)
            if scene:
                size = self.px(w - 12), self.px(88)
                b.picture(x + 6, y + 24, self.image(("room", key, *size), lambda v=values: shapes.room(*size, v).png()))
            b.text(x + 14, y + 18 + h - 38, one(name), 14, TEXT, True)
            b.text(x + 14, y + 18 + h - 18, one(what), 12, DIM)
        return y + 18 + h + 24

    def top_screen(self, y):
        b, st, y = self.view, self.state, y + 12
        games = st.games()
        now = st.get(games[0], c.SHAPE)
        same = all(st.get(g, c.SHAPE) == now for g in games)
        narrow = " ".join(g.narrow for g in games if g.narrow) if now else ""
        about = next((one(s[3]) for s in options.SHAPES if s[0] == now), "")
        self.heading(y, tr("Forma de la imagen", "Shape of the picture"), about if same else tr("Ahora cada juego tiene la suya.", "Now each game has its own."))
        mine = self.root.winfo_screenwidth() / self.root.winfo_screenheight()
        for i, (value, name, aspect, _) in enumerate(options.SHAPES):
            x, on = LEFT + i * 219, same and value == now
            b.button(x, y + 18, 207, 92, lambda v=value: self.change({c.SHAPE: v}), on)
            w = 38 * min(max(aspect or mine, 4 / 3), 21 / 9)
            b.panel(x + 103 - w / 2, y + 33, w, 38, 4, ACCENT if on else LINE, ACCENT_HI if on else DIM, 1.5)
            b.text(x + 103, y + 91, one(name), 14, TEXT, True, "center")
        y += 126
        if narrow:
            b.text(LEFT, y, "Rugrats in Paris: " + narrow[0].lower() + narrow[1:], 12.5, DIM)
            y += 14
        return y + 10

    def top_light(self, y):
        y = self.cards(y + 12, tr("De un clic", "In one click"), options.LIGHTS)
        off = [g.title for g in self.state.games() if not self.state.get(g, ("video", "renderer")) or not self.state.get(g, ("video", "render_fixes"))]
        if off:
            self.view.link(LEFT, y - 6, tr("La luz necesita la gráfica y el orden de dibujo corregido. Activarlos",
                                           "Light needs the graphics card and the corrected drawing order. Switch them on"),
                           lambda: self.change({("video", "renderer"): 1, ("video", "render_fixes"): 1}), color=WARN)
            y += 20
        return y

    def top_colour(self, y):
        b, st, y = self.view, self.state, y + 12
        games = st.games()
        now = st.get(games[0], c.LOOK)
        same = all(st.get(g, c.LOOK) == now for g in games)
        self.heading(y, tr("Estilo", "Style"))
        n = len(options.LOOKS)
        w = (WIDE - 8 * (n - 1)) / n
        for v, name in enumerate(options.LOOKS):
            x = LEFT + v * (w + 8)
            b.button(x, y + 18, w, 116, lambda v=v: self.change({c.LOOK: v}), same and v == now)
            size = self.px(w - 12), self.px((w - 12) * 0.75)
            game = (self.state.game if self.state.game in games else games[0]).key
            b.picture(x + 6, y + 24, self.image((game, v, *size), lambda v=v: shapes.looked(self.small(game, size), v).png()))
            b.text(x + w / 2, y + 118, one(name), 12, TEXT, True, "center")
        return y + 158

    def small(self, game, size):
        if (game, size) not in self.packs:
            self.packs[game, size] = ART[game](*size)
        return self.packs[game, size]

    def end_controls(self, y):
        b, st, y = self.view, self.state, y + 12
        g = st.games()[0]
        keys, pads = st.bindings(g)
        same = all(st.bindings(k) == (keys, pads) for k in st.games())
        self.heading(y, tr("Botones de la PlayStation", "PlayStation buttons"), tr("Pulsa uno para cambiarlo.", "Press one to change it.") if same else
                     tr("Los de %s; el otro juego tiene los suyos.", "%s's; the other game has its own.") % g.title, DIM if same else WARN)
        half = (len(base.BINDINGS) + 1) // 2
        top, w = y + 20, 426
        for side in (0, 1):
            x = LEFT + side * 438
            b.panel(x, top, w, 30 + half * 40 + 6, 12, BOX, LINE)
            b.text(x + 126, top + 18, tr("Teclado", "Keyboard"), 12, DIM)
            b.text(x + 266, top + 18, tr("Mando", "Pad"), 12, DIM)
        pad_names = dict(base.PAD_BUTTONS)
        for i, r in enumerate(base.BINDINGS):
            x, y1 = LEFT + i // half * 438, top + 30 + i % half * 40
            b.text(x + 18, y1 + 19, key_word(r[0]), 13.5, TEXT, True)
            wait = self.waiting == i
            b.button(x + 118, y1 + 3, 132, 32, lambda i=i: self.wait(i), wait, 8, None if wait else (BG, OVER, LINE))
            b.text(x + 184, y1 + 19, tr("Pulsa una tecla…", "Press a key…") if wait else key_word(base.key_name(keys[i])), 12.5,
                   ACCENT_HI if wait else TEXT, anchor="center")
            b.button(x + 258, y1 + 3, 152, 32, lambda i=i, at=(x + 258, y1 + 36): self.pad_menu(i, at), r=8, look=(BG, OVER, LINE))
            b.text(x + 334, y1 + 19, key_word(pad_names[pads[i]]), 12.5, anchor="center")
        return top + 30 + half * 40 + 6 + 26

    def wait(self, i):
        self.waiting = i
        self.note = (tr("Pulsa la tecla nueva para %s. Esc: dejarla como está.", "Press the new key for %s. Esc: leave it.") % key_word(base.BINDINGS[i][0]), ACCENT_HI)
        self.draw_page()
        self.draw_foot()

    def stop_waiting(self, note=("", DIM)):
        self.waiting, self.note = None, note
        self.draw_page()
        self.draw_foot()

    def pad_menu(self, i, at):
        m = tk.Menu(self.root, tearoff=0, bg=BOX, fg=TEXT, activebackground=ACCENT, activeforeground="#ffffff", bd=0, font=self.font(12.5))
        for key, name in base.PAD_BUTTONS:
            m.add_command(label="  %s  " % key_word(name), command=lambda k=key: self.do(self.state.bind, "pad_", i, k))
        b = self.view
        m.tk_popup(b.winfo_rootx() + self.px(at[0]), b.winfo_rooty() + round(self.px(at[1]) - b.canvasy(0)))

    def top_textures(self, y):
        b, st = self.view, self.state
        for g in st.games():
            text, warn = st.pack_text(g)
            have, on = bool(st.pack(g)), st.pack_on(g)
            b.panel(LEFT, y, WIDE, 112, 14, BOX, LINE)
            b.picture(LEFT + 8, y + 8, self.drawing(g.key, 128, 96))
            b.text(LEFT + 156, y + 28, g.title, 16, TEXT, True)
            b.text(LEFT + 156, y + 48, text, 13, WARN if warn else DIM, anchor="nw", width=440)
            b.switch(LEFT + WIDE - 62, y + 18, on and have)
            if not self.busy:
                b.areas.append(Area((LEFT + WIDE - 78, y + 6, LEFT + WIDE - 8, y + 54), (lambda g=g, on=on: self.do(st.set_pack, g, not on)) if have else
                                    lambda g=g: self.pick_pack(g)))
            b.button(LEFT + WIDE - 178, y + 62, 160, 36, lambda g=g: self.pick_pack(g), look=(OVER, LINE, LINE))
            b.text(LEFT + WIDE - 98, y + 80, tr("Elegir carpeta…", "Pick a folder…"), 13, anchor="center")
            y += 124
        for g in st.games():
            if g.key not in self.mods:
                self.mods[g.key] = st.mods(g)
            mods = self.mods[g.key]
            if not mods:
                continue
            y += 14
            self.heading(y, "Mods · " + g.title, tr("Cuentan al abrir el juego. Los nuevos van en su carpeta mods.", "They count when the game starts. New ones go in its mods folder."))
            y = top = y + 20
            for n, m in enumerate(mods):
                if n:
                    b.create_line(self.px(LEFT + 18), self.px(y), self.px(LEFT + WIDE - 18), self.px(y), fill=LINE)
                b.text(LEFT + 18, y + 20, m["name"] or m["id"], 14, TEXT, True)
                about = m["error"] or m["description"]
                b.text(LEFT + 18, y + 40, about if len(about) < 110 else about[:108] + "…", 12.5, WARN if m["error"] else DIM)
                b.switch(LEFT + WIDE - 62, y + 18, m["on"])
                if not self.busy and not m["error"]:
                    b.areas.append(Area((LEFT + WIDE - 78, y + 4, LEFT + WIDE - 8, y + 56), lambda g=g, m=m: self.set_mod(g, m)))
                y += 60
            b.tag_lower(b.panel(LEFT, top, WIDE, y - top, 12, BOX, LINE))
            y += 12
        return y + 14

    def set_mod(self, g, m):
        self.mods.pop(g.key, None)
        self.do(self.state.set_mod, g, m["id"], not m["on"])

    # ---- the bar at the bottom -------------------------------------------------------------------------------------
    def draw_foot(self):
        b, st, was = self.foot, self.state, self.foot.start()
        folder, disc = st.folder, st.disc()
        right = LEFT + WIDE
        if self.busy:
            name, share = self.busy
            b.text(LEFT, 30, name, 13)
            b.text(right, 30, "%d %%" % (share * 100), 13, DIM, anchor="e")
            b.panel(LEFT, 48, WIDE, 12, 6, BOX)
            b.panel(LEFT, 48, max(12, round(WIDE * share)), 12, 6, ACCENT)
            b.finish(was)
            return
        label = (tr("JUGAR", "PLAY") if folder else tr("PREPARAR Y JUGAR", "BUILD AND PLAY") if disc else tr("BUSCAR LA ISO…", "FIND THE DISC…"))
        b.button(right - 240, 15, 240, 54, self.go, r=14, look=(ACCENT, ACCENT_HI, ACCENT))
        b.text(right - 120, 42, label, 17, "#ffffff", True, "center")
        note, color = self.note
        name = "%s · %s" % (st.game.title, " · ".join(st.game.discs[st.boot][1:]))
        if not note:
            note = (tr("Hay mejoras sin aplicar: pulsa Preparar otra vez.", "There are improvements to apply: press Build again.") if folder and disc and self.old() else
                    name if folder else
                    tr("La primera vez se crea el juego a partir de tu disco: un par de minutos.", "The first time, the game is made from your disc: a couple of minutes.") if disc else
                    tr("Falta la imagen de este disco (.bin o .cue).", "This disc's image (.bin or .cue) is missing."))
        b.text(LEFT, 28, note, 13, color, width=590)
        x = LEFT
        for label, act in ((tr("Abrir carpeta", "Open folder"), lambda: os.startfile(folder)), (tr("Preparar otra vez", "Build again"), self.prepare)):
            if folder and (disc or act != self.prepare):
                x = b.link(x, 58, label, act, bg=SIDE_BG) + 18
        b.finish(was)

    def old(self):
        """is the game older than its sources? Asked once per game: it reads them all"""
        key = self.state.folder
        if not self.art:
            return False                        # not before the window is up
        if ("old", key) not in self.packs:
            self.packs["old", key] = self.state.outdated()
        return self.packs["old", key]

    # ---- keys ------------------------------------------------------------------------------------------------------
    def step(self, d):
        spots = [(b, i) for b in self.boards for i in range(len(b.areas))]
        if spots and self.waiting is None:
            now = next((n for n, (b, i) in enumerate(spots) if b.at == i), None)
            b, i = spots[(now + d) % len(spots) if now is not None else 0]
            b.point(i)
            if b is self.view:                  # and in sight
                top, box = b.canvasy(0) / self.s, b.areas[i].box
                if box[1] < top + 20 or box[3] > top + H - FOOT - 20:
                    self.scroll((box[1] + box[3]) / 2 - top - (H - FOOT) / 2)
        return "break"

    def key(self, e):
        if self.waiting is not None:
            i = self.waiting
            if e.keycode == 27:
                self.stop_waiting()
            elif base.key_reserved(e.keycode):
                self.stop_waiting((tr("Esa tecla la usa el juego para otra cosa. Elige otra.", "The game uses that key for something else. Pick another."), WARN))
            else:
                self.waiting = None
                self.do(self.state.bind, "key_", i, e.keycode)
            return "break"
        spot = next(((b, b.areas[b.at]) for b in self.boards if b.at is not None and b.at < len(b.areas)), (None, None))[1]
        if e.keysym in ("space", "Return") and spot:
            spot.act()
        elif e.keysym == "Return":
            self.go()
        elif e.keysym in ("Left", "Right") and spot and spot.nudge:
            spot.nudge(-1 if e.keysym == "Left" else 1)
        elif e.keysym in ("Up", "Down"):
            self.scroll(-60 if e.keysym == "Up" else 60)

    # ---- actions -------------------------------------------------------------------------------------------------
    def do(self, act, *args, all=False):
        """a change; whatever goes wrong is told, never silent"""
        self.note = ("", DIM)
        ok = True
        try:
            act(*args)
        except (OSError, base.InstallError) as e:
            self.note = (tr("No se ha podido guardar: %s", "Couldn't be saved: %s") % (getattr(e, "strerror", None) or e), WARN)
            ok = False
        self.seen = self.state.seen()
        if all:
            self.draw_side()
        self.draw_page()
        self.draw_foot()
        return ok

    def save(self, values):
        try:
            self.state.put(values)
        except OSError:
            pass                                # told when the mouse is let go: that saves again
        self.seen = self.state.seen()

    def change(self, values):
        """settings: saved at once, in every game and language they are for"""
        if self.do(self.state.put, values):
            games = {g.key: g for k in values for g in self.state.games(k)}.values()
            restart = any(o.restart and o.key in values for o in options.every())
            self.note = (tr("Guardado en %s.", "Saved in %s.") % tr(" y ", " and ").join(g.title for g in games) + " " +
                         (tr("Parte cuenta desde la próxima vez que abras el juego.", "Some of it counts from the next time you start the game.") if restart else
                          tr("Si está abierto, lo verás al momento.", "If it is running, you see it at once.")), GOOD)
            self.draw_foot()

    def add_disc(self):
        path = filedialog.askopenfilename(parent=self.root, title=tr("Elige la imagen de tu disco", "Pick your disc's image"),
                                          filetypes=[(tr("Imagen de disco", "Disc image"), "*.bin *.cue *.img"), ("*", "*.*")])
        if not path:
            return
        st = self.state
        boot, why = st.add_disc(path)
        if boot:
            folder = os.path.dirname(os.path.abspath(path))
            st.notes.d["folders"] = list(dict.fromkeys(st.notes.d.get("folders", []) + [folder]))
            st.scan([folder])                   # its neighbours are probably the other languages
            st.choose_game(c.WHOSE[boot])
            self.note = (tr("Disco reconocido: %s, %s (%s).", "Disc recognised: %s, %s (%s).") % (st.game.title, *st.game.discs[boot][1:]), GOOD)
        else:
            self.note = (why, WARN)
        self.draw()

    def pick_pack(self, g):
        folder = filedialog.askdirectory(parent=self.root, mustexist=True, title=tr("Elige la carpeta del pack de texturas de ", "Pick the folder of the texture pack for ") + g.title)
        if folder:
            why = []
            if self.do(lambda: why.append(self.state.pick_pack(g, folder))):
                self.note = (why[0], WARN) if why[0] else (tr("Texturas activadas.", "Textures switched on."), GOOD)
            self.draw_foot()

    def go(self):
        if self.busy:
            return
        if self.state.folder:
            self.play()
        elif self.state.disc():
            self.prepare(True)
        else:
            self.add_disc()

    def play(self):
        try:
            self.game = self.state.play(), self.state.folder
            self.note = (tr("Abriendo el juego… Deja esta ventana abierta y cambia lo que quieras: se ve al momento.",
                            "Starting the game… Leave this window open and change what you like: you see it at once."), GOOD)
            self.root.after(6000, self.started)
        except OSError as e:
            self.note = (str(e), WARN)
        self.draw_foot()

    def started(self):
        run, folder = self.game
        if run.poll():
            self.note = (tr("El juego se ha cerrado al arrancar. Detalles en rugrats.log (Abrir carpeta).",
                            "The game closed while starting. Details in rugrats.log (Open folder)."), WARN)
            self.draw_foot()

    def prepare(self, play=False):
        st, name = self.state, "%s · %s" % (self.state.game.title, self.state.game.discs[self.state.boot][1])
        self.busy = [tr("Preparando %s. Puedes seguir a lo tuyo.", "Building %s. Carry on with your things.") % name, 0.0]
        self.note = ("", DIM)
        self.draw()

        def work():
            try:
                st.prepare(lambda line: None, lambda f: self.news.put(("share", f)))
                self.news.put(("done", play))
            except base.InstallError as e:
                self.news.put(("failed", str(e)))
            except Exception as e:              # a thread's error would be lost
                self.news.put(("failed", "%s: %s" % (type(e).__name__, e)))
        threading.Thread(target=work, daemon=True).start()

    def listen(self):
        """news of a build, and of settings changed somewhere else: the menu of a running game writes them too"""
        last = None
        while not self.news.empty():
            what, value = self.news.get()
            if what == "share":
                last = min(max(value, self.busy[1]), 1.0)
                continue
            self.busy = last = None
            self.packs.clear()
            self.mods.clear()
            if what == "failed":
                self.note = (tr("No se ha podido preparar.", "It couldn't be built."), WARN)
                self.draw()
                messagebox.showerror("Rugrats", value, parent=self.root)
            else:
                self.note = (tr("Listo para jugar.", "Ready to play."), GOOD)
                self.draw()
                if value:
                    self.play()
        if last is not None and self.busy and int(last * 100) != int(self.busy[1] * 100):
            self.busy[1] = last
            self.draw_foot()
        if time.monotonic() - self.looked > 1 and not self.view.held:
            self.looked = time.monotonic()
            seen = self.state.seen()
            if seen != self.seen:
                self.seen = seen
                self.draw_page()
        self.root.after(150, self.listen)

    def shown(self):
        """the window is up: the pictures that take longer"""
        self.art = True
        self.root.iconphoto(True, self.image("icon", lambda: shapes.reptar_art(64, 46).png()))
        self.draw()
        self.listen()

    def close(self):
        if self.busy:
            messagebox.showinfo("Rugrats", tr("Se está preparando un juego. Espera a que termine; puedes minimizar la ventana.",
                                              "A game is being built. Wait until it ends; you can minimise the window."), parent=self.root)
        else:
            self.root.destroy()


def main(state):
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Rugrats.Configurator")
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    root.withdraw()
    root.title("Rugrats")
    root.configure(bg=BG)
    root.resizable(False, False)
    root.report_callback_exception = lambda kind, e, tb: messagebox.showerror("Rugrats", "%s: %s" % (kind.__name__, e), parent=root)
    w = Window(root, state)
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    y = max(0, (root.winfo_screenheight() - root.winfo_reqheight()) // 2 - w.px(30))
    root.geometry("+%d+%d" % (x, y))
    root.deiconify()
    base.dark_titlebar(root)
    root.after(30, w.shown)
    root.mainloop()
    return w
