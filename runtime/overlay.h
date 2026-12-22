/* Code overlays: 17 pieces of the game's code that take turns in one place of RAM (tools/recomp_paris.py). */
#pragma once
#include "cpu.h"

#define OVL_SIG 4

typedef struct { uint32_t at; void (*go)(uint32_t at); } rt_resume_entry;   /* a call returns to `at`: go(at) goes on there */

typedef struct {
    int file;                    /* MISCD/FILE0<file>.DAT */
    int count;
    const rt_func_entry *funcs;  /* sorted by address */
    int resumes;
    const rt_resume_entry *resume;
    struct { uint32_t at, word; } sig[OVL_SIG];   /* these RAM words tell that it is the one loaded */
} Overlay;

extern const uint32_t ovl_lo, ovl_hi;
extern const rt_resume_entry main_resume[];
extern const int main_resumes, ovl_count;
extern const Overlay ovl_table[];
extern const char game_region[];
