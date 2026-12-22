"""Builds the native Rugrats in Paris: The Movie (PS1) from your own disc.

usage: python build_paris.py <disc.bin> [--out DIR] [--jobs N]       (default folder: build/<region>)

Needs clang (llvm-mingw) and the engine: ../reptar-recomp, or the folder named by REPTAR_RECOMP (.../recomp).
"""
import argparse
import concurrent.futures
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.environ.get("REPTAR_RECOMP") or os.path.join(HERE, "..", "reptar-recomp", "recomp")
RUNTIME = os.path.join(ENGINE, "runtime")
# the engine's files that belong to Search for Reptar only (paris.c answers for them), and its other host
NOT_OURS = {"hooks.c", "hubrooms.c", "crbath.c", "icecream.c", "garage.c", "eggrival.c", "seasonal.c", "posefile.c",
            "host_sdl.c", "discord.c"}
FLAGS = ["-std=c11", "-w", "-fwrapv", "-fno-strict-aliasing", "-DRT_OVERLAYS", "-DMENU_NO_DISCORD", "-DSPU_RESV_VOICES=14",
         '-DGAME_TITLE="Rugrats in Paris: The Movie"']
LIBS = ["-lgdi32", "-luser32", "-lwinmm", "-ld3d11", "-ldxgi", "-ldxguid", "-lwindowscodecs", "-lole32", "-lhid",
        "-lsetupapi"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("disc")
    ap.add_argument("--out", default="")
    ap.add_argument("--cc", default="clang")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import recomp_paris
    disc = os.path.abspath(a.disc)
    out = os.path.abspath(a.out or os.path.join(HERE, "build", recomp_paris.region_of(disc)))
    recomp_paris.translate(disc, out)
    gen, obj = os.path.join(out, "gen"), os.path.join(out, "obj")
    os.makedirs(obj, exist_ok=True)
    srcs = [os.path.join(gen, f) for f in sorted(os.listdir(gen)) if f.endswith(".c")]
    srcs += [os.path.join(RUNTIME, f) for f in sorted(os.listdir(RUNTIME)) if f.endswith(".c") and f not in NOT_OURS]
    srcs += [os.path.join(HERE, "runtime", f) for f in ("paris.c", "tasks.c")]
    inc = ["-I", RUNTIME, "-I", os.path.join(HERE, "runtime"), "-I", gen]

    def cc(src):
        o = os.path.join(obj, os.path.basename(src) + ".o")
        level = "-O1" if os.path.basename(src).startswith("recomp_") else "-O2"
        r = subprocess.run([a.cc] + FLAGS + inc + [level, "-c", src, "-o", o], capture_output=True, text=True)
        return src, o, r

    objs, bad = [], 0
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for n, (src, o, r) in enumerate(ex.map(cc, srcs), 1):
            print(f"cc {n}/{len(srcs)}", flush=True)
            objs.append(o)
            if r.returncode:
                bad += 1
                print("FAILED", os.path.basename(src), r.stderr[:3000])
    if bad:
        sys.exit(1)
    exe = os.path.join(out, "RugratsParis.exe")
    r = subprocess.run([a.cc] + objs + ["-o", exe, "-s"] + LIBS, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[:6000])
    ini = os.path.join(out, "rugrats.ini")
    if not os.path.exists(ini):
        with open(ini, "w", encoding="utf-8") as f:
            f.write(f"[game]\ndisc={disc}\n\n[video]\n; 0 = original 4:3, 1 = 16:9, 3 = 21:9, 2 = the shape of the window\nwidescreen=1\n; 0 = menus, puzzles and movies keep their 4:3 shape on the wide screen\nstretch2d=0\nscale=3\n")
    print("built", exe)


if __name__ == "__main__":
    main()
