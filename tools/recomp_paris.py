"""Rugrats in Paris: The Movie (PS1): static recompiler. Disc -> C.

usage: python -I recomp_paris.py <disc.bin> <out_dir>      (writes <out_dir>/gen/*.c)

The translator itself (MIPS decoder, function discovery, C emission) is the one of
wbalmung/Rugrats-Search-for-Reptar-Recomp (MIT), used as a library. This file adds what Paris needs:

* The four discs we know (USA, Europe, Spain, France), told apart by their boot program.
* Code overlays. 17 files (15 different ones) of the disc (MISCD/FILE02xx.DAT) hold game code; all of them load into the same place of
  RAM (the "slot", a zeroed area inside the boot program), one at a time. Each one is translated on its own, its
  functions are called oNN_XXXXXXXX, and calls into the slot go through rt_dispatch, which looks at a few words of
  RAM (each overlay's signature) to know which overlay is there now (runtime/paris.c).
"""
import collections
import os
import re
import struct
import sys

CHECK = os.environ.get("PARIS_CHECK") == "1"
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.environ.get("REPTAR_RECOMP") or os.path.join(HERE, "..", "..", "reptar-recomp", "recomp")
sys.path.insert(0, os.path.join(ENGINE, "tools"))
import recomp as rc  # noqa: E402
from analyze import find_bios_stubs  # noqa: E402
from psxdisc import Disc  # noqa: E402

# nothing of Search for Reptar's own tables applies here
rc.HOOKS = {}
rc.STEP_HOOKS = {}
rc.LOAD_HOOKS = {}
rc.TAG_SITES = set()
rc.TAG_RANGE = (0, 1 << 32)   # follow projected points through every copy: gives each polygon its depth (gpu.c note_ok)
rc.TAG_COPIES = True
rc.RESUME_POINTS = []

REGIONS = {   # boot program -> name, overlay slot, languages
    "/SLUS_011.16": ("USA", 0x80072A38),
    "/SLES_033.42": ("Europe", 0x800750B8),
    "/SLES_033.44": ("Spain", 0x80075A98),
    "/SLES_033.43": ("France", 0x80075C7C),
}
OVERLAYS = list(range(204, 221))


