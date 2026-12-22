"""The configurator's window. It draws a State (configurator.py) on one canvas, again after every change."""
import ctypes
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox

import configurator as c
import shapes

tr, base = c.tr, c.base
W, H = 1040, 724
BG, BOX, OVER, LINE = "#15111d", "#221b30", "#30264a", "#3a2f55"
TEXT, DIM, ACCENT, ACCENT_HI, PICKED = "#f1edf9", "#a59bbd", "#8b5cf6", "#a57ff9", "#33255c"
GOOD, WARN = "#6fd18a", "#ffc861"
ART = {"reptar": shapes.reptar_art, "paris": shapes.paris_art}


class Window:
    def __init__(self, root, state):
        self.root, self.state = root, state
        screen = root.winfo_screenwidth(), root.winfo_screenheight()
        self.s = min(ctypes.windll.user32.GetDpiForSystem() / 96, screen[0] * 0.96 / W, screen[1] * 0.86 / H)
        self.images, self.fonts, self.areas, self.at, self.busy = {}, {}, [], None, None
        self.note, self.news, self.game = ("", DIM), queue.Queue(), None
        self.cv = tk.Canvas(root, width=self.px(W), height=self.px(H), bg=BG, highlightthickness=0, takefocus=1)
        self.cv.pack()
        self.cv.bind("<Motion>", lambda e: self.point(self.find(e.x, e.y)))
        self.cv.bind("<Leave>", lambda e: self.point(None))
        self.cv.bind("<Button-1>", lambda e: self.press(self.find(e.x, e.y)))
        root.bind("<Tab>", lambda e: self.step(1))
        root.bind("<Shift-Tab>", lambda e: self.step(-1))
        root.bind("<space>", lambda e: self.press(self.at))
        root.bind("<Return>", lambda e: self.press(self.at) if self.at is not None else self.go())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.cv.focus_set()
        self.draw()
        self.listen()

    # ---- drawing: sizes are for a 96 dpi screen ------------------------------------------------------------------
    def px(self, v):
        return round(v * self.s)

    def image(self, key, make):
        if key not in self.images:
            self.images[key] = tk.PhotoImage(master=self.root, data=make())
        return self.images[key]

    def panel(self, w, h, r, color, border="", line=1.0):
        key = (self.px(w), self.px(h), self.px(r), color, border, max(1, self.px(line)))
        return self.image(key, lambda: shapes.panel(*key))

    def font(self, size, bold=False):
        if (size, bold) not in self.fonts:
            self.fonts[size, bold] = tkfont.Font(self.root, family="Segoe UI Semibold" if bold else "Segoe UI", size=-self.px(size))
        return self.fonts[size, bold]

    def text(self, x, y, s, size=13, color=TEXT, bold=False, anchor="w", width=0):
        return self.cv.create_text(self.px(x), self.px(y), text=s, fill=color, anchor=anchor, width=self.px(width),
                                   font=self.font(size, bold))

    def button(self, x, y, w, h, act, picked=False, r=10, look=None):
        """A box; when it can be pressed it lights up under the mouse. look = (colour, lit colour, border)"""
        color, lit, border = look or ((PICKED, PICKED, ACCENT) if picked else (BOX, OVER, LINE))
        line = 2 if picked else 1
        plain, over = self.panel(w, h, r, color, border, line), self.panel(w, h, r, lit, ACCENT_HI, line)
        item = self.cv.create_image(self.px(x), self.px(y), image=plain, anchor="nw")
        if act and not self.busy:
            self.areas.append(((self.px(x), self.px(y), self.px(x + w), self.px(y + h)), act, item, plain, over))

    def dot(self, x, y, r, color):
        n = self.px(2 * r)

        def make():
            p = shapes.Picture(n, n)
            p.fill(shapes.ellipse(n / 2, n / 2, n / 2), color)
            return p.png()
        self.cv.create_image(self.px(x), self.px(y), image=self.image(("dot", n, color), make))

    def switch(self, x, y, on):
        self.cv.create_image(self.px(x), self.px(y), image=self.panel(40, 22, 11, ACCENT if on else LINE), anchor="nw")
        self.dot(x + (29 if on else 11), y + 11, 8, "#ffffff" if on else DIM)

    def heading(self, y, s, more="", color=DIM):
        i = self.text(312, y, s, 15, TEXT, True)
        if more:
            self.text(self.cv.bbox(i)[2] / self.s + 12, y + 1, more, 12.5, color)

    def draw(self):
        focus = self.at if self.at is not None and self.at < len(self.areas) else None
        self.cv.delete("all")
        self.areas = []
        self.text(24, 34, "Rugrats", 28, TEXT, True)
        self.text(24, 62, tr("Elige el juego, tu disco y a jugar", "Pick the game, your disc, and play"), 13, DIM)
        self.draw_games()
        self.draw_discs()
        self.draw_screen()
        self.draw_quality()
        self.draw_textures()
        self.draw_foot()
        self.at = None
        self.point(focus if focus is not None and focus < len(self.areas) else None)

    def draw_games(self):
        st = self.state
        for i, g in enumerate(c.GAMES):
            y, on = 88 + i * 276, g is st.game
            self.button(24, y, 260, 262, lambda g=g: self.do(st.choose_game, g), on, 16)
            size = self.px(248), self.px(186)
            self.cv.create_image(self.px(30), self.px(y + 6), anchor="nw",
                                 image=self.image((g.key, *size), lambda: ART[g.key](*size).png()))
            self.text(40, y + 212, g.title, 17, TEXT if on else DIM, True)
            ready = sum(bool(g.installed(b)) for b in g.discs)
            isos = sum(bool(st.disc(b)) for b in g.discs)
            self.text(40, y + 237, tr("%d de %d ISOs · %d para jugar ya", "%d of %d discs · %d ready to play") % (isos, len(g.discs), ready), 12, DIM)

    def draw_discs(self):
        st, g = self.state, self.state.game
        self.heading(98, tr("Idioma", "Language"), tr("Lo da el disco: cada ISO trae el suyo", "It comes from the disc: each image has its own"))
        for i, boot in enumerate([*g.discs, None]):
            x, y = 312 + i % 4 * 178, 116 + i // 4 * 60
            if boot is None:
                self.button(x, y, 170, 52, self.add_disc, look=(BG, OVER, LINE))
                self.text(x + 85, y + 26, tr("+  Añadir ISO…", "+  Add a disc image…"), 13, DIM, anchor="center")
                continue
            _, language, country = g.discs[boot]
            ready, disc = g.installed(boot), st.disc(boot)
            self.button(x, y, 170, 52, (lambda b=boot: self.do(st.choose, b)) if ready or disc else self.add_disc, boot == st.boot)
            self.text(x + 14, y + 18, language, 14, TEXT if ready or disc else DIM, True)
            self.text(x + 14, y + 37, country if ready or disc else tr("%s · falta la ISO", "%s · no image") % country, 11.5, DIM)
            if ready:
                self.dot(x + 153, y + 18, 4, GOOD)

    def draw_screen(self):
        now = self.state.get("widescreen")
        self.heading(254, tr("Pantalla", "Screen"), next((s[3] for s in c.SHAPES if s[0] == now), "")
                     + (" " + self.state.game.narrow if now and self.state.game.narrow else ""))
        mine = self.root.winfo_screenwidth() / self.root.winfo_screenheight()
        for i, (value, name, aspect, _) in enumerate(c.SHAPES):
            x, on = 312 + i * 178, value == now
            self.button(x, 272, 170, 88, lambda v=value: self.do(self.state.put, widescreen=v, stretch2d=0), on)
            h = 36
            w = h * min(max(aspect or mine, 4 / 3), 21 / 9)
            self.cv.create_image(self.px(x + 85), self.px(272 + 31), image=self.panel(
                w, h, 4, ACCENT if on else LINE, ACCENT_HI if on else DIM, 1.5))
            self.text(x + 85, 272 + 69, name, 14, TEXT, True, "center")

    def draw_quality(self):
        st, now = self.state, self.state.quality
        self.heading(388, tr("Calidad", "Quality"), "" if now else tr("Ajustes propios (F1 dentro del juego)", "Your own settings (F1 in the game)"))
        for i, (key, name, what, values) in enumerate(c.QUALITY):
            x = 312 + i * 237.5
            self.button(x, 406, 229, 58, lambda v=values: self.do(lambda: st.put(**v)), key == now)
            self.text(x + 14, 406 + 20, name, 14, TEXT, True)
            self.text(x + 14, 406 + 41, what, 12, DIM)
        full = st.get("fullscreen")
        self.button(312, 474, 229, 40, lambda: self.do(st.put, fullscreen=int(not full)))
        self.text(326, 494, tr("Pantalla completa", "Full screen"), 13)
        self.switch(489, 483, full)
        if st.game.rates:
            fps, rates = st.get("fps"), st.game.rates
            self.button(549.5, 474, 229, 40, lambda: self.do(st.put, fps=next((r for r in rates if r > fps), rates[0])))
            self.text(563.5, 494, tr("Imágenes por segundo", "Frames per second"), 13)
            self.text(765, 494, "%d  ›" % fps, 14, TEXT, True, "e")

    def draw_textures(self):
        st = self.state
        text, warn = st.pack_text()
        have, on = bool(st.pack()), st.pack_on()
        self.heading(542, tr("Texturas HD", "HD textures"))
        self.button(312, 560, 704, 64, (lambda: self.do(st.set_pack, not on)) if have else self.pick_pack)
        self.switch(326, 581, on and have)
        self.text(382, 592, text, 13, WARN if warn else TEXT if on and have else DIM, width=440)
        self.button(852, 574, 150, 36, self.pick_pack, look=(OVER, LINE, LINE))
        self.text(927, 592, tr("Elegir carpeta…", "Pick a folder…"), 13, anchor="center")

    def draw_foot(self):
        st = self.state
        folder, disc = st.folder, st.disc()
        if self.busy:
            name, share = self.busy
            self.text(312, 658, name, 13)
            self.text(1016, 658, "%d %%" % (share * 100), 13, DIM, anchor="e")
            self.cv.create_image(self.px(312), self.px(676), image=self.panel(704, 12, 6, BOX), anchor="nw")
            self.cv.create_image(self.px(312), self.px(676), image=self.panel(max(12, round(704 * share)), 12, 6, ACCENT), anchor="nw")
            return
        label = (tr("JUGAR", "PLAY") if folder else tr("PREPARAR Y JUGAR", "BUILD AND PLAY") if disc else tr("BUSCAR LA ISO…", "FIND THE DISC…"))
        self.button(776, 646, 240, 54, self.go, r=14, look=(ACCENT, ACCENT_HI, ACCENT))
        self.text(896, 673, label, 17, "#ffffff", True, "center")
        note, color = self.note
        if not note:
            note = (tr("Hay mejoras sin aplicar: pulsa Preparar otra vez.", "There are improvements to apply: press Build again.") if folder and disc and st.outdated() else
                    tr("Todo listo.", "All set.") if folder else
                    tr("La primera vez se crea el juego a partir de tu disco: un par de minutos.", "The first time, the game is made from your disc: a couple of minutes.") if disc else
                    tr("Falta la imagen de este disco (.bin o .cue).", "This disc's image (.bin or .cue) is missing."))
        self.text(312, 660, note, 13, color, width=450)
        x = 312
        for label, act in ((tr("Abrir carpeta", "Open folder"), lambda: os.startfile(folder)), (tr("Preparar otra vez", "Build again"), self.prepare)):
            if folder and (disc or act != self.prepare):
                w = self.font(12).measure(label) / self.s + 20
                self.button(x - 10, 680, w, 26, act, r=8, look=(BG, OVER, BG))
                self.text(x, 693, label, 12, ACCENT_HI)
                x += w + 6

    # ---- mouse and keys ------------------------------------------------------------------------------------------
    def find(self, x, y):
        return next((i for i in range(len(self.areas) - 1, -1, -1)
                     if self.areas[i][0][0] <= x < self.areas[i][0][2] and self.areas[i][0][1] <= y < self.areas[i][0][3]), None)

    def point(self, i):
        if i == self.at:
            return
        for n, lit in ((self.at, False), (i, True)):
            if n is not None:
                self.cv.itemconfigure(self.areas[n][2], image=self.areas[n][4 if lit else 3])
        self.at = i
        self.cv.configure(cursor="hand2" if i is not None else "")

    def step(self, d):
        if self.areas:
            self.point((self.at + d) % len(self.areas) if self.at is not None else 0 if d > 0 else len(self.areas) - 1)
        return "break"

    def press(self, i):
        if i is not None and i < len(self.areas):
            self.areas[i][1]()

    # ---- actions -------------------------------------------------------------------------------------------------
    def do(self, act, *args, **values):
        """a change; whatever goes wrong is told, never silent"""
        self.note = ("", DIM)
        try:
            act(*args, **values)
        except (OSError, base.InstallError) as e:
            self.note = (tr("No se ha podido guardar: %s", "Couldn't be saved: %s") % (getattr(e, "strerror", None) or e), WARN)
        self.draw()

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

    def pick_pack(self):
        folder = filedialog.askdirectory(parent=self.root, mustexist=True, title=tr("Elige la carpeta del pack de texturas", "Pick the texture pack's folder"))
        if folder:
            why = []
            self.do(lambda: why.append(self.state.pick_pack(folder)))
            if why and why[0]:
                self.note = (why[0], WARN)
            elif why:
                self.note = (tr("Texturas activadas.", "Textures switched on."), GOOD)
            self.draw()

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
            self.note = (tr("Abriendo el juego… Dentro, F1 abre las opciones.", "Starting the game… In it, F1 opens the options."), GOOD)
            self.root.after(4000, self.started)
        except OSError as e:
            self.note = (str(e), WARN)
        self.draw()

    def started(self):
        run, folder = self.game
        if run.poll():
            self.note = (tr("El juego se ha cerrado al arrancar. Detalles en rugrats.log (Abrir carpeta).",
                            "The game closed while starting. Details in rugrats.log (Open folder)."), WARN)
        else:
            self.note = ("", DIM)
        self.draw()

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
        last = None
        while not self.news.empty():
            what, value = self.news.get()
            if what == "share":
                last = min(max(value, self.busy[1]), 1.0)
                continue
            self.busy = last = None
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
            self.draw()
        self.root.after(150, self.listen)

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
    icon = w.image("icon", lambda: shapes.reptar_art(64, 46).png())
    root.iconphoto(True, icon)
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    y = max(0, (root.winfo_screenheight() - root.winfo_reqheight()) // 2 - w.px(30))
    root.geometry("+%d+%d" % (x, y))
    root.deiconify()
    base.dark_titlebar(root)
    root.mainloop()
    return w
