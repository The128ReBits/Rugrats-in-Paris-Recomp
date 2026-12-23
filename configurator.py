"""The configurator: both games in one window. Pick a game and a disc (= a language), change any setting, press Play.

usage: Configurator.bat, or  python -I configurator.py [--status]        (--status: what it finds, as text)

It keeps its own notes in build/configurator.json. Everything else goes where the games look for it: rugrats.ini and
mods/ next to each program; a game that is running takes most changes at once. Disc images are only read. Building,
disc checks and ini handling are the engine's own launcher (REPTAR_RECOMP, or ../reptar-recomp/recomp). The settings
themselves are listed in tools/options.py and drawn by tools/window.py.
"""
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.abspath(os.environ.get("REPTAR_RECOMP") or os.path.join(HERE, "..", "reptar-recomp", "recomp"))
if not os.path.isfile(os.path.join(ENGINE, "launcher.py")):
    ctypes.windll.user32.MessageBoxW(None, "The engine is missing. It goes in:\n" + ENGINE, "Rugrats", 0x10)
    sys.exit(1)
sys.path[:0] = [ENGINE, os.path.join(ENGINE, "tools"), os.path.join(HERE, "tools")]
import launcher as base  # noqa: E402
import options  # noqa: E402
from psxdisc import Disc  # noqa: E402

