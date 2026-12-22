/* Paris runs parts of itself as tasks that take turns, each with a stack of its own (create 80051c20, switch 80051b48,
   leave for good 80051af8 in the USA program). A switch on the PS1 is "save the registers, load others, jump". Here a
   translated function is a C function, so a task also needs a C stack: each one is a fiber of the PC.

   A task that waits is known by the stack pointer and return address it saved. If nobody waits with those, the
   context is a new task: it starts at its address on a new fiber. */
#include <stdlib.h>
#include "hw.h"
#include "tasks.h"

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
typedef LPVOID Fiber;
static void CALLBACK fiber_main(void *arg);
static Fiber fiber_self(void) { return ConvertThreadToFiberEx(0, FIBER_FLAG_FLOAT_SWITCH); }
static Fiber fiber_new(void) { return CreateFiberEx(64 << 10, 2 << 20, FIBER_FLAG_FLOAT_SWITCH, fiber_main, 0); }
static void fiber_go(Fiber from, Fiber to) { (void)from; SwitchToFiber(to); }
static void fiber_free(Fiber f) { DeleteFiber(f); }
#else
#include <ucontext.h>
typedef struct { ucontext_t c; void *stack; } *Fiber;
static void fiber_main(void *arg);
static void fiber_entry(void) { fiber_main(0); }
static Fiber fiber_self(void) { return calloc(1, sizeof(*(Fiber)0)); }
static Fiber fiber_new(void) {
    Fiber f = calloc(1, sizeof *f);
    if (!f || !(f->stack = malloc(2 << 20))) { free(f); return 0; }
    getcontext(&f->c);
    f->c.uc_stack.ss_sp = f->stack;
    f->c.uc_stack.ss_size = 2 << 20;
    makecontext(&f->c, fiber_entry, 0);
    return f;
}
static void fiber_go(Fiber from, Fiber to) { swapcontext(&from->c, &to->c); }
static void fiber_free(Fiber f) { free(f->stack); free(f); }
#endif

typedef struct { Fiber f; uint32_t sp, ra; int waits; } Task;
#define MAX_TASKS 128
static Task task[MAX_TASKS];
static Task *now, *dead;

/* task[0] runs on the stack that the program started on: that one stays, a quick load begins again there */
static void drop(Task *t) {
    const Fiber f = t->f;
    if (t != &task[0] && f) fiber_free(f);
    *t = (Task){ 0 };
    if (t == &task[0]) t->f = f;
}

static void (*at_home)(void);
static void woken(void) {   /* first thing on a fiber that gets the turn */
    if (at_home) { void (*f)(void) = at_home; at_home = 0; f(); }
    if (dead) { drop(dead); dead = 0; }   /* a task that left for good: its fiber can go only once another one runs */
}

/* quick load (savestate.c): run `then` on the first stack; it doesn't come back */
void rt_tasks_home(void (*then)(void)) {
    if (now && now != &task[0]) { at_home = then; fiber_go(now->f, task[0].f); }
    then();
}

/* ... and once the memory is the saved one: every waiting task starts again from what it saved there */
void rt_tasks_reset(void) {
    for (int i = 0; i < MAX_TASKS; i++) drop(&task[i]);
    dead = 0;
    if (now) now = &task[0];
}

#ifdef _WIN32
static void CALLBACK fiber_main(void *arg)
#else
static void fiber_main(void *arg)
#endif
{
    (void)arg;
    woken();
    for (;;) rt_dispatch(cpu.r[31]);   /* a task's function that returns is entered again, as on the PS1 */
}

static Task *slot_free(void) {
    for (int i = 0; i < MAX_TASKS; i++) if (!task[i].f) return &task[i];
    rt_fatal("more than %d tasks", MAX_TASKS);
    return 0;
}

static void regs(uint32_t at, int save) {   /* ra, sp, fp, gp, s0-s7 */
    static const uint8_t order[12] = { 31, 29, 30, 28, 16, 17, 18, 19, 20, 21, 22, 23 };
    for (uint32_t i = 0; i < 12; i++)
        if (save) mem_w32(at + i * 4, cpu.r[order[i]]); else cpu.r[order[i]] = mem_r32(at + i * 4);
}

/* go on with the task saved at `to`; the one that runs now is saved at `from`, or ends (from = 0) */
void paris_switch(uint32_t to, uint32_t from) {
    if (!now) { now = &task[0]; now->f = fiber_self(); }
    Task *old = now, *next = 0;
    if (from) { regs(from, 1); old->sp = cpu.r[29]; old->ra = cpu.r[31]; old->waits = 1; }
    regs(to, 0);
    for (int i = 0; i < MAX_TASKS && !next; i++)
        if (task[i].waits && task[i].sp == cpu.r[29] && task[i].ra == cpu.r[31]) next = &task[i];
    if (next == old) { old->waits = 0; return; }
    if (!next) {
        next = slot_free();
        if (!(next->f = fiber_new())) rt_fatal("no memory for a task");
    }
    if (!from) dead = old;
    next->waits = 0;
    now = next;
    fiber_go(old->f, next->f);
    woken();
}

/* a new task gets the stack from `base` up to `top`: whoever waited there was dropped by the game */
void paris_task_new(uint32_t base, uint32_t top) {
    for (int i = 0; i < MAX_TASKS; i++)
        if (task[i].waits && task[i].sp >= base && task[i].sp < top) drop(&task[i]);
}
