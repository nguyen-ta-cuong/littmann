// What SDKs do in apps, and what a breakpoint does not survive by itself. recorder_tests.blood runs all of it as one program, and recorder.py takes parts of it
// into programs that chance has written.
//
// Each part answers with a number that is the same each time, with the recorder of launches in the program and without it. What runs beside something else has
// `aside` in its name, since its place in the order is another one each time.
#include <dispatch/dispatch.h>
#include <libkern/OSCacheControl.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <mach-o/nlist.h>
#include <mach/mach.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define APART __attribute__((noinline))

__asm__(
    ".text\n.p2align 2\n"
    ".globl _hard_trap\n_hard_trap:\n  brk #1\n  ret\n"
    // A page that the program writes into, with 200 functions of 8 bytes. Nothing else is on it. The linker may neither leave one out nor fold two of them.
    ".p2align 14\n"
    ".globl _aside_spin\n_aside_spin:\n1: ldr w9, [x0]\n  cbnz w9, 1b\n  ret\n"
    ".globl _page_number\n_page_number:\n  nop\n  mov w0, #7\n  ret\n"
    ".macro ON_PAGE\n.no_dead_strip _on_page_\\@\n_on_page_\\@:\n  add w0, w0, #\\@\n  ret\n.endm\n"
    ".globl _page_first\n_page_first:\n.rept 200\n  ON_PAGE\n.endr\n"
    // A page of trampolines, which finds what to call one page before the place where it is mapped. SwiftTrace has one like this.
    ".p2align 14\n"
    ".globl _hop_page\n_hop_page:\n  sub x16, x30, #8\n  sub x16, x16, #0x4000\n  mov x30, x17\n  ldr x16, [x16]\n  br x16\n  nop\n"
    ".globl _hop_first\n_hop_first:\n  mov x17, x30\n  bl _hop_page\n"
    ".globl _hop_next\n.no_dead_strip _hop_next\n_hop_next:\n.rept 2000\n  mov x17, x30\n  bl _hop_page\n.endr\n"
    ".p2align 14\n"
    // One that is mapped by itself.
    ".globl _hop_behind\n.no_dead_strip _hop_behind\n_hop_behind:\n  add w0, w0, #3\n  ret\n"
    ".p2align 14\n"
    ".globl _hard_end\n.no_dead_strip _hard_end\n_hard_end:\n  ret\n");

// A crash reporter with two threads at its port. The first stops all threads of the program and traps in turn while it writes its report, and then the second one
// hears of that, as in KSCrash.

typedef struct { mach_msg_header_t head; mach_msg_body_t body; mach_msg_port_descriptor_t thread, task; NDR_record_t ndr; char rest[512]; } Raised;
typedef struct { mach_msg_header_t head; NDR_record_t ndr; kern_return_t result; } Said;
static mach_port_t of_reporter, reporters[2];
static _Atomic int heard, waits;
void hard_trap(void);
APART static void aside_write(void) { __asm__ volatile(""); }

APART static void aside_step_over(thread_act_t thread)
{
    arm_thread_state64_t s;
    mach_msg_type_number_t n = ARM_THREAD_STATE64_COUNT;
    thread_get_state(thread, ARM_THREAD_STATE64, (thread_state_t)&s, &n);
    s.__pc += 4;
    thread_set_state(thread, ARM_THREAD_STATE64, (thread_state_t)&s, n);
}

APART static void aside_stop_all(void)
{
    thread_act_array_t all;
    mach_msg_type_number_t n;
    task_threads(mach_task_self(), &all, &n);
    for (int goes = 0; goes < 2; goes++) {
        for (unsigned i = 0; i < n; i++) if (all[i] != reporters[0] && all[i] != reporters[1]) goes ? thread_resume(all[i]) : thread_suspend(all[i]);
        // The recorder is not among them, or this would be the end.
        if (!goes) aside_write();
    }
}

APART static void *aside_report(void *unused)
{
    for (reporters[waits] = mach_thread_self(), waits++;;) {
        Raised m;
        if (mach_msg(&m.head, MACH_RCV_MSG, 0, sizeof m, of_reporter, 0, 0)) return NULL;
        if (!heard++) {
            aside_stop_all();
            hard_trap();
        }
        aside_step_over(m.thread.name);
        Said s = { { MACH_MSGH_BITS(MACH_MSGH_BITS_REMOTE(m.head.msgh_bits), 0), sizeof s, m.head.msgh_remote_port, 0, 0, m.head.msgh_id + 100 }, m.ndr, KERN_SUCCESS };
        mach_msg(&s.head, MACH_SEND_MSG, sizeof s, 0, 0, 0, 0);
    }
}