class Prog(rc.Program):
    """A Program whose code is either the boot program (slot left out) or one overlay in its slot."""

    def __init__(self, base, image, lo, hi, hole=None):
        self.base, self.image = base, image
        n = len(image) // 4
        self.words = struct.unpack("<%dI" % n, image[:n * 4])
        self.end = base + n * 4
        self.lo, self.hi, self.hole = lo, hi, hole
        self._ins = {}
        self.stubs = {}
        self.setjmps = set()

    def in_text(self, a):
        return self.lo <= a < self.hi and a % 4 == 0 and not (self.hole and self.hole[0] <= a < self.hole[1])

    def addrs(self):
        return (a for a in range(self.lo, self.hi, 4) if self.in_text(a))

    def scan(self):
        """-> (jal targets, pointers in data, addresses built by code), anywhere in the image"""
        jal, code, lui = set(), set(), {}
        data = {self.word(a) for a in self.addrs()}
        for a in self.addrs():
            x = self.ins(a)
            if x.name == "jal":
                jal.add(x.target)
            elif x.name == "lui":
                lui[x.rt] = (x.imm << 16, a)
            elif x.name in ("addiu", "ori") and x.rs in lui and a - lui[x.rs][1] < (4096 if 16 <= x.rs < 24 else 64):
                code.add((lui[x.rs][0] + (x.simm if x.name == "addiu" else x.imm)) & 0xFFFFFFFF)
        return jal, data, code

    def is_start(self, p):
        """does a function plausibly start at p?"""
        x = self.ins(p)
        if x.name == "invalid":
            return False
        if x.name == "addiu" and x.rs == 29 and x.rt == 29 and x.simm < 0:
            return True
        q = p - 4                          # the last thing before p is a jump, its delay slot and maybe padding
        while self.in_text(q) and self.word(q) == 0:
            q -= 4
        return any(self.in_text(a) and self.ins(a).name in ("jr", "j") for a in (q, q - 4))

    def is_whole(self, p):
        """a function surely starts at p: it makes its stack frame right after another one's return"""
        x, q = self.ins(p), p - 4
        while self.in_text(q) and self.word(q) == 0:
            q -= 4
        return (x.name == "addiu" and x.rs == 29 and x.rt == 29 and x.simm < 0 and
                any(self.in_text(a) and self.word(a) == 0x03E00008 for a in (q, q - 4)))

    def translate(self, entries, data, code):
        entries = {a for a in entries if self.in_text(a)}
        code = {a for a in code if self.in_text(a) and self.ins(a).name != "invalid"}
        self.stubs = find_bios_stubs([self.ins(a) for a in self.addrs()])
        entries |= set(self.stubs)
        for e in sorted(entries):   # setjmp: "sw ra,0(a0)" ... "sw sp,4(a0)": the code after each call is re-entered
            a = self.ins(e)
            if a.name == "sw" and a.rs == 4 and a.rt == 31 and a.simm == 0:
                self.setjmps.add(e)
        self.setjmps |= {a for a, s in self.stubs.items() if s == (0xA0, 0x13)}
        for a in list(self.addrs()):
            x = self.ins(a)
            if x.name == "jal" and x.target in self.setjmps:
                entries.add(a + 8)
        cands = {a for a in data if self.in_text(a)} | code
        funcs = {}
        while True:
            for e in sorted(entries - set(funcs)):
                body, tables, more = self.explore(e, entries)
                funcs[e] = (body, tables)
                entries |= more
            covered = set().union(*(b for b, _ in funcs.values())) if funcs else set()
            tabled = {t for _, tb in funcs.values() for tg in tb.values() for t in tg}
            add = {p for p in cands - entries if p not in tabled and self.is_start(p) or
                   (p in code and p not in covered and self.is_start(p))}
            add = {p for p in add if p not in covered or p in code}
            add |= {p for p in cands - entries if self.is_whole(p)}
            if not add:
                if not entries - set(funcs):
                    break
                continue
            entries |= add
            for e in [e for e in funcs if funcs[e][0] & add]:
                del funcs[e]
        self.entries, self.funcs = entries, funcs
        return funcs


FIRST_PAGE = re.compile(r"(R\[2\] = 0x80070000u;\n\s+R\[2\] = R\[2\] \+ (0xffff\w{4}u);\n\s+goto L_\w+;\n"
                        r"L_\w+:;?\n\s+R\[2\] = R\[2\] \+ 0xffff\w{4}u;)")


RCNT_READ = re.compile(r"^ *(\{ const uint32_t a_ = R\[3\] \+ 0x0u; )?R\[2\] = mem_r16\(.*$", re.M)   # GetRCnt reads the counter