NOTES = os.environ.get("RUGRATS_CONFIGURATOR") or os.path.join(HERE, "build", "configurator.json")
BUILDS = os.environ.get("RUGRATS_BUILDS")       # tests: both games are built and kept in here
SPANISH = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A
PACK, LINK = "hd_textures", "hd_folder"         # the mod's folder: a pack that lies there, or one that is elsewhere
LIST = "files.txt"                              # in a pack: "# game", then the pictures it should have
JOBS = max(1, (os.cpu_count() or 4) // 4)       # the PC stays usable while a game is built


def tr(es, en):
    return es if SPANISH else en


# ---- the games ---------------------------------------------------------------------------------------------------
class Game:
    def __init__(self, key, title, exe, discs, rates, narrow=""):
        self.key, self.title, self.exe, self.rates = key, title, exe, rates
        self.narrow = narrow                    # what stays 4:3 on a wide screen, in words
        self.discs = discs                      # boot program -> (folder, language, country)

    def folders(self, boot):
        """where this disc's game may be, the usual place last"""
        name = self.discs[boot][0]
        if BUILDS:
            return [os.path.join(BUILDS, self.key, name)]
        if self.key == "paris":
            return [os.path.join(HERE, "build", name)]
        build = os.path.join(os.path.dirname(ENGINE), "build")
        return [d for d in (base.cfg_load().get("install_dir"), build) if d] + [os.path.join(build, name)]

    def installed(self, boot):
        """the folder with this disc's game built, or None"""
        for d in self.folders(boot):
            exe = os.path.join(d, self.exe)
            if os.path.isfile(exe) and os.path.isfile(os.path.join(d, "rugrats.ini")):
                region = base.built_for(exe) if self.key == "reptar" else None
                if self.key == "paris" or (region.boot if region else "SLUS_006.50") == boot:   # older builds don't
                    return d                                                                    # say it: all USA
        return None

    def build(self, boot, disc, log, progress):
        d = self.installed(boot) or self.folders(boot)[-1]
        disc = base.resolve_disc(disc)
        if self.key == "reptar":
            lines = [0]

            def on_line(line):
                if line.startswith("cc "):
                    lines[0] += 1
                    progress(0.3 + 0.7 * (1 - 0.95 ** lines[0]))
            base.install(disc, d, log=log, progress=lambda f: progress(0.25 * f), remember=False, on_line=on_line, jobs=JOBS)
            return d
        cc = base.find_cc()
        if not cc:
            raise base.InstallError(NO_CC)
        path = base.disc_for_ini(disc)
        run = subprocess.Popen([base.console_python(), "-I", os.path.join(HERE, "build_paris.py"), disc, "--out", d,
                                "--cc", cc, "--jobs", str(JOBS)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace", creationflags=base.NO_WINDOW)
        last = []
        for line in run.stdout:
            m = re.match(r"cc (\d+)/(\d+)", line)
            if m:
                progress(0.3 + 0.7 * int(m[1]) / int(m[2]))
            elif line.strip():
                last = (last + [line.rstrip()])[-12:]
                log(line.rstrip())
        if run.wait():
            raise base.InstallError(tr("No se ha podido preparar el juego:\n\n", "The game couldn't be built:\n\n") + "\n".join(last))
        base.ini_set(os.path.join(d, "rugrats.ini"), "game", "disc", path)
        return d


NO_CC = tr("Falta el compilador (clang), que convierte tu disco en el juego de PC.\n\nDescarga llvm-mingw (x86_64, ucrt) de\n"
           "%s\ny descomprímelo como carpeta \"toolchain\" al lado de esta.",
           "The compiler (clang) that turns your disc into the PC game is missing.\n\nGet llvm-mingw (x86_64, ucrt) from\n"
           "%s\nand unpack it as a folder named \"toolchain\" next to this one.") % base.TOOLCHAIN_URL
GAMES = [
    Game("reptar", "Search for Reptar", "Rugrats.exe", {
        "SLES_020.49": ("Spain", "Español", tr("España", "Spain")),
        "SLUS_006.50": ("USA", "English", tr("Estados Unidos", "United States")),
        "SLES_015.38": ("Europe", "English", tr("Europa", "Europe")),
        "SLES_016.69": ("France", "Français", tr("Francia", "France")),
        "SLES_016.70": ("Germany", "Deutsch", tr("Alemania", "Germany")),
        "SLES_016.71": ("Italy", "Italiano", tr("Italia", "Italy")),
        "SLES_016.72": ("Netherlands", "Nederlands", tr("Países Bajos", "Netherlands")),
    }, [60, 75, 100, 120, 144, 165, 240]),
    Game("paris", "Rugrats in Paris", "RugratsParis.exe", {
        "SLES_033.44": ("Spain", "Español", tr("España", "Spain")),
        "SLUS_011.16": ("USA", "English", tr("Estados Unidos", "United States")),
        "SLES_033.42": ("Europe", "English", tr("Europa", "Europe")),
        "SLES_033.43": ("France", "Français", tr("Francia", "France")),
    }, [], tr("Cuatro minijuegos siguen en 4:3.", "Four minigames stay 4:3.")),
]
WHOSE = {boot: g for g in GAMES for boot in g.discs}

# ---- the settings: how they are in rugrats.ini ------------------------------------------------------------------------
TABLE = {(r[2], r[3]): r for r in base.SETTINGS}
TABLE.update({k: ("", o[0], *k, *o[1:]) for k, o in options.OWN.items()})
FOR = {o.key: o.games for o in options.every()}                                 # which games have it
SHAPE, LOOK = ("video", "widescreen"), ("video", "look")
FRESH = {("video", k): v for k, v in dict(options.QUALITY[2][3], stretch2d=0).items()}      # in a game built from here


def video(values):
    return {("video", k): v for k, v in values.items()}


def default(key):
    if key[0] == "bindings":
        i = 2 if key[1].startswith("key_") else 3
        return next(b[i] for b in base.BINDINGS if b[1] == key[1][4:])
    return TABLE[key][4]


def read_ini(path):
    """{(section, key): text}, read the way Windows does: names in any case, the first one counts"""
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", "replace")
    out, section = {}, ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and "]" in line:
            section = line[1:line.index("]")].strip().lower()
        elif "=" in line and line[0] not in ";#":
            k, v = line.split("=", 1)
            out.setdefault((section, k.strip().lower()), v.strip())
    return out


# ---- the notes -------------------------------------------------------------------------------------------------------
class Notes:
    """discs found, last choices and texture folders, per game"""

    def __init__(self):
        try:
            with open(NOTES, encoding="utf-8") as f:
                self.d = json.load(f)
        except (OSError, ValueError):
            self.d = {}
        self.d.setdefault("discs", {})
        for g in GAMES:
            mine = self.d.setdefault(g.key, {})
            mine.setdefault("set", {}).update({"video." + k: v for k, v in mine.pop("video", {}).items()})

    def save(self):
        os.makedirs(os.path.dirname(NOTES), exist_ok=True)
        with open(NOTES + ".part", "w", encoding="utf-8") as f:
            json.dump(self.d, f, indent=1, ensure_ascii=False)
        os.replace(NOTES + ".part", NOTES)


def boot_of(path):
    """the boot program of a disc image, e.g. SLES_020.49; "" when it isn't one"""
    d = None
    try:
        d = Disc(base.resolve_disc(path))
        return d.boot_exe_name().lstrip("/")
    except (OSError, ValueError, KeyError, IndexError, UnicodeDecodeError, base.InstallError):
        return ""
    finally:
        if d:
            d.f.close()


def look_for_discs(folder, depth=2):
    """{boot program: image} of both games' discs in a folder and the ones inside it"""
    out = {}
    try:
        items = sorted(os.scandir(folder), key=lambda e: e.name.lower())
    except OSError:
        return out
    for e in items:
        try:
            if e.is_dir() and depth and not e.name.startswith(".") and e.name.lower() not in ("build", "node_modules", "mods"):
                for boot, path in look_for_discs(e.path, depth - 1).items():
                    out.setdefault(boot, path)
            elif e.name.lower().endswith((".bin", ".img")) and e.stat().st_size > 100 << 20:
                boot = boot_of(e.path)
                if boot in WHOSE:
                    out.setdefault(boot, os.path.normpath(e.path))
        except OSError:
            pass
    return out


# ---- texture packs ---------------------------------------------------------------------------------------------------
def pictures_of(folder):
    try:
        return [e for e in os.scandir(folder) if base.TEX_NAME.fullmatch(e.name)]
    except OSError:
        return []


def find_pack(folder):
    """The folder with the pictures, given the one the player picked: the pack, its textures folder, a mods folder or
    a game's. "" when there is none."""
    for sub in ("textures", "", PACK + "/textures", "mods/" + PACK + "/textures"):
        d = os.path.normpath(os.path.join(folder, sub))
        if pictures_of(d):
            return d
    return ""


def check_pack(folder):
    """dict: n pictures, damaged ones, missing ones, and the game it says it is for ("" = it doesn't say)"""
    have, damaged = set(), 0
    for e in pictures_of(folder):
        have.add(e.name.lower())
        damaged += e.stat().st_size < 60        # smaller than any PNG: a copy cut short
    game, names = "", []
    for p in (os.path.join(folder, LIST), os.path.join(os.path.dirname(folder), LIST)):
        try:
            with open(p, encoding="ascii") as f:
                lines = f.read().split("\n")
        except (OSError, ValueError):
            continue
        game = lines[0].lstrip("# ").strip()
        names = [x.strip().lower() for x in lines[1:] if x.strip()]
        break
    return dict(n=len(have), damaged=damaged, missing=sum(x not in have for x in names), game=game)


def use_pack(d, folder, on):
    """Switch the pack on or off in a built game. A pack that isn't in its mods folder is linked there, not copied."""
    ini = os.path.join(d, "rugrats.ini")
    others = [m for m in base.mods_enabled(ini) if m.lower() not in (PACK, LINK)]
    if on and folder:
        own = os.path.join(d, "mods", PACK, "textures")
        name = PACK
        if not (os.path.isdir(own) and os.path.samefile(own, folder)):
            name = LINK
            mod, link = os.path.join(d, "mods", LINK), os.path.join(d, "mods", LINK, "textures")
            os.makedirs(mod, exist_ok=True)
            if not (os.path.isdir(link) and os.path.samefile(link, folder)):
                if os.path.lexists(link):
                    os.rmdir(link)              # only the link: a folder with anything in it is refused
                import _winapi
                _winapi.CreateJunction(folder, link)
            with open(os.path.join(mod, "mod.ini"), "w", encoding="utf-8") as f:
                f.write("[mod]\nname = HD textures\ndescription = The texture folder chosen in the configurator\n"
                        "version = 1\napi = 3\n\n[textures]\nfolder = textures\n")
        others.append(name)
    base.mods_set_enabled(ini, others)


# ---- everything together: the window only draws this -------------------------------------------------------------------
class State:
    def __init__(self):
        self.notes = Notes()
        self.game = next((g for g in GAMES if g.key == self.notes.d.get("game")), GAMES[0])
        self.scan([os.path.dirname(HERE), HERE] + self.notes.d.get("folders", []))
        self.packs, self.inis = {}, {}
        self.scope = self.notes.d.get("scope", "")                              # whose settings: "" = both games'

    # -- discs
    def scan(self, folders):
        discs = self.notes.d["discs"]
        for boot in [b for b, p in discs.items() if not os.path.isfile(p)]:
            del discs[boot]
        for f in folders:
            for boot, path in look_for_discs(f).items():
                discs.setdefault(boot, path)
        for boot, g in WHOSE.items():           # and the ones the built games already use
            d = None if boot in discs else g.installed(boot)
            path = base.ini_str(os.path.join(d, "rugrats.ini"), "game", "disc") if d else ""
            if path and os.path.isfile(path):
                discs[boot] = path

    def add_disc(self, path):
        """returns (boot program, "") or ("", why not)"""
        if path.lower().endswith((".chd", ".pbp", ".iso", ".ecm")):
            return "", tr("Ese formato no sirve aquí: hace falta el .bin (o su .cue).", "That format won't do: the .bin (or its .cue) is needed.")
        boot = boot_of(path)
        if boot not in WHOSE:
            return "", (tr("Es otro disco de PlayStation (%s).", "It is another PlayStation disc (%s).") % boot if boot else
                        tr("No parece una imagen de disco de PlayStation.", "It doesn't look like a PlayStation disc image."))
        self.notes.d["discs"][boot] = os.path.normpath(base.resolve_disc(path))
        self.game = WHOSE[boot]
        self.choose(boot)
        return boot, ""

    def disc(self, boot=None):
        return self.notes.d["discs"].get(boot or self.boot, "")

    def boot_for(self, g):
        """the chosen disc: the last one, else one that is ready, else one there is an image of"""
        b = self.notes.d[g.key].get("boot")
        if b in g.discs:
            return b
        discs = list(g.discs)
        return next((x for x in discs if g.installed(x)), None) or next((x for x in discs if self.disc(x)), discs[0])

    @property
    def boot(self):
        return self.boot_for(self.game)

    def choose(self, boot):
        self.notes.d[self.game.key]["boot"] = boot
        self.notes.save()

    def choose_game(self, g):
        self.game = g
        self.notes.d["game"] = g.key
        self.notes.save()

    def choose_scope(self, scope):
        self.scope = self.notes.d["scope"] = scope
        self.notes.save()

    @property
    def folder(self):
        return self.game.installed(self.boot)

    def folders(self, g):
        """every built game, all languages"""
        return [d for d in (g.installed(b) for b in g.discs) if d]

    # -- settings: read from the chosen language's game; a change goes to the game in every language
    def games(self, key=None):
        """the games the settings page is about; with a key, those of them that have it"""
        return [g for g in GAMES if self.scope in ("", g.key) and g.key in FOR.get(key, options.BOTH)]

    def ini(self, d):
        path = os.path.join(d, "rugrats.ini")
        try:
            at = os.stat(path)
            at = at.st_mtime_ns, at.st_size
            if self.inis.get(path, (None,))[0] != at:
                self.inis[path] = at, read_ini(path)
            return self.inis[path][1]
        except (OSError, ValueError):
            return {}

    def seen(self):
        """changes when any of the shown settings do, e.g. from the menu of a running game"""
        out = []
        for g in GAMES:
            d = g.installed(self.boot_for(g))
            try:
                out.append((d, os.stat(os.path.join(d, "rugrats.ini")).st_mtime_ns if d else 0))
            except OSError:
                out.append((d, 0))
        return out

    def get(self, g, key):
        d, usual = g.installed(self.boot_for(g)), default(key)
        text = self.ini(d).get(key) if d else self.notes.d[g.key]["set"].get(".".join(key), FRESH.get(key))
        if text is None:
            return usual
        if isinstance(usual, str):
            return str(text).lower()
        m = re.match(r"\s*-?\d+", str(text))
        return int(m[0]) if m else 0

    def put(self, values, games=None):
        """values: {(section, key): value}; for the games the page is about, unless said"""
        for g in games or self.games():
            mine = {k: v for k, v in values.items() if g.key in FOR.get(k, options.BOTH)}
            self.notes.d[g.key]["set"].update({".".join(k): v for k, v in mine.items()})
            for d in self.folders(g):
                self.write(d, mine)
        self.notes.save()

    @staticmethod
    def write(d, values):
        for (section, key), v in values.items():
            base.ini_set(os.path.join(d, "rugrats.ini"), section, key, v)

    def chosen(self, presets):
        """the preset all shown games are on, or "" """
        return next((p[0] for p in presets if all(self.get(g, k) == v for g in self.games() for k, v in video(p[3]).items())), "")

    def bindings(self, g):
        """(keys, pad buttons) in the order of base.BINDINGS"""
        d = g.installed(self.boot_for(g))
        if d:
            return base.bindings_load(os.path.join(d, "rugrats.ini"))
        return tuple([self.get(g, ("bindings", kind + b[1])) for b in base.BINDINGS] for kind in ("key_", "pad_"))

    def bind(self, kind, i, v):
        """kind: key_ or pad_. A row that had v gets this row's old one: nothing is left without a button"""
        for g in self.games():
            now = self.bindings(g)[kind == "pad_"]
            base.binding_swap(now, i, v)
            self.put({("bindings", kind + b[1]): x for b, x in zip(base.BINDINGS, now)}, [g])

    # -- textures
    def pack(self, g):
        """the folder of pictures this game uses or could use"""
        chosen = self.notes.d[g.key].get("pack", "")
        if chosen:
            return chosen
        first = g.installed(self.boot_for(g))
        for d in ([first] if first else []) + self.folders(g):
            if pictures_of(os.path.join(d, "mods", PACK, "textures")):
                return os.path.join(d, "mods", PACK, "textures")
        return ""

    def pack_on(self, g):
        d = g.installed(self.boot_for(g))
        if not d:
            return self.notes.d[g.key].get("pack_on", bool(self.pack(g)))
        return any(m.lower() in (PACK, LINK) for m in base.mods_enabled(os.path.join(d, "rugrats.ini")))

    def pack_state(self, g, again=False):
        folder = self.pack(g)
        if again or folder not in self.packs:
            self.packs[folder] = check_pack(folder) if folder else None
        return self.packs[folder]

    def set_pack(self, g, on):
        self.notes.d[g.key]["pack_on"] = on
        for d in self.folders(g):
            own = os.path.join(d, "mods", PACK, "textures")
            use_pack(d, own if not self.notes.d[g.key].get("pack") and pictures_of(own) else self.pack(g), on)
        self.notes.save()

    def pick_pack(self, g, folder):
        """returns "" or why this folder can't be used"""
        found = find_pack(folder)
        if not found:
            return tr("En esa carpeta no hay texturas del juego. Elige la del pack: la que tiene dentro \"textures\", con "
                      "imágenes .png de nombre largo.", "No textures of the game in that folder. Pick the pack's: the one "
                      "with \"textures\" in it, full of .png pictures with long names.")
        c = check_pack(found)
        other = next((g for g in GAMES if g.key == c["game"]), None)
        if other and other is not g:
            return tr("Ese pack es de %s, no de este juego.", "That pack is for %s, not for this game.") % other.title
        self.packs.pop(found, None)
        self.notes.d[g.key]["pack"] = found
        self.set_pack(g, True)
        return ""

    def pack_text(self, g):
        """(line, is it a warning)"""
        c = self.pack_state(g)
        if not self.pack(g):
            return tr("Sin texturas HD. Elige la carpeta del pack y se activan solas.",
                      "No HD textures. Pick the pack's folder and they switch on by themselves."), False
        if not c["n"]:
            return tr("No encuentro la carpeta del pack: %s", "The pack's folder is gone: %s") % self.pack(g), True
        n = f"{c['n']:,}".replace(",", "." if SPANISH else ",")
        if c["missing"] or c["damaged"]:
            bad = []
            for k, one, more in (("missing", tr("falta 1", "1 is missing"), tr("faltan %d", "%d are missing")),
                                 ("damaged", tr("1 está dañada", "1 is damaged"), tr("%d están dañadas", "%d are damaged"))):
                if c[k]:
                    bad.append(one if c[k] == 1 else more % c[k])
            return tr("%s texturas, pero %s: esas se verán como en el disco. Copia el pack otra vez.",
                      "%s textures, but %s: those will look as on the disc. Copy the pack again.") % (n, tr(" y ", " and ").join(bad)), True
        if not c["game"]:
            return tr("%s texturas. El pack no trae lista: no puedo saber si está completo.",
                      "%s textures. The pack has no list: no way to tell if it is complete.") % n, False
        return tr("%s texturas, pack completo.", "%s textures, complete pack.") % n, False

    # -- mods: all but the texture pack, in the game of the chosen language
    def mods(self, g):
        d = g.installed(self.boot_for(g))
        return [m for m in base.list_mods(d) if m["id"].lower() not in (PACK, LINK)] if d else []

    def set_mod(self, g, mod, on):
        for d in self.folders(g):
            if os.path.isdir(os.path.join(base.mods_folder(d), mod)):
                ini = os.path.join(d, "rugrats.ini")
                now = [m for m in base.mods_enabled(ini) if m.lower() != mod.lower()]
                base.mods_set_enabled(ini, now + [mod] if on else now)

    # -- build and play
    def key(self):
        """changes when the programs would come out different"""
        h = hashlib.sha256(base.build_key().encode())
        if self.game.key == "paris":
            for d in (HERE, os.path.join(HERE, "runtime"), os.path.join(HERE, "tools")):
                for n in sorted(os.listdir(d)):
                    if n in ("build_paris.py", "recomp_paris.py") or n.endswith((".c", ".h")):
                        with open(os.path.join(d, n), "rb") as f:
                            h.update(f.read())
        return h.hexdigest()

    def outdated(self):
        d = self.folder
        try:
            with open(os.path.join(d, ".build-key"), encoding="ascii") as f:
                return f.read().strip() != self.key()
        except (OSError, TypeError):
            return False                        # built by hand: its maker knows

    def prepare(self, log=print, progress=lambda f: None):
        g, boot, new = self.game, self.boot, not self.folder
        wanted = {**FRESH, **{tuple(k.split(".", 1)): v for k, v in self.notes.d[g.key]["set"].items()}}
        pack_on, pack = self.pack_on(g), self.pack(g)
        if not new:
            try:
                with open(os.path.join(self.folder, g.exe), "r+b"):
                    pass
            except PermissionError:
                raise base.InstallError(tr("El juego está abierto. Ciérralo y prueba otra vez.", "The game is running. Close it and try again."))
        d = g.build(boot, self.disc(boot), log, progress)
        if new:
            self.write(d, wanted)
        if pack:
            use_pack(d, pack, pack_on)
        with open(os.path.join(d, ".build-key"), "w", encoding="ascii") as f:
            f.write(self.key())
        return d

    def play(self):
        d = self.folder
        path = self.disc()
        ini = os.path.join(d, "rugrats.ini")
        if path and not os.path.isfile(base.ini_str(ini, "game", "disc")):
            base.ini_set(ini, "game", "disc", base.disc_for_ini(path))      # the image was moved
        return subprocess.Popen([os.path.join(d, self.game.exe)], cwd=d)


def status():
    s = State()
    for g in GAMES:
        s.game = g
        print(g.title)
        for boot, (_, language, country) in g.discs.items():
            print(f"  {boot}  {language + ' (' + country + ')':32} image: {'yes' if s.disc(boot) else 'no ':3}  built: {g.installed(boot) or 'no'}")
        print("  chosen:", s.boot, "| widescreen", s.get(g, SHAPE), "| textures", "on" if s.pack_on(g) else "off", "|", s.pack_text(g)[0])
    left = options.missing(base.SETTINGS)
    print("quality:", s.chosen(options.QUALITY) or "own", "| light:", s.chosen(options.LIGHTS) or "own",
          "| settings without a place:", ", ".join(left) or "none")


if __name__ == "__main__":
    if "--status" in sys.argv:
        status()
    else:
        sys.modules["configurator"] = sys.modules["__main__"]       # window.py asks for it by name
        from window import main
        main(State())