// The lists of ports, as somebody gets them who does not say how much room there is. KSCrash does not. Nobody reads that number.
typedef struct { exception_mask_t masks[EXC_TYPES_COUNT]; mach_msg_type_number_t count; mach_port_t ports[EXC_TYPES_COUNT]; exception_behavior_t behaviors[EXC_TYPES_COUNT]; thread_state_flavor_t flavors[EXC_TYPES_COUNT]; } List;

APART static unsigned sum(const List *l)
{
    unsigned s = l->count;
    for (unsigned i = 0; i < l->count; i++) s = s * 31 + l->masks[i] * 7 + (l->ports[i] == of_reporter) + (unsigned)l->behaviors[i];
    return s;
}

unsigned hard_reporter(unsigned x)
{
    mach_port_t task = mach_task_self();
    exception_mask_t mask = EXC_MASK_BREAKPOINT | EXC_MASK_BAD_ACCESS;
    List before = {0}, now = {0}, one = {0}, of_thread = {0};
    mach_port_allocate(task, MACH_PORT_RIGHT_RECEIVE, &of_reporter);
    mach_port_insert_right(task, of_reporter, of_reporter, MACH_MSG_TYPE_MAKE_SEND);
    // These two go on until the end, and no signal is for them.
    sigset_t all, others;
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, &others);
    for (int i = 0; i < 2; i++) {
        pthread_t t;
        pthread_create(&t, NULL, aside_report, NULL);
        while (waits <= i) usleep(100);
    }
    pthread_sigmask(SIG_SETMASK, &others, NULL);
    task_swap_exception_ports(task, mask, of_reporter, EXCEPTION_DEFAULT | MACH_EXCEPTION_CODES, ARM_THREAD_STATE64, before.masks, &before.count, before.ports, before.behaviors, before.flavors);
    task_get_exception_ports(task, EXC_MASK_ALL, now.masks, &now.count, now.ports, now.behaviors, now.flavors);
    task_get_exception_ports(task, EXC_MASK_BREAKPOINT, one.masks, &one.count, one.ports, one.behaviors, one.flavors);
    thread_get_exception_ports(mach_thread_self(), EXC_MASK_ALL, of_thread.masks, &of_thread.count, of_thread.ports, of_thread.behaviors, of_thread.flavors);
    hard_trap();
    for (unsigned i = 0; i < before.count; i++) task_set_exception_ports(task, before.masks[i], before.ports[i], before.behaviors[i], before.flavors[i]);
    return (((x * 31 + sum(&before)) * 31 + sum(&now)) * 31 + sum(&one)) * 31 + sum(&of_thread) + (unsigned)heard;
}

// A program that writes into its own code. Two threads are on that page while others there run for the first time.

void *aside_spin(volatile int *);
unsigned page_number(void);
extern char page_first[];
static volatile int spins = 1;
APART static void *aside_on_page(void *unused) { return aside_spin(&spins); }

unsigned hard_page(unsigned x)
{
    vm_address_t at = (vm_address_t)page_number, page = trunc_page(at);
    kern_return_t e = vm_protect(mach_task_self(), page, vm_page_size, 0, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY);
    if (!e) ((volatile unsigned *)at)[1] = 0x52800120;
    if (!e) e = vm_protect(mach_task_self(), page, vm_page_size, 0, VM_PROT_READ | VM_PROT_EXECUTE);
    sys_icache_invalidate((void *)at, 12);
    pthread_t t[2];
    for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, aside_on_page, NULL);
    usleep(2000);
    x = x * 31 + page_number() + (unsigned)e;
    for (int i = 0; i < 200; i++) x = ((unsigned (*)(unsigned))(page_first + 8 * i))(x);
    spins = 0;
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    return x;
}

// Code that is mapped once more somewhere else, and runs there. What it calls runs for the first time as well.

extern char hop_page[], hop_first[], hop_behind[];
// The headers of iOS do not have this one, and SDKs declare it themselves.
kern_return_t mach_vm_remap(vm_map_t, vm_address_t *, vm_size_t, vm_address_t, int, vm_map_t, vm_address_t, boolean_t, vm_prot_t *, vm_prot_t *, vm_inherit_t);
APART static unsigned hop_1(unsigned x) { return x * 3 + 1; }
APART static unsigned hop_2(unsigned x) { return x ^ x >> 3; }
APART static unsigned hop_3(unsigned x) { return x * 7 + 5; }

