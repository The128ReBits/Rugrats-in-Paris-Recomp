/* Rugrats in Paris: The Movie (PS1) on the shared engine (reptar-recomp/recomp/runtime): code overlays, and neutral
   answers to the questions the engine asks its game (in Search for Reptar they come from hooks.c and the other files
   of that game's own fixes). */
#include <stdio.h>
#include <stdlib.h>
#include "hw.h"
#include "savestate.h"
#include "overlay.h"

/* ---- code overlays ---------------------------------------------------- */
uint32_t hooks_frame(void);
static const Overlay *ovl_now;
static uint32_t vblanks;

static int loaded(const Overlay *o) {
    for (int i = 0; i < OVL_SIG; i++)
        if (mem_r32(o->sig[i].at) != o->sig[i].word) return 0;
    return 1;
}

/* A quick load goes on in the middle of functions: where the calls that were running return to. */
static const rt_resume_entry *resume_now;
static void resume_go(void) { resume_now->go(resume_now->at); }
static rt_func resume_at(const rt_resume_entry *t, int n, uint32_t a) {
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        const int mid = (lo + hi) / 2;
        if (t[mid].at == a) { resume_now = &t[mid]; return resume_go; }
        if (t[mid].at < a) lo = mid + 1; else hi = mid - 1;
    }
    return 0;
}

/* core.c rt_dispatch: the code at an address that is no function of the boot program, or 0 */
rt_func rt_overlay_func(uint32_t a) {
    if (a < ovl_lo || a >= ovl_hi) return resume_at(main_resume, main_resumes, a);
    if (!ovl_now || !loaded(ovl_now)) {
        ovl_now = 0;
        for (int i = 0; i < ovl_count && !ovl_now; i++)
            if (loaded(&ovl_table[i])) ovl_now = &ovl_table[i];
        if (!ovl_now) rt_fatal("call to %08x, but no known overlay is loaded (ra=%08x)", a, cpu.r[31]);
        rt_logf("overlay: FILE0%d at vblank %u\n", ovl_now->file, hooks_frame());
    }
    int lo = 0, hi = ovl_now->count - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        uint32_t m = ovl_now->funcs[mid].addr;
        if (m == a) return ovl_now->funcs[mid].fn;
        if (m < a) lo = mid + 1; else hi = mid - 1;
    }
    const rt_func f = resume_at(ovl_now->resume, ovl_now->resumes, a);
    if (!f) rt_logf("overlay FILE0%d has no function at %08x\n", ovl_now->file, a);
    return f;
}

/* libetc v_wait(a0 = target, a1 = timeout): instead of a loop that our fast CPU ends before the vblank comes, move
   the virtual time to the next events. The timeout is what the loop takes on a PS1, ~40 cycles a pass.
   Every frame of the game waits here, so quick saves and loads happen here too. */
void state_safe_point_at(uint32_t pc);   /* savestate.c */
int paris_vwait(uint32_t self, uint32_t counter) {
    state_safe_point_at(self);
    const int32_t target = (int32_t)cpu.r[4];
    const uint64_t budget = ((uint64_t)cpu.r[5] << 15) * 40 * clk_mul;
    uint64_t spent = 0;
    while ((int32_t)mem_r32(counter) < target && spent < budget) {
        const uint32_t c0 = cpu.cycles;
        cpu.cycles = (int32_t)(cpu.next_event - c0) > 0 ? cpu.next_event : c0 + 64;
        rt_event();
        spent += (uint32_t)(cpu.cycles - c0);
    }
    return (int32_t)mem_r32(counter) >= target;
}

/* translator check (PARIS_CHECK=1): a call must give sp and s0-s7 back as they were */
void paris_check(const uint32_t *k, uint32_t ra) {
    static int said;
    for (int i = 0; i < 9 && said < 40; i++) {
        const int r = i ? 15 + i : 29;
        if (cpu.r[r] != k[i]) { said++; rt_logf("check: call before %08x changed r%d: %08x -> %08x\n", ra, r, k[i], cpu.r[r]); }
    }
}

/* ---- the engine's questions ------------------------------------------- */
extern uint32_t mdec_pictures;   /* mdec.c */
static int movie_left;           /* vblanks until we say that the movie is over */
void hooks_vblank(void) {
    static uint32_t seen;
    vblanks++;
    {   /* debug: PARIS_VRAM=<vblank>[,<every>] writes the video memory to vram_<vblank>.bin */
        static int at = -1, every;
        if (at < 0) { const char *e = getenv("PARIS_VRAM"); at = 0; if (e) sscanf(e, "%d,%d", &at, &every); }
        if (at && (vblanks == (uint32_t)at || (every && vblanks > (uint32_t)at && (vblanks - at) % every == 0))) {
            char n[32]; snprintf(n, sizeof n, "vram_%u.bin", vblanks);
            FILE *f = fopen(n, "wb"); if (f) { fwrite(vram, 2, 512 * 1024, f); fclose(f); }
        }
    }
    opt.dupfix = 0;   /* drops repeated triangles of the other game's models; here parts of the SpyView frame went missing */
    if (mdec_pictures != seen) { seen = mdec_pictures; movie_left = 20; }
    else if (movie_left) movie_left--;
}
uint32_t hooks_frame(void) { return vblanks; }