class Emit(rc.Emitter):
    """Library functions that need the PC's help, found by their code in any region:
    v_wait (VSync's inner loop, gives up after n << 15 passes) waits for events instead (paris_vwait), and
    GetRCnt never says 0 (the game divides by it);
    paris_level hears which level is about to load;
    paris_first_page picks the page the menus open with (Skip intro);
    the three functions that create, switch and end tasks use runtime/tasks.c."""
    found = {}

    def level_var(self, entry):
        """the task that loads a level starts by comparing the level number with 0x39 (the opening): where that is"""
        w = [self.p.word(entry + i * 4) if self.p.in_text(entry + i * 4) else 0 for i in range(10)]
        if w[1] >> 16 != 0x3C02 or w[3] >> 16 != 0x2450 or w[7] >> 16 != 0x8203 or w[8] != 0x24020039:
            return 0
        low = [(x & 0xFFFF) - ((x & 0x8000) << 1) for x in (w[3], w[7])]
        return ((w[1] & 0xFFFF) << 16) + sum(low)

    def emit_function(self, entry, body, tables):
        c = super().emit_function(entry, body, tables)
        w = [self.p.word(entry + i * 4) for i in range(6)] if self.p.in_text(entry + 20) else []
        if w[:2] == [0x27BDFFE0, 0x00052BC0] and w[3] >> 16 == 0x3C02 and w[4] >> 16 == 0x8C42:
            lo = w[4] & 0xFFFF
            at = ((w[3] & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo)
            c = c.replace("RT_ENTER();", f"RT_ENTER();\n    if (paris_vwait(0x{entry:08x}u, 0x{at:08x}u)) return;", 1)
            Emit.found["v_wait"] = entry
        elif w[:2] == [0x3083FFFF, 0x28620003] and w[3] == 0x00031900 and RCNT_READ.search(c):
            c = RCNT_READ.sub(r"\g<0>\n    if (!R[2]) R[2] = 1;", c, count=1)
            Emit.found["GetRCnt"] = entry
        elif w[:2] == [0xACBF0000, 0xACBD0004]:      # the game's tasks: runtime/tasks.c
            c = c.replace("RT_ENTER();", "RT_ENTER();\n    paris_switch(R[4], R[5]); return;", 1)
            Emit.found["task switch"] = entry
        elif w[:1] == [0x00808021] and w[3:] == [0x8E1C000C, 0x8E1E0008, 0x8E1D0004]:
            c = c.replace("RT_ENTER();", "RT_ENTER();\n    paris_switch(R[4], 0); return;", 1)
            Emit.found["task end"] = entry
        elif w[:1] == [0x00801821] and w[1] >> 16 == 0x3C02 and w[3] == 0x24480030:
            c = c.replace("RT_ENTER();", "RT_ENTER();\n    paris_task_new(R[6], R[6] + R[7] + mem_r32(R[29] + 0x10u));", 1)
            Emit.found["task create"] = entry
        at = self.level_var(entry)
        if at:
            c = c.replace("RT_ENTER();", f"RT_ENTER();\n    paris_level(0x{at:08x}u);", 1)
            Emit.found["level load"] = entry
        if w[:1] == [0x27BDFFD8] and w[1:3] == [0x2404FFFF, 0x24020001]:   # the menus: first page of all, or the title
            c, n = FIRST_PAGE.subn(r"\1\n    R[2] = paris_first_page(R[2], 0x80070000u + \2);", c)
            if n:
                Emit.found["first page"] = entry
        if CHECK:   # PARIS_CHECK=1: log every function that comes back with sp or s0-s7 changed
            c = re.sub(r"^(\s+)(R\[31\] = (0x8\w+)u;)\n\s+(\w+\(\);)$",
                       r"\1{ PARIS_SAVE(); \2 \4 PARIS_CHECK(\3u); }", c, flags=re.M)
            c = re.sub(r"^(\s+)(R\[31\] = (0x8\w+)u;)\n\s+(rt_dispatch\(t\);) }$",
                       r"\1PARIS_SAVE(); \2 \4 PARIS_CHECK(\3u); }", c, flags=re.M)
        return c


CALL = re.compile(r"^(\s+R\[31\] = (0x8\w+)u;\n\s+(?:\w+\(\);|rt_dispatch\(t\); }|rt_dispatch\(0x\w+u\);))$", re.M)


def resumable(c, name):
    """Quick loads go on in the middle of functions: at_<name>(a) enters it where its call that returns to a ended."""
    if CHECK:
        return c, []
    seen = []

    def label(m):
        if m.group(2) in seen:
            return m.group(0)
        seen.append(m.group(2))
        return f"{m.group(1)}\nQ_{m.group(2)}:;"
    c = CALL.sub(label, c)
    if not seen:
        return c, []
    go = " ".join(f"case {a}u: goto Q_{a};" for a in seen)
    c = c.replace(f"void {name}(void) {{\n", f"void at_{name}(uint32_t at) {{\n    if (at) switch (at) {{ {go} }}\n", 1)
    return f"{c}\nvoid {name}(void) {{ at_{name}(0); }}", [(int(a, 16), f"at_{name}") for a in seen]


def emit_all(p, prefix, slot, out_dir, tag):
    """C files of one program; returns {address: C name}, {return address: C name}"""
    em, names, resume = Emit(p), {}, {}
    entries = sorted(p.funcs)
    ren = re.compile(r"\bf_(8[0-9a-f]{7})\b")

    def name(m):
        a = int(m.group(1), 16)
        return f"{prefix}_{a:08x}" if prefix and slot[0] <= a < slot[1] else m.group(0)
    files = 0
    for i in range(0, len(entries), rc.FUNCS_PER_FILE):
        src = ['#include "recomp_funcs.h"', "#define R cpu.r", ""]
        for e in entries[i:i + rc.FUNCS_PER_FILE]:
            c, at = resumable(ren.sub(name, em.emit_function(e, *p.funcs[e])), f"{prefix}_{e:08x}" if prefix else f"f_{e:08x}")
            src.append(c)
            resume.update(at)
            src.append("")
        open(os.path.join(out_dir, f"recomp_{tag}_{files:02d}.c"), "w").write("\n".join(src))
        files += 1
    for e in entries:
        names[e] = f"{prefix}_{e:08x}" if prefix else f"f_{e:08x}"
    return names, resume


def signature(ovls, slot, n, k=4):
    """k code words (or letters of its texts) of overlay n, spread out, that no other overlay has at the same place. Only places inside the
    smallest overlay count: beyond it RAM may still hold the tail of the one loaded before."""
    small = min(len(o) for o in ovls.values()) // 4
    words = {m: struct.unpack_from("<%dI" % small, o) for m, o in ovls.items()}
    code = sorted({(a - slot) // 4 for b, _ in PROGS[n].funcs.values() for a in b})
    text = [i for i in range(small) if all(32 <= b < 127 for b in ovls[n][i * 4:i * 4 + 4])]   # its code starts later
    for at in (code, text):
        code = [i for i in at if i < small and words[n][i] and all(words[m][i] != words[n][i] for m in ovls if m != n)]
        if len(code) >= k:
            break
    if len(code) < k:
        sys.exit(f"overlay {n}: no signature found")
    return [(slot + i * 4, words[n][i]) for i in (code[j * (len(code) - 1) // (k - 1)] for j in range(k))]


PROGS = {}


def region_of(disc):
    boot = Disc(disc).boot_exe_name()
    if boot not in REGIONS:
        sys.exit(f"{boot}: not a known disc of Rugrats in Paris: The Movie (PS1)")
    return REGIONS[boot][0]


def translate(disc, out):
    gen = os.path.join(out, "gen")
    os.makedirs(gen, exist_ok=True)
    for f in os.listdir(gen):
        if f.startswith("recomp_"):
            os.remove(os.path.join(gen, f))
    d = Disc(disc)
    boot = d.boot_exe_name()
    region, slot = REGIONS[boot]
    exe = d.read_file(boot)
    pc0, gp0, base, size = struct.unpack("<IIII", exe[16:32])
    text = exe[0x800:0x800 + size]
    ovls = {n: d.read_file(f"/MISCD/FILE{n:04d}.DAT") for n in OVERLAYS}
    for n in OVERLAYS:   # 211, 212 and 218 are the same file
        if any(m < n and ovls[m] == ovls[n] for m in ovls):
            del ovls[n]
    end = slot + max(len(o) for o in ovls.values())
    print(f"{region} {boot[1:]}: entry {pc0:08x}, code {base:08x}-{base + size:08x}, overlay slot {slot:08x}-{end:08x}")

    main_p = Prog(base, text, base, base + size, (slot, end))
    refs = [main_p.scan()]
    for n, o in ovls.items():
        img = bytearray(text)
        off = slot - base
        img[off:off + len(o)] = o
        PROGS[n] = Prog(base, bytes(img), slot, slot + len(o) // 4 * 4)
        refs.append(PROGS[n].scan())
    jal, data, code = (set().union(*(r[k] for r in refs)) for k in range(3))
    main_p.translate({pc0} | jal, data, code)
    names, resume = {}, {}
    names[None], resume[None] = emit_all(main_p, "", None, gen, "main")
    if len(Emit.found) != 7:
        raise SystemExit(f"library functions not found, only {Emit.found}")
    print(f"boot program: {len(main_p.funcs)} functions")
    for k, (n, p) in enumerate(PROGS.items(), 1):
        own = refs[k]
        outside = {a for a in refs[0][0] | refs[0][2] | refs[0][1] if p.in_text(a) and p.is_start(a)}
        p.translate(own[0] | outside, own[1], own[2])
        inside = set(p.entries)
        p.entries |= main_p.entries          # calls to the boot program are direct ...
        lo, hi = p.lo, p.hi
        p.stubs = {**p.stubs, **main_p.stubs}
        p.in_text = lambda a, lo=lo, hi=hi: main_p.in_text(a) or (lo <= a < hi and a % 4 == 0)
        names[n], resume[n] = emit_all(p, f"o{n}", (slot, end), gen, f"o{n}")
        p.entries = inside
        print(f"overlay {n}: {len(p.funcs)} functions")
    sig = {n: signature(ovls, slot, n) for n in ovls}

    hdr = ["#pragma once", '#include "cpu.h"', '#include "tasks.h"', "int paris_vwait(uint32_t self, uint32_t counter);", "void paris_level(uint32_t at);", "uint32_t paris_first_page(uint32_t page, uint32_t title);",
           "void paris_check(const uint32_t *k, uint32_t ra);",
           "#define PARIS_SAVE() const uint32_t k_[9] = { cpu.r[29], cpu.r[16], cpu.r[17], cpu.r[18], cpu.r[19], cpu.r[20], "
           "cpu.r[21], cpu.r[22], cpu.r[23] }",
           "#define PARIS_CHECK(ra) paris_check(k_, ra)"]
    hdr += [f"void {c}(void);" for t in names.values() for c in t.values()]
    hdr += [f"void {c}(uint32_t at);" for t in resume.values() for c in sorted(set(t.values()))]
    open(os.path.join(gen, "recomp_funcs.h"), "w").write("\n".join(hdr) + "\n")
    tab = ['#include "recomp_funcs.h"', '#include "overlay.h"', "const rt_func_entry rt_func_table[] = {"]
    tab += [f"  {{0x{a:08x}u, {c}}}," for a, c in sorted(names[None].items())]
    tab += ["};", f"const int rt_func_count = {len(names[None])};"]
    for n, r in resume.items():
        tab += [f"static const rt_resume_entry resume{n}[] = {{" if n else "const rt_resume_entry main_resume[] = {"]
        tab += [f"  {{0x{a:08x}u, {c}}}," for a, c in sorted(r.items())] + ["  {0} };"]
    tab += [f"const int main_resumes = {len(resume[None])};"]
    for n in ovls:
        tab += [f"static const rt_func_entry ovl{n}[] = {{"]
        tab += [f"  {{0x{a:08x}u, {c}}}," for a, c in sorted(names[n].items())] + ["};"]
    tab += [f"const uint32_t ovl_lo = 0x{slot:08x}u, ovl_hi = 0x{end:08x}u;",
            "const Overlay ovl_table[] = {"]
    for n in ovls:
        tab += [f"  {{ {n}, {len(names[n])}, ovl{n}, {len(resume[n])}, resume{n}, {{ " + ", ".join(f"{{ 0x{a:08x}u, 0x{w:08x}u }}" for a, w in sig[n]) + " } },"]
    tab += ["};", f"const int ovl_count = {len(ovls)};", f'const char game_region[] = "{region}";']
    open(os.path.join(gen, "recomp_table.c"), "w").write("\n".join(tab) + "\n")
    lines = ["const unsigned int game_exe_size = %d;" % len(exe), "const unsigned char game_exe[] = {"]
    lines += [",".join(str(b) for b in exe[i:i + 32]) + "," for i in range(0, len(exe), 32)] + ["};"]
    open(os.path.join(gen, "recomp_exe.c"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    translate(sys.argv[1], sys.argv[2])