unsigned hard_hops(unsigned x)
{
    vm_address_t room = 0;
    vm_prot_t now, most;
    vm_allocate(mach_task_self(), &room, 2 * PAGE_MAX_SIZE, VM_FLAGS_ANYWHERE);
    vm_address_t code = room + PAGE_MAX_SIZE;
    if (vm_remap(mach_task_self(), &code, PAGE_MAX_SIZE, 0, VM_FLAGS_FIXED | VM_FLAGS_OVERWRITE, mach_task_self(), (vm_address_t)hop_page, 0, &now, &most, VM_INHERIT_SHARE)) return 0;
    unsigned (*const all[])(unsigned) = { hop_1, hop_2, hop_3 };
    for (int i = 0; i < 3; i++) {
        vm_address_t entry = code + (vm_address_t)(hop_first - hop_page) + 8 * (vm_address_t)i;
        *(const void **)(entry - PAGE_MAX_SIZE) = (const void *)all[i];
        x = ((unsigned (*)(unsigned))entry)(x);
    }
    vm_address_t behind = 0;
    if (mach_vm_remap(mach_task_self(), &behind, PAGE_MAX_SIZE, 0, VM_FLAGS_ANYWHERE, mach_task_self(), (vm_address_t)hop_behind, 0, &now, &most, VM_INHERIT_SHARE)) return 0;
    return ((unsigned (*)(unsigned))behind)(x);
}

// Somebody makes a thread come back from the system again and again, as Mono does, while it goes from one new function to the next.

#define GO(n) APART static unsigned aside_go_##n(unsigned x) { return x * (2 * n + 3) ^ x >> 5; }
#define TEN(do, n) do(n##0) do(n##1) do(n##2) do(n##3) do(n##4) do(n##5) do(n##6) do(n##7) do(n##8) do(n##9)
#define HUNDRED(do, n) TEN(do, n##0) TEN(do, n##1) TEN(do, n##2) TEN(do, n##3) TEN(do, n##4) TEN(do, n##5) TEN(do, n##6) TEN(do, n##7) TEN(do, n##8) TEN(do, n##9)
#define NAME(n) aside_go_##n,
HUNDRED(GO, 1) HUNDRED(GO, 2) HUNDRED(GO, 3) HUNDRED(GO, 4) HUNDRED(GO, 5)
static unsigned (*const go[])(unsigned) = { HUNDRED(NAME, 1) HUNDRED(NAME, 2) HUNDRED(NAME, 3) HUNDRED(NAME, 4) HUNDRED(NAME, 5) };
static _Atomic int goes = 1;

APART static void *aside_go(void *x)
{
    unsigned y = *(unsigned *)x;
    for (unsigned i = 0; i < sizeof go / sizeof *go; i++) y = go[i](y);
    *(unsigned *)x = y;
    goes = 0;
    return NULL;
}

unsigned hard_aborts(unsigned x)
{
    pthread_t t;
    pthread_create(&t, NULL, aside_go, &x);
    mach_port_t thread = pthread_mach_thread_np(t);
    while (goes && !thread_suspend(thread)) {
        thread_abort(thread);
        thread_resume(thread);
        usleep(1);
    }
    pthread_join(t, NULL);
    return x;
}

// Much work at once, half of it for the background, and somebody who waits for all of it.

#define DO(n) APART static unsigned aside_do_##n(unsigned x) { return x * (2 * n + 1) ^ x >> 3; }
#define DO_NAME(n) aside_do_##n,
HUNDRED(DO, 1) HUNDRED(DO, 2) HUNDRED(DO, 3) HUNDRED(DO, 4)
static unsigned (*const work[])(unsigned) = { HUNDRED(DO_NAME, 1) HUNDRED(DO_NAME, 2) HUNDRED(DO_NAME, 3) HUNDRED(DO_NAME, 4) };
static _Atomic unsigned done;
APART static void aside_do(void *n) { done += work[(long)n]((unsigned)(long)n + 9); }

unsigned hard_queues(unsigned x)
{
    dispatch_group_t all = dispatch_group_create();
    for (long i = 0; i < (long)(sizeof work / sizeof *work); i++) dispatch_group_async_f(all, dispatch_get_global_queue(i % 2 ? QOS_CLASS_BACKGROUND : QOS_CLASS_USER_INTERACTIVE, 0), (void *)i, aside_do);
    dispatch_group_wait(all, DISPATCH_TIME_FOREVER);
    return x + done;
}

// What fishhook does: it changes where a function of the system leads in each image. Then the program hears of every message.

static mach_msg_return_t (*volatile real_message)(mach_msg_header_t *, mach_msg_option_t, mach_msg_size_t, mach_msg_size_t, mach_port_t, mach_msg_timeout_t, mach_port_t) = mach_msg;

APART static mach_msg_return_t aside_message(mach_msg_header_t *head, mach_msg_option_t option, mach_msg_size_t sent, mach_msg_size_t room, mach_port_t port, mach_msg_timeout_t timeout, mach_port_t notify)
{
    return real_message(head, option, sent, room, port, timeout, notify);
}