/* levels: 0-4 the park, 5-37 games and rooms, 38-56 the help screen of a game, 57 the opening */
enum { L_FROG = 8, L_BASEBALL = 9, L_BOWLING = 14, L_STARS = 16 };   /* a fixed camera, and a set that ends at the edges of a 4:3 picture */
enum { L_PUZZLE_FIRST = 30, L_PUZZLE_LAST = 33, L_OPENING = 57 };
enum { OVL_PARK = 208 };   /* the park and its character select */
int hooks_level = -1;   /* the level that runs */

/* the game is about to load the level whose number is at this address. PARIS_LEVEL=<n> (tests): the first time it is a
   place of the park (0-4), go to level n instead. */
void paris_level(uint32_t at) {
    static int want = -2;
    if (want == -2) { const char *e = getenv("PARIS_LEVEL"); want = e ? atoi(e) : -1; }
    int n = (int8_t)mem_r8(at);
    if (want >= 0 && n >= 0 && n <= 4) {
        mem_w8(at, (uint8_t)want); mem_w8(at + 1, 0);   /* +1: where we come from (the monorail asks) */
        n = want; want = -1;
    }
    hooks_level = n;
    rt_logf("level %d at vblank %u\n", n, vblanks);
}
/* Skip intro (ini [game] skip_intro, F1 Game page): the menus start with a chain of still pages (legal screen, logos)
   that ends in the title. Each page loads the picture of the next one as it closes, so start at the last page before
   the title (half a second) and not at the title itself, which would have no pictures. */
uint32_t paris_first_page(uint32_t page, uint32_t title) {
    enum { LAST_LOGO = 0x34, NEXT = 0x14 };   /* where the last logo's page is from the title's, and its link to it */
    if (!opt.skip_intro || mem_r32(title + LAST_LOGO + NEXT) != title) return page;
    rt_logf("skip intro: from the last logo at vblank %u\n", vblanks);
    return title + LAST_LOGO;
}
void hooks_state(StateIO *s) { st_prefix(s, "paris"); ST(s, vblanks); ST(s, hooks_level); ST(s, movie_left); }
int hooks_gameplay(void) { return 0; }
void hooks_level_request(int db) { (void)db; }
/* what is shown is a flat picture (movie, menu, puzzle) */
int hooks_movie_active(void) {
    const int n = hooks_level;
    if (n == L_OPENING && ovl_now && ovl_now->file != OVL_PARK) return 1;   /* also while its last picture fades */
    return movie_left > 0 || (n >= L_PUZZLE_FIRST && n <= L_PUZZLE_LAST);
}
/* the widest picture that suits what is on screen (host_common.c frame_aspect) */
double hooks_max_aspect(void) {
    const double narrow = 4.0 / 3.0, wide = 21.0 / 9.0;
    if (hooks_level == L_FROG || hooks_level == L_BASEBALL || hooks_level == L_BOWLING ||
        hooks_level == L_STARS) return narrow;
    return hooks_movie_active() && !opt.stretch2d ? narrow : wide;
}
int hooks_cutscene_running(void) { return 0; }
int hooks_golf_holding(void) { return 0; }
int hooks_freecam;
int hooks_freecam_engaged(void) { return 0; }
int hooks_dbg_pieces(void) { return 0; }
int hooks_dbg_bars(void) { return 0; }
void hooks_dbg_set_pieces(int n) { (void)n; }
void hooks_dbg_set_bars(int n) { (void)n; }
unsigned fp_pace;

/* kind, model ids and extra faces of what is being drawn, for the hi-res renderer */
int gte_dcls = DCLS_NONE;
uint32_t gte_backface_frame = ~0u;
unsigned gte_oid_bits, gte_oid_fixed;
int gte_obj_backface;
int hooks_actor_front(void) { return 0; }
int hooks_pkt_room(void) { return 0; }
int hooks_pkt_full(void) { return 0; }
uint32_t hooks_pkt_ring_bytes(void) { return 0; }
uint32_t hooks_gap_fill(uint32_t col) { return col; }
void night_upload(int x, int y, int w, int h) { (void)x; (void)y; (void)w; (void)h; }

/* disc sectors made by the other game's fixes */
int icm_sector(uint32_t lba, uint8_t *out) { (void)lba; (void)out; return 0; }
int hub_sector(uint32_t lba, uint8_t *out) { (void)lba; (void)out; return 0; }
int crbath_sector(uint32_t lba, uint8_t *out) { (void)lba; (void)out; return 0; }
int garage_sector(uint32_t lba, uint8_t *out) { (void)lba; (void)out; return 0; }
int hubrooms_on(void) { return 0; }

void discord_start(void) {}   /* its texts are about the other game */
