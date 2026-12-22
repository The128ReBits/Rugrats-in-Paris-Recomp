"""The configurator: both games in one window. Pick a game, a disc (= a language), the shape of the screen, the
quality and the HD textures, and press Play.

usage: Configurator.bat, or  python -I configurator.py [--status]        (--status: what it finds, as text)

It keeps its own notes in build/configurator.json. Everything else goes where the games look for it: rugrats.ini and
mods/ next to each program. Disc images are only read. Building, disc checks and ini handling are the engine's own
launcher (REPTAR_RECOMP, or ../reptar-recomp/recomp).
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

# ---- what can be chosen: rugrats.ini, [video] ----------------------------------------------------------------------
# menus, counters and pictures keep their shape in all of them
SHAPES = [(0, "4:3", 4 / 3, tr("Como en la tele de entonces.", "As on the TV back then.")),
          (1, "16:9", 16 / 9, tr("Se ve más escenario a los lados, sin estirar nada.", "More of the scene at the sides, nothing stretched.")),
          (3, "21:9", 21 / 9, tr("Aún más escenario, para monitores ultra panorámicos.", "Even more of the scene, for ultrawide monitors.")),
          (2, tr("Mi pantalla", "My screen"), 0, tr("Toma la forma de tu pantalla, hasta 21:9.", "Takes your screen's shape, up to 21:9."))]
QUALITY = [
    ("console", tr("Consola", "Console"), tr("Los píxeles de la PlayStation", "The PlayStation's pixels"),
     dict(internal=1, aa=0, msaa=1, aniso=1, ao=0, dither=1)),
    ("good", tr("Recomendada", "Recommended"), tr("Nítido a 1080p, con sombras suaves", "Sharp at 1080p, soft shadows"),
     dict(internal=4, aa=1, msaa=1, aniso=16, ao=1, dither=2)),
    ("best", tr("Máxima", "Best"), tr("4K, para una buena gráfica", "4K, for a good graphics card"),
     dict(internal=9, aa=2, msaa=1, aniso=16, ao=1, dither=2)),
]
DEFAULTS = {r[3]: r[4] for r in base.SETTINGS if r[2] == "video"}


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
            self.d.setdefault(g.key, {})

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
        self.packs = {}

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

    @property
    def mine(self):
        return self.notes.d[self.game.key]

    @property
    def boot(self):
        """the chosen disc: the last one, else one that is ready, else one there is an image of"""
        b = self.mine.get("boot")
        if b in self.game.discs:
            return b
        discs = list(self.game.discs)
        return next((x for x in discs if self.game.installed(x)), None) or next((x for x in discs if self.disc(x)), discs[0])

    def choose(self, boot):
        self.mine["boot"] = boot
        self.notes.save()

    def choose_game(self, g):
        self.game = g
        self.notes.d["game"] = g.key
        self.notes.save()

    @property
    def folder(self):
        return self.game.installed(self.boot)

    # -- settings: read from the chosen game; a change goes to the game in every language
    def get(self, key):
        d = self.folder
        if d and base.ini_has(os.path.join(d, "rugrats.ini"), "video", key):
            return base.ini_int(os.path.join(d, "rugrats.ini"), "video", key, DEFAULTS[key])
        return self.mine.get("video", {}).get(key, DEFAULTS[key])

    def put(self, **values):
        self.mine.setdefault("video", {}).update(values)
        for boot in self.game.discs:
            d = self.game.installed(boot)
            if d:
                self.write(d, values)
        self.notes.save()

    @staticmethod
    def write(d, values):
        for k, v in values.items():
            base.ini_set(os.path.join(d, "rugrats.ini"), "video", k, v)

    @property
    def quality(self):
        return next((q[0] for q in QUALITY if all(self.get(k) == v for k, v in q[3].items())), "")

    # -- textures
    def pack(self):
        """the folder of pictures this game uses or could use"""
        chosen = self.mine.get("pack", "")
        if chosen:
            return chosen
        first = [self.folder] if self.folder else []
        for d in first + [self.game.installed(b) for b in self.game.discs]:
            if d and pictures_of(os.path.join(d, "mods", PACK, "textures")):
                return os.path.join(d, "mods", PACK, "textures")
        return ""

    def pack_on(self):
        d = self.folder
        if not d:
            return self.mine.get("pack_on", bool(self.pack()))
        return any(m.lower() in (PACK, LINK) for m in base.mods_enabled(os.path.join(d, "rugrats.ini")))

    def pack_state(self, again=False):
        folder = self.pack()
        if again or folder not in self.packs:
            self.packs[folder] = check_pack(folder) if folder else None
        return self.packs[folder]

    def set_pack(self, on):
        self.mine["pack_on"] = on
        for boot in self.game.discs:
            d = self.game.installed(boot)
            if d:
                own = os.path.join(d, "mods", PACK, "textures")
                use_pack(d, own if not self.mine.get("pack") and pictures_of(own) else self.pack(), on)
        self.notes.save()

    def pick_pack(self, folder):
        """returns "" or why this folder can't be used"""
        found = find_pack(folder)
        if not found:
            return tr("En esa carpeta no hay texturas del juego. Elige la del pack: la que tiene dentro \"textures\", con "
                      "imágenes .png de nombre largo.", "No textures of the game in that folder. Pick the pack's: the one "
                      "with \"textures\" in it, full of .png pictures with long names.")
        c = check_pack(found)
        other = next((g for g in GAMES if g.key == c["game"]), None)
        if other and other is not self.game:
            return tr("Ese pack es de %s, no de este juego.", "That pack is for %s, not for this game.") % other.title
        self.packs.pop(found, None)
        self.mine["pack"] = found
        self.set_pack(True)
        return ""

    def pack_text(self):
        """(line, is it a warning)"""
        c = self.pack_state()
        if not self.pack():
            return tr("Sin texturas HD. Elige la carpeta del pack y se activan solas.",
                      "No HD textures. Pick the pack's folder and they switch on by themselves."), False
        if not c["n"]:
            return tr("No encuentro la carpeta del pack: %s", "The pack's folder is gone: %s") % self.pack(), True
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
        wanted = dict({k: self.get(k) for k in ("widescreen", *QUALITY[0][3], "fullscreen", "fps")}, stretch2d=0)
        pack_on, pack = self.pack_on(), self.pack()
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
        print("  chosen:", s.boot, "| widescreen", s.get("widescreen"), "| quality", s.quality or "own", "| textures",
              "on" if s.pack_on() else "off", "|", s.pack_text()[0])


if __name__ == "__main__":
    if "--status" in sys.argv:
        status()
    else:
        sys.modules["configurator"] = sys.modules["__main__"]       # window.py asks for it by name
        from window import main
        main(State())