APART static void rebind(const char *name, const void *with, const struct mach_header *image, intptr_t slide)
{
    const struct segment_command_64 *links = NULL;
    const struct symtab_command *names = NULL;
    const struct dysymtab_command *indirect = NULL;
    for (int is_second = 0; is_second < 2; is_second++) {
        const char *at = (const char *)image + sizeof(struct mach_header_64);
        for (uint32_t i = 0; i < image->ncmds; i++, at += ((const struct load_command *)at)->cmdsize) {
            const struct load_command *c = (const void *)at;
            const struct segment_command_64 *s = (const void *)at;
            if (c->cmd == LC_SYMTAB) names = (const void *)c;
            if (c->cmd == LC_DYSYMTAB) indirect = (const void *)c;
            if (c->cmd != LC_SEGMENT_64) continue;
            if (!strcmp(s->segname, SEG_LINKEDIT)) links = s;
            if (!is_second || !links || !names || !indirect || strncmp(s->segname, SEG_DATA, 6)) continue;
            const char *file = (const char *)(links->vmaddr + (uint64_t)slide - links->fileoff);
            const struct section_64 *section = (const void *)(s + 1);
            for (uint32_t k = 0; k < s->nsects; k++, section++) {
                uint32_t type = section->flags & SECTION_TYPE;
                if (type != S_LAZY_SYMBOL_POINTERS && type != S_NON_LAZY_SYMBOL_POINTERS) continue;
                const void **slot = (const void **)(section->addr + (uint64_t)slide);
                for (uint64_t n = 0; n < section->size / 8; n++) {
                    uint32_t symbol = ((const uint32_t *)(file + indirect->indirectsymoff))[section->reserved1 + n];
                    if (symbol & (INDIRECT_SYMBOL_ABS | INDIRECT_SYMBOL_LOCAL)) continue;
                    if (strcmp(file + names->stroff + ((const struct nlist_64 *)(file + names->symoff))[symbol].n_un.n_strx, name)) continue;
                    if (!vm_protect(mach_task_self(), section->addr + (uint64_t)slide, section->size, 0, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY)) slot[n] = with;
                }
            }
        }
    }
}

APART static void rebind_all(const char *name, const void *with)
{
    for (uint32_t i = 0; i < _dyld_image_count(); i++) if (!(_dyld_get_image_header(i)->flags & MH_DYLIB_IN_CACHE)) rebind(name, with, _dyld_get_image_header(i), _dyld_get_image_vmaddr_slide(i));
}

APART static unsigned with_hooks(unsigned x) { return x * 5 + 2; }

unsigned hard_hooks(unsigned x)
{
    rebind_all("_mach_msg", (const void *)aside_message);
    // This runs before anybody has come to the hook itself.
    x = with_hooks(x);
    mach_msg_header_t none = {0};
    return x * 31 + (mach_msg(&none, 0, 0, 0, 0, 0, 0) == 0);
}

#ifdef ALONE
// Whether somebody asks Dispatch for anything within so many tenths of a second. That is the one answer which is another one with the recorder: when threads have
// stopped, it gives Dispatch something to do, since macOS can forget work for the background then. This happens in one of fifty runs of `hard_queues`, and
// nobody waits for it here. In a program that does not use Dispatch, the recorder does not either.
static _Atomic unsigned asked;
APART static void aside_async(dispatch_queue_t queue, void *with, dispatch_function_t work) { asked += queue && work; }
APART static void aside_nothing(void *unused) {}

static unsigned rests(unsigned tenths)
{
    rebind_all("_dispatch_async_f", (const void *)aside_async);
    for (unsigned i = 0; i < tenths && !asked; i++) usleep(100000);
    // It comes once more, because the one who counts here has run for the first time, and then there is nothing left that could stop.
    if (asked) usleep(700000);
    return asked > 2 ? asked : asked > 0;
}

static unsigned asks(unsigned tenths)
{
    dispatch_async_f(dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0), NULL, aside_nothing);
    return rests(tenths);
}

// The parts from the fourth on run, or the one that is named, with a number for it. A Mac with much to do can let work for the background wait for long.
int main(int count, char **words)
{
    const struct { const char *name; unsigned (*run)(unsigned); } parts[] = { { "rests", rests }, { "asks", asks }, { "queues", hard_queues }, { "hops", hard_hops }, { "page", hard_page }, { "aborts", hard_aborts }, { "hooks", hard_hooks }, { "reporter", hard_reporter } };
    for (unsigned i = 0; i < sizeof parts / sizeof *parts; i++) {
        if (count > 1 ? strcmp(words[1], parts[i].name) : i < 3) continue;
        printf("%s %u\n", parts[i].name, parts[i].run(count > 2 ? (unsigned)atoi(words[2]) : i));
        fflush(stdout);
    }
}
#endif
