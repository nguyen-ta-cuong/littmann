#!/usr/bin/env python3
"""recorder.py SEED COUNT [--keep FOLDER] [--all] [--runs N]

Is what the recorder of launches writes down (host/macos/recorder.c) what has really run, in that order, and does a program notice that it is watched? This
writes COUNT programs for the Mac by chance: C, C++, Objective-C, Swift and assembler in one program, a library that it is linked with and one that it loads
later, lets go and loads again, `+load` methods and constructors, tables for `switch`, tables, texts and marked data among the functions of the assembler,
threads one after the other and all at once, a profiler that stops the other threads, signals, forks, code that writes into itself, a crash reporter in each
form that Mach has, and what else SDKs do that a breakpoint does not survive by itself (hard.c).

Each program is built twice. In one build, the compiler calls a function of this script at the beginning of every other one (-fsanitize-coverage), and
so says itself what ran and when. The other build is as people make it, and runs without the recorder and N times (3) with it.

- A function that has run and that the recorder does not have, one that it has at another place or twice, and one that has not run are mistakes.
- So is every difference in what the program prints, or in how it ends.
- Functions that only the linker or the back end of the compiler makes are not counted by anybody else, and are only listed. --all prints their names.

The exit code is 1 when there was a mistake. The same SEED makes the same programs, and each takes about 3 seconds. This needs Xcode, and neither a
simulator nor littmann. --keep has the programs with a mistake.
"""
import concurrent.futures
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RECORDER = os.environ.get('RECORDER') or os.path.join(ROOT, 'host', 'macos', 'recorder.c')
TARGET = 'arm64-apple-macos14.0'
SECONDS = 60

# What both builds have in front of each source.
HEADER = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define APART __attribute__((noinline))
#ifdef __cplusplus
extern "C" {
#endif
unsigned fold(const void *, unsigned);
'''

# The other witness. The compiler calls the first function from every function, with a word of its own for each, and hands a list of all of them to the second.
WITNESS = r'''
#include <dlfcn.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static _Atomic int file = -1, id;
static void say(const char *what, uintptr_t at) {
    Dl_info i; char line[600];
    if (file == -1) { id = getpid(); file = open(getenv("WITNESS"), O_WRONLY | O_CREAT | O_APPEND, 0600); }
    // What runs in a process that was forked is nothing of the program.
    if (file < 0 || getpid() != id || !dladdr((void *)at, &i)) return;
    write(file, line, (size_t)snprintf(line, sizeof line, "%s %s %lx\n", what, strrchr(i.dli_fname, '/') + 1, at - (uintptr_t)i.dli_fbase));
}
void __sanitizer_cov_trace_pc_guard(uint32_t *seen) { if (!atomic_exchange((_Atomic uint32_t *)seen, 1)) say("ran", (uintptr_t)__builtin_return_address(0) - 4); }
void __sanitizer_cov_trace_pc_guard_init(uint32_t *from, uint32_t *to) {}
void __sanitizer_cov_pcs_init(const uintptr_t *at, const uintptr_t *end) { for (; at < end; at += 2) say("has", at[0]); }
void saw(uintptr_t at) { say("ran", at - 8); }
'''

# A function of the assembler says it itself, without a change to any register that it could use.
SAW = r'''
.globl _saw_here
.p2align 2
_saw_here:
  stp x0, x1, [sp, #-176]!
  stp x2, x3, [sp, #16]
  stp x4, x5, [sp, #32]
  stp x6, x7, [sp, #48]
  stp x8, x9, [sp, #64]
  stp x10, x11, [sp, #80]
  stp x12, x13, [sp, #96]
  stp x14, x15, [sp, #112]
  stp x16, x17, [sp, #128]
  stp x29, x30, [sp, #144]
  mov x0, x30
  bl _saw
  ldp x29, x30, [sp, #144]
  ldp x16, x17, [sp, #128]
  ldp x14, x15, [sp, #112]
  ldp x12, x13, [sp, #96]
  ldp x10, x11, [sp, #80]
  ldp x8, x9, [sp, #64]
  ldp x6, x7, [sp, #48]
  ldp x4, x5, [sp, #32]
  ldp x2, x3, [sp, #16]
  ldp x0, x1, [sp], #176
  ret
'''

ENTER = '''
.macro ENTER
#ifdef WITNESSED
  stp x29, x30, [sp, #-16]!
  bl _saw_here
  ldp x29, x30, [sp], #16
#endif
.endm
.text
'''

# Threads that all come to the same functions at once, and each to some of its own.
CROWD = r'''
#define OWN(t, i) APART static unsigned own_##t##_##i(unsigned x) { return x * (t * 100 + i + 3) ^ x >> 5; }
#define ALL(i) APART static unsigned all_##i(unsigned x) { return x * (i + 1000) ^ x >> 7; }
#define EACH(do, t) do(t, 0) do(t, 1) do(t, 2) do(t, 3) do(t, 4) do(t, 5) do(t, 6) do(t, 7)
#define NAME(t, i) own_##t##_##i,
EACH(OWN, 0) EACH(OWN, 1) EACH(OWN, 2) EACH(OWN, 3) EACH(OWN, 4) EACH(OWN, 5) EACH(OWN, 6) EACH(OWN, 7) ALL(0) ALL(1) ALL(2) ALL(3) ALL(4) ALL(5) ALL(6) ALL(7)
static unsigned (*const own[8][8])(unsigned) = { { EACH(NAME, 0) }, { EACH(NAME, 1) }, { EACH(NAME, 2) }, { EACH(NAME, 3) }, { EACH(NAME, 4) }, { EACH(NAME, 5) }, { EACH(NAME, 6) }, { EACH(NAME, 7) } };
static unsigned (*const all[8])(unsigned) = { all_0, all_1, all_2, all_3, all_4, all_5, all_6, all_7 };
static _Atomic int here; static unsigned came[8];
APART static void *run_in_crowd(void *n) { long t = (long)n; unsigned x = (unsigned)t; here++; while (here < 8) {} for (int i = 0; i < 8; i++) x = all[i](own[t][i](x)); came[t] = x; return NULL; }
unsigned crowd(void) { pthread_t t[8]; unsigned s = 0; for (long i = 0; i < 8; i++) pthread_create(&t[i], NULL, run_in_crowd, (void *)i); for (int i = 0; i < 8; i++) { pthread_join(t[i], NULL); s = s * 31 + came[i]; } return s; }
'''

# A profiler that stops all other threads, and comes to new functions while they stand still.
STOPPER = r'''
#include <mach/mach.h>
static _Atomic int busy = 1, begun;
APART static void *work(void *n) { begun++; while (busy) {} return NULL; }
APART static unsigned look_1(unsigned x) { return x * 3 + 1; }
APART static unsigned look_2(unsigned x) { return look_1(x) ^ 77; }
APART static unsigned look_3(unsigned x) { return look_2(x) * 5; }
unsigned stop_others(unsigned x) {
    pthread_t t[2]; for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, work, NULL); while (begun < 2) {}
    thread_act_array_t all; mach_msg_type_number_t n; task_threads(mach_task_self(), &all, &n); mach_port_t me = mach_thread_self();
    for (unsigned i = 0; i < n; i++) if (all[i] != me) thread_suspend(all[i]);
    x = look_3(x);
    for (unsigned i = 0; i < n; i++) if (all[i] != me) thread_resume(all[i]);
    // How many there are changes from run to run, since one that has ended goes a moment later. None of them may be one of the recorder.
    unsigned strangers = 0; for (unsigned i = 0; i < n; i++) { char name[64] = ""; pthread_t p = pthread_from_mach_thread_np(all[i]); if (p) pthread_getname_np(p, name, sizeof name); strangers += !strncmp(name, "littmann", 8); }
    busy = 0; for (int i = 0; i < 2; i++) pthread_join(t[i], NULL); return x * 100 + strangers;
}
'''

# The main thread takes no signals for a while, so each goes to whoever does.
SIGNALS = r'''
#include <signal.h>
static volatile sig_atomic_t taken; static _Atomic int is_open; static pthread_t taker;
APART static void by_signal(int s) { taken++; if (!pthread_equal(pthread_self(), taker)) write(1, "somebody else took it\n", 22); }
APART static void *take(void *n) { sigset_t s; int k; sigemptyset(&s); sigaddset(&s, SIGUSR1); sigwait(&s, &k); sigemptyset(&s); sigaddset(&s, SIGUSR2); pthread_sigmask(SIG_UNBLOCK, &s, NULL); is_open = 1; while (taken < 1) usleep(100); return NULL; }
unsigned signals(void) { sigset_t s, before; sigemptyset(&s); sigaddset(&s, SIGUSR1); sigaddset(&s, SIGUSR2); pthread_sigmask(SIG_BLOCK, &s, &before); signal(SIGUSR2, by_signal);
    pthread_create(&taker, NULL, take, NULL); kill(getpid(), SIGUSR1); while (!is_open) usleep(100); kill(getpid(), SIGUSR2); pthread_join(taker, NULL); pthread_sigmask(SIG_SETMASK, &before, NULL); return (unsigned)taken; }
'''

# A process that comes from this one, and one that ends early. The crash reporter hears of that one as well, and must not step over its trap.
FORKS = r'''
#include <mach/mach.h>
#include <sys/wait.h>
unsigned word_ends(void);
APART static unsigned of_child_1(unsigned x) { return x * 7 + 1; }
APART static unsigned of_child_2(unsigned x) { return of_child_1(x) >> 3; }
APART static unsigned of_child_3(unsigned x) { return x ^ 21; }
unsigned forks(unsigned x) { int s; pid_t p = fork(); if (!p) _exit((int)(of_child_2(x) & 63)); waitpid(p, &s, 0); x = x * 31 + (unsigned)s; p = fork(); if (!p) { if (STEPS) task_set_exception_ports(mach_task_self(), EXC_MASK_ALL, MACH_PORT_NULL, EXCEPTION_DEFAULT, ARM_THREAD_STATE64); of_child_1(x); word_ends(); _exit(1); } waitpid(p, &s, 0); x = x * 31 + (unsigned)s;
    p = vfork(); if (!p) _exit((int)(of_child_3(x) & 63)); waitpid(p, &s, 0); return x * 31 + (unsigned)s; }
'''

# A program that writes into its own code: it makes a page its own, and changes a number in a function there. Nothing else is on that page. Then it maps a whole page
# of code once more somewhere else, and runs that, as libffi does for callbacks.
OWN_CODE = r'''
#include <libkern/OSCacheControl.h>
#include <mach/mach.h>
unsigned own_number(void); unsigned own_other(void); unsigned own_page(unsigned); unsigned own_last(void);
__asm__(".text\n.p2align 14\n.globl _own_number\n_own_number:\n  nop\n  mov w0, #7\n  ret\n.globl _own_other\n_own_other:\n  mov w0, #4\n  ret\n.globl _own_rest\n_own_rest:\n  .fill 4000, 4, 0xd503201f\n  ret\n.p2align 14\n.globl _own_page\n_own_page:\n.rept 4094\n  add w0, w0, #1\n.endr\n  eor w0, w0, #1\n  ret\n.globl _own_last\n_own_last:\n  mov w0, #8\n  ret\n");
unsigned own_code(void) {
    vm_address_t at = (vm_address_t)own_number, page = trunc_page(at); kern_return_t e = vm_protect(mach_task_self(), page, vm_page_size, 0, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY);
    if (!e) { ((volatile unsigned *)at)[1] = 0x52800120; e = vm_protect(mach_task_self(), page, vm_page_size, 0, VM_PROT_READ | VM_PROT_EXECUTE); sys_icache_invalidate((void *)at, 12); }
    vm_address_t copy = 0; vm_prot_t now, most; if (!e) e = vm_remap(mach_task_self(), &copy, vm_page_size, 0, VM_FLAGS_ANYWHERE, mach_task_self(), (vm_address_t)own_page, 0, &now, &most, VM_INHERIT_SHARE);
    return (unsigned)e * 1000 + own_number() * 100 + own_other() + (e ? 0 : ((unsigned (*)(unsigned))copy)(3)) + own_last(); }
'''

# Threads that each set a port of their own, more than the recorder has places for, and see whether it is there.
PORTS = r'''
#include <mach/mach.h>
static mach_port_t of_all; static _Atomic unsigned good;
APART static void *with_port(void *n) { mach_port_t me = mach_thread_self(), port = (long)n % 3 ? of_all : MACH_PORT_NULL; if (thread_set_exception_ports(me, EXC_MASK_BREAKPOINT | EXC_MASK_CRASH, port, EXCEPTION_DEFAULT, ARM_THREAD_STATE64)) return NULL;
    exception_mask_t m[EXC_TYPES_COUNT]; mach_msg_type_number_t c = EXC_TYPES_COUNT; mach_port_t p[EXC_TYPES_COUNT]; exception_behavior_t b[EXC_TYPES_COUNT]; thread_state_flavor_t f[EXC_TYPES_COUNT];
    if (!thread_get_exception_ports(me, EXC_MASK_BREAKPOINT, m, &c, p, b, f)) good += c == 1 && p[0] == port && b[0] == EXCEPTION_DEFAULT && m[0] == EXC_MASK_BREAKPOINT; return NULL; }
unsigned ports(void) { mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &of_all); mach_port_insert_right(mach_task_self(), of_all, of_all, MACH_MSG_TYPE_MAKE_SEND);
    for (long i = 0; i < 4500; i++) { pthread_t t; pthread_create(&t, NULL, with_port, (void *)i); pthread_join(t, NULL); } return good; }
'''

# A crash reporter that steps over the traps of the program. FORM, WIDE, OF_THREAD, SWAPS and STEPS say how. One that does not step over them leaves them to
# whoever comes next.
REPORTER = r'''
#include <mach/mach.h>
#include <signal.h>
typedef struct { mach_msg_header_t h; char rest[8192]; } Message;
static mach_port_t port; static _Atomic int told, waits;
APART static unsigned write_report(unsigned x) { return x * 13 + 5; }
APART static unsigned read_state(unsigned x) { return write_report(x) ^ 9; }
APART static void *report(void *n) { waits = 1; for (;;) { static Message m, r; memset(&r, 0, sizeof r); if (mach_msg(&m.h, MACH_RCV_MSG, 0, sizeof m, port, 0, 0)) return NULL;
    int id = m.h.msgh_id, form = (id - 1) % 4 + 1, wide = id > 2404, no = STEPS ? 0 : KERN_FAILURE; char *p = m.rest, *q = r.rest; thread_act_t t = 0;
    if (form != 2) { mach_msg_port_descriptor_t d; memcpy(&d, p + 4, sizeof d); t = d.name; p += 28; } int type; memcpy(&type, p + 8, 4); p += wide ? 32 : 24; told += (int)(read_state((unsigned)(id * 100 + type)) % 1000);
    memcpy(q, &NDR_record, 8); memcpy(q + 8, &no, 4); q += 12;
    if (form == 1 && STEPS) { arm_thread_state64_t s; mach_msg_type_number_t c = ARM_THREAD_STATE64_COUNT; thread_get_state(t, ARM_THREAD_STATE64, (thread_state_t)&s, &c); s.__pc += 4; thread_set_state(t, ARM_THREAD_STATE64, (thread_state_t)&s, c); }
    if (form > 1) { arm_thread_state64_t s; memcpy(&s, p + 8, sizeof s); s.__pc += 4; memcpy(q, p, 8); memcpy(q + 8, &s, sizeof s); q += 8 + sizeof s; }
    r.h = (mach_msg_header_t){ MACH_MSGH_BITS(MACH_MSGH_BITS_REMOTE(m.h.msgh_bits), 0), (unsigned)(q - (char *)&r), m.h.msgh_remote_port, 0, 0, id + 100 }; mach_msg(&r.h, MACH_SEND_MSG, r.h.msgh_size, 0, 0, 0, 0); } }
unsigned traps(unsigned);
__asm__(".text\n.p2align 2\n.globl _traps\n_traps:\n  brk #1\n  add w0, w0, #1\n  ret\n");
APART static void by_trap(int s) { const char say[] = "SIGTRAP\n"; write(1, say, 8); _exit(9); }
unsigned set_reporter(void) {
    mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &port); mach_port_insert_right(mach_task_self(), port, port, MACH_MSG_TYPE_MAKE_SEND); pthread_t h; sigset_t all, before; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, &before); pthread_create(&h, NULL, report, NULL); pthread_sigmask(SIG_SETMASK, &before, NULL); while (!waits) {}
    exception_mask_t mask = EXC_MASK_BREAKPOINT | EXC_MASK_BAD_ACCESS | EXC_MASK_CRASH, masks[EXC_TYPES_COUNT]; mach_msg_type_number_t n = EXC_TYPES_COUNT; mach_port_t ports[EXC_TYPES_COUNT]; exception_behavior_t b[EXC_TYPES_COUNT]; thread_state_flavor_t f[EXC_TYPES_COUNT];
    exception_behavior_t behavior = FORM | (WIDE ? MACH_EXCEPTION_CODES : 0); kern_return_t e;
    if (OF_THREAD) e = SWAPS ? thread_swap_exception_ports(mach_thread_self(), mask, port, behavior, ARM_THREAD_STATE64, masks, &n, ports, b, f) : thread_set_exception_ports(mach_thread_self(), mask, port, behavior, ARM_THREAD_STATE64);
    else e = SWAPS ? task_swap_exception_ports(mach_task_self(), mask, port, behavior, ARM_THREAD_STATE64, masks, &n, ports, b, f) : task_set_exception_ports(mach_task_self(), mask, port, behavior, ARM_THREAD_STATE64);
    signal(SIGTRAP, by_trap); n = EXC_TYPES_COUNT; task_get_exception_ports(mach_task_self(), EXC_MASK_ALL, masks, &n, ports, b, f); unsigned s = (unsigned)e; for (unsigned i = 0; i < n; i++) s = s * 31 + masks[i] + (ports[i] == port) + (unsigned)b[i]; return s; }
unsigned trap(unsigned x) { x = traps(x); return x * 31 + (unsigned)told; }
'''

SWIFT = r'''
import Foundation
protocol Boat { var seats: Int { get }; func fare(_ n: Int) -> Int }
extension Boat { func round(_ n: Int) -> Int { fare(n) + fare(n / 2) } }
struct Ferry: Boat { let seats: Int; func fare(_ n: Int) -> Int { n > seats ? seats * @1 : n * @2 } }
final class Tug: Boat { lazy var crew: [Int] = (1...@3).map { $0 * $0 }; var seats: Int { crew.count }; func fare(_ n: Int) -> Int { crew.reduce(n, ^) } ; deinit { gone += 1 } }
enum Wind { case calm, breeze(Int), storm(Int, Int); var waves: Int { switch self { case .calm: return 0; case .breeze(let n): return n * 2; case .storm(let a, let b): return a * b } } }
struct Sunk: Error { let at: Int }
nonisolated(unsafe) var gone = 0
let timetable: [String: Int] = ["one": @1, "two": @2, "three": @3]
@inline(never) func best<T: Comparable>(_ all: [T]) -> T { var b = all[0]; for x in all where x > b { b = x }; return b }
@inline(never) func sail(_ n: Int) throws -> Int { if n % @4 == 0 { throw Sunk(at: n) }; return n * 3 }
@inline(never) func total(_ all: [any Boat], _ n: Int) -> Int { all.map { $0.round(n) }.reduce(0, +) }
actor Dock { var n = 0; func land(_ x: Int) -> Int { n += x; return n } }
@inline(never) func arrive(_ n: Int) async -> Int { let d = Dock(); var s = 0; for i in 0..<n { s = s &* 31 &+ (await d.land(i)) }; return s }
final class Out: @unchecked Sendable { var value = 0 }
@_cdecl("swift_part") public func swiftPart(_ x: UInt32) -> UInt32 {
    let n = Int(x % 50); var s = total([Ferry(seats: 20), Tug()], n)
    s = s &* 31 &+ best([n, @1, 7]) &+ best(["b", "a\(n)"]).count
    for i in 0..<@4 { do { s = s &* 31 &+ (try sail(n + i)) } catch let e as Sunk { s ^= e.at } catch { } }
    for w in [Wind.calm, .breeze(n), .storm(n, 3)] { s = s &* 31 &+ w.waves }
    s = s &* 31 &+ timetable.values.sorted { $0 < $1 }.reduce(0) { $0 &* 7 &+ $1 } &+ gone
    return UInt32(truncatingIfNeeded: s)
}
@_cdecl("swift_async") public func swiftAsync(_ x: UInt32) -> UInt32 {
    let done = DispatchSemaphore(value: 0), out = Out()
    Task.detached { out.value = await arrive(Int(x % 9) + 2); done.signal() }
    done.wait(); return UInt32(truncatingIfNeeded: out.value)
}
'''

# Words that a compiler makes all the time, for tables that look like code.
USUAL = [0xa9bf7bfd, 0x910003fd, 0xaa0003f3, 0xf9400000, 0x52800020, 0x0b010000, 0xb9400008, 0x8b080129, 0x540000a1, 0xb4000060, 0x7100041f, 0xd503201f, 0x1e601000, 0x3dc00000]


def leaves(word):
    """Whether a function could end with this word. Nobody can tell a table from a function when all of it looks like one."""
    return word & 0xfffffc1f in (0xd65f0000, 0xd61f0000, 0xd63f0000) or word in (0xd65f0bff, 0xd65f0fff) or word & 0xfefff800 == 0xd61f0800 or word & 0xffe0001f == 0xd4200000


class Program:
    """One that `chance` writes. `sources` has the files of each image, and `stages` what the main function does, one after the other."""

    def __init__(self, chance):
        self.chance, self.sources, self.stages, self.tables, self.lists = chance, {'nimbus': {}, 'libKit.dylib': {}, 'libLate.dylib': {}}, [], [], []
        # Functions of the assembler that have data behind their last instruction. The recorder may leave these alone.
        self.mixed = set()
        c = chance
        for name, image in [('harbor.c', 'nimbus'), ('fares.c', 'nimbus'), ('kit.c', 'libKit.dylib'), ('late.c', 'libLate.dylib')]:
            self.sources[image][name] = self.c_source(name[:-2], c.randrange(4, 26))
        self.sources['nimbus']['boats.cpp'] = self.cpp_source()
        self.sources['nimbus']['docks.m'] = self.objc_source()
        self.sources['nimbus']['words.S'] = self.assembler()
        self.stage('part_harbor(%d)' % c.randrange(1000)), self.stage('part_fares(%d)' % c.randrange(1000)), self.stage('part_kit(%d)' % c.randrange(1000))
        self.stage('part_boats(%d)' % c.randrange(1000)), self.stage('part_docks(%d)' % c.randrange(1000))
        self.stage('late(%d, "part_late", %d)' % (c.randrange(1000), c.randrange(2)))
        if c.random() < 0.5:
            self.stage('late(%d, "again_late", 1)' % c.randrange(1000))
        for part, text, call, share in [('crowd', CROWD, 'crowd()', 0.5), ('stopper', STOPPER, 'stop_others(%d)' % c.randrange(99), 0.4), ('signals', SIGNALS, 'signals()', 0.4), ('forks', FORKS, 'forks(%d)' % c.randrange(99), 0.4),
                                         ('own', OWN_CODE, 'own_code()', 0.3), ('ports', PORTS, 'ports()', 0.1)]:
            if c.random() < share:
                self.sources['nimbus'][part + '.c'] = '#define STEPS 0\n' + HEADER.replace('extern "C" {', '') + text
                self.stage(call)
        for part in c.sample(['page', 'hops', 'aborts', 'queues', 'hooks', 'reporter'], c.choice([0, 0, 1, 2, 6])):
            with open(os.path.join(HERE, 'hard.c')) as f:
                self.sources['nimbus']['hard.c'] = f.read()
            self.stage('hard_%s(%d)' % (part, c.randrange(1000)))
        if c.random() < 0.6:
            numbers = [c.randrange(2, 40) for _ in range(3)] + [c.randrange(2, 5)]
            self.sources['nimbus']['ferry.swift'] = re.sub(r'@(\d)', lambda m: str(numbers[int(m[1]) - 1]), SWIFT)
            self.stage('swift_part(%d)' % c.randrange(1000))
            if c.random() < 0.6:
                self.stage('swift_async(%d)' % c.randrange(1000))
        for name, count in self.tables:
            self.stage('fold(%s, %d)' % (name, count))
        c.shuffle(self.stages)
        # A task of Swift goes on for a moment when nobody waits for it anymore. So nothing else of Swift may come behind it.
        swift = [i for i, x in enumerate(self.stages) if x.startswith('swift_')]
        if len(swift) == 2 and self.stages[swift[0]].startswith('swift_async'):
            self.stages[swift[0]], self.stages[swift[1]] = self.stages[swift[1]], self.stages[swift[0]]
        self.ends = 'return 0;'
        if c.random() < 0.6:
            steps = c.random() < 0.7
            choice = dict(FORM=c.randrange(1, 4), WIDE=c.randrange(2), OF_THREAD=c.randrange(2), SWAPS=c.randrange(2), STEPS=int(steps))
            self.sources['nimbus']['reporter.c'] = ''.join('#define %s %d\n' % x for x in choice.items()) + HEADER.replace('extern "C" {', '') + REPORTER
            self.stages.insert(c.randrange(len(self.stages)), 'set_reporter()')
            if 'forks.c' in self.sources['nimbus']:
                self.sources['nimbus']['forks.c'] = '#define STEPS %d\n' % steps + self.sources['nimbus']['forks.c'].replace('#define STEPS 0\n', '')
            # Not before the reporter is there.
            at = self.stages.index('set_reporter()')
            if steps:
                self.stages[c.randrange(at + 1, len(self.stages) + 1):0] = ['trap(%d)' % c.randrange(99)]
            else:
                self.ends = 'trap(1); return 0;'
        elif c.random() < 0.2:
            self.ends = '__builtin_trap();'
        self.levels = {name: c.choice(['-O0', '-O1', '-O2', '-Os', '-Oz']) for files in self.sources.values() for name in files}
        self.links = [x for x in ['-Wl,-dead_strip', '-Wl,-no_deduplicate'] if c.random() < 0.4]
        self.sources['nimbus']['main.c'] = self.main_source()
        self.levels['main.c'] = '-O1'

    def stage(self, call):
        self.stages.append(call)

    def main_source(self):
        declared = sorted({re.match(r'\w+', s)[0] for s in [*self.stages, self.ends]} - {'fold', 'follow', 'late', 'return', '__builtin_trap'})
        return HEADER.replace('extern "C" {', '') + '#include <dlfcn.h>\n' + ''.join('unsigned %s();\n' % n for n in declared) + ''.join('extern const char %s[];\n' % n for n in [n for n, _ in self.tables] + self.lists) + r'''
unsigned fold(const void *at, unsigned n) { unsigned s = 7; for (unsigned i = 0; i < n; i++) s = s * 31 + ((const unsigned char *)at)[i]; return s; }
// Goes where each word of a list of calls leads, as the runtime of Mono does.
static unsigned follow(const char *at, int n, unsigned x) { for (int i = 0; i < n; i++) { unsigned w; memcpy(&w, at + 4 * i, 4); if (w >> 26 != 37) return 1; x = ((unsigned (*)(unsigned))(at + 4 * i + ((int)(w << 6) >> 4)))(x); } return x; }
APART static unsigned late(unsigned x, const char *name, int goes) { void *h = dlopen("@executable_path/libLate.dylib", RTLD_NOW); if (!h) { puts(dlerror()); return 0; } x = ((unsigned (*)(unsigned))dlsym(h, name))(x); if (goes) dlclose(h); return x; }
int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);
''' + ''.join('    printf("%d %%u\\n", (unsigned)%s); usleep(300);\n' % x for x in enumerate(self.stages)) + '    puts("done"); fflush(stdout); %s%s\n}\n' % ('usleep(50000); ' if any(x.startswith('swift_async') for x in self.stages) else '', self.ends)

    # Sources that chance writes.

    def statements(self, others, plain):
        """What a function does with `x`. It calls `others`, which come behind it, and has nothing that is not the same each time."""
        c, out = self.chance, []
        for _ in range(c.randrange(1, 6)):
            a, b, n = c.randrange(3, 9999) | 1, c.randrange(1, 9999), c.randrange(2, 9)
            call = '%s(x + %d, deep - 1)' % (c.choice(others), b) if others else 'x * %du' % a
            kinds = ['x = x * %du + %d;' % (a, b), 'x ^= x >> %d;' % (n + 3), 'for (unsigned i = 0; i < x %% %d + 1; i++) x = x * %du + i;' % (n, a), 'if (x %% %d < %d) x += %s;' % (n, c.randrange(1, n + 1), call),
                     'x ^= %s;' % call, '{ char t[40]; snprintf(t, sizeof t, "ferry %%u", x %% %d); x += (unsigned)strlen(t) * %du + (unsigned char)t[6]; }' % (b, a)]
            if plain:
                kinds.append('{ static unsigned times; x += ++times * %du; }' % a)
            if c.random() < 0.35:
                cases = c.randrange(4, 24)
                kinds = ['switch (x %% %d) { %s }' % (cases + c.randrange(3), ' '.join('case %d: %s %s' % (i, c.choice(['x += %d;' % c.randrange(9999), 'x ^= x << %d;' % c.randrange(1, 9), 'x = %s;' % (call if c.random() < 0.4 else 'x * 3 + %d' % i), 'puts("case %d"); x++;' % i]), c.choice(['break;', 'break;', 'break;', 'return x;', ''])) for i in range(cases)))]
            out.append(c.choice(kinds))
        return ' '.join(out)

    def functions(self, stem, count, plain=True):
        """`count` functions, each of which can call those behind it, and at the end a name for the first. Two files have functions with the same names."""
        c, names, out = self.chance, [], []
        for i in range(count):
            names.append(('same_%d' if c.random() < 0.2 else stem + '_%d') % i)
        twin = c.randrange(count)
        for i, name in enumerate(names):
            body = self.statements(names[i + 1:i + 9], plain)
            out.append('%sstatic unsigned %s(unsigned x, int deep) { if (deep <= 0) return x * %du; %s return x; }' % ('APART ' if c.random() < 0.7 else '', name, c.randrange(3, 999), body))
            if i == twin:
                # The linker makes one of two functions that are the same.
                out += ['APART static unsigned %s_%s(unsigned x) { return x * 77 ^ x >> 3; }' % (stem, n) for n in ('twin', 'other_twin')]
        out.reverse()
        return '\n'.join(out), names

    def c_source(self, stem, count):
        c, (text, names) = self.chance, self.functions(stem, count)
        table = ', '.join(c.sample(names, min(5, len(names))))
        early = '__attribute__((constructor)) static void early_%s(void) { began = %s(%d, 2); }' % (stem, names[-1], c.randrange(99)) if c.random() < 0.7 else ''
        again = 'unsigned again_%s(unsigned x) { return %s(x, 5) + began; }' % (stem, c.choice(names))
        return HEADER.replace('extern "C" {', '') + text + '''
static unsigned began;
%s
static unsigned (*const by_number[])(unsigned, int) = { %s };
unsigned part_%s(unsigned x) { x += began; for (unsigned i = 0; i < 6; i++) x = x * 31 + by_number[(x >> 4) %% (sizeof by_number / sizeof *by_number)](x, 5); return x + %s_twin(x) + %s_other_twin(x); }
%s
''' % (early, table, stem, stem, stem, again)

    def cpp_source(self):
        c, (text, names) = self.chance, self.functions('boat', self.chance.randrange(3, 12))
        kinds = range(c.randrange(2, 6))
        return '#include <functional>\n#include <map>\n#include <memory>\n#include <stdexcept>\n#include <string>\n#include <vector>\n' + HEADER + '}\n' + text + '''
namespace {
unsigned begun = 1;
struct Early { unsigned n; explicit Early(unsigned x) : n(x) { begun = begun * 31 + n; } ~Early() { std::printf("end %%u\\n", n); } };
Early first(%d), second(%d);
struct Boat { virtual ~Boat() { begun += 3; } virtual unsigned weigh(unsigned x) const = 0; virtual unsigned twice(unsigned x) const { return weigh(weigh(x)); } };
%s
template <int N> APART unsigned mix(unsigned x) { if (x %% 97 == N) throw std::runtime_error("ferry " + std::to_string(N)); return mix<N - 1>(x * 3 + N); }
template <> APART unsigned mix<0>(unsigned x) { return x; }
thread_local std::unique_ptr<Early> of_thread;
}
extern "C" unsigned part_boats(unsigned x) {
    std::vector<std::unique_ptr<Boat>> all; %s
    for (auto &b : all) x = x * 31 + b->twice(x);
    for (unsigned i = 0; i < %d; i++) try { x += mix<%d>(x + i); } catch (const std::exception &e) { x ^= static_cast<unsigned>(std::string(e.what()).size() + i); }
    std::map<std::string, std::function<unsigned(unsigned)>> by_name; by_name["a"] = [&](unsigned y) { return %s(y, 4); }; by_name["b"] = [=](unsigned y) { return y ^ x; };
    for (auto &f : by_name) x = x * 31 + f.second(x);
    pthread_t t; pthread_create(&t, nullptr, [](void *n) -> void * { auto &y = *static_cast<unsigned *>(n); of_thread = std::make_unique<Early>(y %% 1000); y += of_thread->n; return nullptr; }, &x); pthread_join(t, nullptr);
    return x + begun;
}
''' % (c.randrange(99), c.randrange(99), '\n'.join('struct Boat%d : Boat { unsigned a = %d; ~Boat%d() override { begun ^= a; } unsigned weigh(unsigned x) const override { %s } };' % (
            i, c.randrange(999), i, c.choice(['return x * a + %d;' % c.randrange(999), 'return %s(x ^ a, 3);' % c.choice(names)])) for i in kinds), ' '.join('all.emplace_back(new Boat%d);' % c.choice(kinds) for _ in range(5)), c.randrange(2, 6), c.randrange(2, 9), names[0])

    def objc_source(self):
        c, (text, names) = self.chance, self.functions('dock', self.chance.randrange(3, 12))
        kinds, out = range(c.randrange(2, 6)), []
        for i in kinds:
            load = '+ (void)load { before = before * 31 + %d; }' % c.randrange(99)
            out.append('''@interface Dock%d : %s @property (nonatomic, copy) unsigned (^block)(unsigned); @property unsigned n; - (unsigned)land:(unsigned)x with:(unsigned)y; @end
@implementation Dock%d
%s %s
- (instancetype)init { if ((self = [super init])) self.n = %d; return self; }
- (unsigned)land:(unsigned)x with:(unsigned)y { @synchronized (self) { self.n += x * y; } return self.n + (self.block ? self.block(x) : %s(x, 3)); }
- (void)dealloc { before++; }
@end''' % (i, 'NSObject' if i == 0 or c.random() < 0.5 else 'Dock%d' % c.randrange(i), i, load if c.random() < 0.6 else '', '+ (void)initialize { if (self == Dock%d.class) before += %d; }' % (i, c.randrange(99)) if c.random() < 0.6 else '', c.randrange(99), c.choice(names)))
            if c.random() < 0.5:
                out.append('@interface Dock%d (More) - (unsigned)more; @end @implementation Dock%d (More) %s - (unsigned)more { return self.n * 3; } @end' % (i, i, load if c.random() < 0.6 else ''))
        some = c.choice(kinds)
        return '#import <Foundation/Foundation.h>\n' + HEADER.replace('extern "C" {', '') + text + '\nstatic unsigned before = 5;\n' + '\n'.join(out) + '''
APART static unsigned once(void) { static dispatch_once_t t; static unsigned n; dispatch_once(&t, ^{ n = before * 3; }); return n; }
unsigned part_docks(unsigned x) { @autoreleasepool {
    for (Class k in @[%s]) { Dock%d *d = [k new]; if (x %% 3 == 0) { unsigned y = x; d.block = ^(unsigned z) { return z * y; }; } x = x * 31 + [d land:x %% 100 with:3]; }
    __block unsigned s = once(); [@[@1, @2, @3] enumerateObjectsUsingBlock:^(NSNumber *n, NSUInteger i, BOOL *stop) { s += n.unsignedIntValue * x; if (i == %d) *stop = YES; }];
    @try { if (x %% 2) [NSException raise:@"Ferry" format:@"%%u", x %% 10]; s++; } @catch (NSException *e) { s ^= (unsigned)e.reason.length; } @finally { s += 7; }
    dispatch_queue_t q = dispatch_queue_create("docks", NULL); for (int i = 0; i < 3; i++) dispatch_sync(q, ^{ s = s * 31 + %s(s, 2); }); dispatch_group_t g = dispatch_group_create(); dispatch_group_async(g, q, ^{ s ^= once(); }); dispatch_group_wait(g, DISPATCH_TIME_FOREVER);
    return s + once(); } }
''' % (', '.join('Dock%d.class' % i for i in kinds if i == some or c.random() < 0.8), some, c.randrange(4), c.choice(names))

    def assembler(self):
        """Functions and data by turns, in one section."""
        c, out, functions = self.chance, [ENTER], []
        for i in range(c.randrange(4, 14)):
            if c.random() < 0.45:
                name, body = 'word_%d' % i, []
                for _ in range(c.randrange(1, 9)):
                    body.append(c.choice(['add w0, w0, #%d' % c.randrange(4000), 'eor w0, w0, w0, lsr #%d' % c.randrange(1, 30), 'mov w9, #%d\n  mul w0, w0, w9' % c.randrange(1, 60000), 'cbz w0, 9f', 'tbnz w0, #3, 9f']))
                tail = ['9: ret', '9: ret\n  nop', '9: add w0, w0, #1\n  ret'][c.randrange(3)]
                if functions and c.random() < 0.3:
                    tail = '9: b _%s' % c.choice(functions)
                if c.random() < 0.2:
                    self.mixed.add('_' + name)
                    tail = '  ldr w9, 8f\n  add w0, w0, w9\n9: ret\n8: .long %d' % c.randrange(1 << 20)
                out.append('.globl _%s\n.p2align %d\n_%s:\n  ENTER\n  %s\n%s' % (name, c.choice([2, 2, 2, 4, 6]), name, '\n  '.join(body), tail))
                functions.append(name)
                self.stage('%s(%d)' % (name, c.randrange(1 << 20)))
                continue
            name, size, some = 'table_%d' % i, c.choice([1, 2, 3, 5, 8, 16, 40]), lambda: c.randrange(1 << 32)
            kind = c.choice(['words', 'usual', 'offsets', 'bytes', 'text', 'zeros', 'floats', 'calls', 'marked', 'jump', 'ending', 'crooked'])
            if kind == 'calls' and not functions:
                kind = 'words'
            words = {'words': [some() for _ in range(size)], 'usual': [c.choice(USUAL) for _ in range(size)], 'offsets': [c.choice([1, -1]) * 4 * c.randrange(4000) & 0xffffffff for _ in range(size)], 'zeros': [0] * size,
                     'floats': [struct.unpack('<I', struct.pack('<f', c.choice([0.5, 1.0, -1.0, 0.25, 3.14159, 100.0, c.random()])))[0] for _ in range(size)],
                     'jump': [c.choice(USUAL) for _ in range(size - 1)] + [0x14000000 | c.randrange(1 << 20, 1 << 25)], 'marked': [c.choice(USUAL) for _ in range(size - 1)] + [0xd65f03c0],
                     'ending': [c.choice(USUAL) for _ in range(size)] + [some() & 0xe1ffffff | c.choice([0, 1, 3]) << 25, 0xd65f03c0]}.get(kind)
            size += 2 * (kind == 'ending')
            if kind in ('words', 'usual') and leaves(words[-1]):
                words[-1] = 0x3f800000
            data = '\n'.join('  .long 0x%08x' % w for w in words or [])
            if kind == 'bytes':
                size = c.randrange(1, 60)
                data, size = '  .byte ' + ', '.join(str(c.randrange(1, 60)) for _ in range(size)), size / 4
            if kind == 'text':
                said = c.choice(['Nimbus', 'All aboard the ferry', 'SHA256 block transform', 'x'])
                data, size = '  .asciz "%s"' % said, (len(said) + 1) / 4
            if kind == 'calls':
                data = '\n'.join('  bl _%s' % c.choice(functions) for _ in range(size))
            if kind == 'crooked':
                # It begins in the middle of a word, and from there on everything looks like a function.
                self.tables.append((name + '_front', 2))
                data = '  .byte %d, %d\n%s\n  .long 0xd65f03c0' % (c.randrange(256), c.choice([0x0b, 0x52, 0x91]), '\n'.join('  .long 0x%08x' % c.choice(USUAL) for _ in range(size)))
                out.append('.globl _%s_front\n.p2align 2\n_%s_front:\n  .byte %d, %d' % (name, name, c.randrange(256), c.randrange(256)))
                size += 1.5
            if kind == 'marked':
                data = '  .data_region jt32\n%s\n  .end_data_region' % data
            out.append('.globl _%s\n.p2align %d\n_%s:\n%s' % (name, c.choice([0, 2]) if kind in ('bytes', 'text') else 0 if kind == 'crooked' else 2, name, data))
            # The numbers in a list of calls depend on where the functions are, and that is not the same in both builds. What they lead to is.
            if kind == 'calls':
                self.lists.append(name)
                self.stage('follow(%s, %d, %d)' % (name, size, c.randrange(1 << 20)))
            else:
                self.tables.append((name, int(size * 4)))
        # Only a forked process calls this one, and ends with it.
        out.append('.globl _word_ends\n.p2align 2\n_word_ends:\n  ENTER\n  brk #1\n  ret')
        # Without this, everything behind one name would be one piece, and nothing could be listed.
        return '\n'.join(out) + '\n.subsections_via_symbols\n'


def run(*command, **more):
    return subprocess.run(command, capture_output=True, text=True, errors='replace', **more)


def must(*command, **more):
    r = run(*command, **more)
    if r.returncode:
        raise RuntimeError('%s\n%s' % (' '.join(command), r.stderr[:2000]))
    return r.stdout.strip()


class Tools:
    """Where Xcode has everything, looked up once."""

    def __init__(self):
        self.sdk, self.clang, self.swiftc = must('xcrun', '--sdk', 'macosx', '--show-sdk-path'), must('xcrun', '-f', 'clang'), must('xcrun', '-f', 'swiftc')
        self.c = [self.clang, '-target', TARGET, '-isysroot', self.sdk, '-w']
        self.swift = [self.swiftc, '-frontend', '-parse-as-library', '-module-name', 'Ferry', '-target', TARGET, '-sdk', self.sdk]
        self.libraries = ['-L' + os.path.join(self.sdk, 'usr', 'lib', 'swift'), '-L' + os.path.join(os.path.dirname(os.path.dirname(self.swiftc)), 'lib', 'swift', 'macosx')]
        self.recorder = os.path.join(tempfile.mkdtemp(prefix='recorder-'), 'recorder.dylib')
        # With all warnings, as nobody sees those of a user.
        must(*self.c[:-1], '-O2', '-dynamiclib', '-Wall', '-Wextra', '-Wno-unused-parameter', '-Werror', RECORDER, '-o', self.recorder, '-framework', 'CoreFoundation')


def build(tools, program, folder, witnessed):
    """Builds `program` in `folder`, with the calls of the compiler in it or as people do."""
    os.makedirs(folder)
    objects = {}
    counted = ['-fsanitize-coverage=func,trace-pc-guard,pc-table', '-DWITNESSED'] if witnessed else []
    for image, files in program.sources.items():
        for name, text in files.items():
            source, made = os.path.join(folder, name), os.path.join(folder, name.split('.')[0] + '.o')
            with open(source, 'w') as f:
                f.write(text)
            objects.setdefault(image, []).append(made)
            level = program.levels[name]
            if name.endswith('.swift'):
                level = '-Onone' if level == '-O0' else '-Osize' if level in ('-Os', '-Oz') else '-O'
                if not witnessed:
                    must(*tools.swift, level, '-c', source, '-o', made)
                    continue
                # Swift only counts together with a sanitizer. So Clang adds the calls to what comes out of its optimizer, and the names stay the same.
                must(*tools.swift, level, '-emit-bc', source, '-o', made + '.bc')
                must(*tools.c, '-O0', *counted, '-c', made + '.bc', '-o', made)
                continue
            must(*tools.c, level, *counted, *(['-std=c++17'] if name.endswith('.cpp') else ['-fobjc-arc'] if name.endswith('.m') else []), '-c', source, '-o', made)
    extra = []
    if witnessed:
        for name, text in [('witness.c', WITNESS), ('saw.S', SAW)]:
            with open(os.path.join(folder, name), 'w') as f:
                f.write(text)
        extra = [os.path.join(folder, 'libWitness.dylib')]
        must(*tools.c, '-O1', '-dynamiclib', os.path.join(folder, 'witness.c'), os.path.join(folder, 'saw.S'), '-o', extra[0], '-install_name', '@executable_path/libWitness.dylib')
    for image in ['libKit.dylib', 'libLate.dylib', 'nimbus']:
        out = os.path.join(folder, image)
        kind = ['-dynamiclib', '-install_name', '@executable_path/' + image] if image.endswith('dylib') else [os.path.join(folder, 'libKit.dylib'), '-framework', 'Foundation', '-lc++', *tools.libraries]
        must(*tools.c, *objects[image], *extra, *kind, *program.links, '-Wl,-map,' + out + '.map', '-o', out)


class Map:
    """The functions in a LinkMap: where each begins, and what it is called with its object file."""

    def __init__(self, path):
        self.at, self.name, self.base, mode, objects, folded = {}, {}, None, '', {}, []
        with open(path, errors='surrogateescape') as f:
            for line in f:
                line = line.rstrip('\n')
                if line.startswith('#'):
                    mode = {'# Object files:': 'objects', '# Sections:': 'sections', '# Symbols:': 'symbols', '# Dead Stripped Symbols:': ''}.get(line, mode)
                elif mode == 'objects':
                    objects[int(line[1:line.index(']')])] = os.path.basename(line[line.index(']') + 2:])
                elif mode == 'sections' and line.endswith('\t__text'):
                    self.text = [int(x, 16) for x in line.split('\t')[:2]]
                elif mode == 'symbols' and line.startswith('0x'):
                    address, size, rest = line.split('\t', 2)
                    address, size, number, name = int(address, 16), int(size, 16), int(rest[1:rest.index(']')]), rest[rest.index(']') + 2:]
                    if name == '__mh_execute_header' or self.base is None:
                        self.base = 0x100000000 if name == '__mh_execute_header' else 0 if self.base is None else self.base
                    if not self.text[0] <= address < self.text[0] + self.text[1]:
                        continue
                    # One that is the same as another has no bytes, and is where that one is. The assembler has a second name for its first function.
                    self.at[objects[number], name] = address
                    if size or address not in self.name:
                        self.name[address] = (objects[number], name)
        self.starts = sorted(self.name)

    def function_at(self, address):
        """The one that `address` is in."""
        low, high = 0, len(self.starts)
        while low + 1 < high:
            middle = (low + high) // 2
            low, high = (middle, high) if self.starts[middle] <= address else (low, middle)
        return self.starts[low]


def start(folder, env):
    """Runs the program in `folder`, and answers how it ends and what it prints."""
    try:
        r = subprocess.run([os.path.join(folder, 'nimbus')], capture_output=True, timeout=SECONDS, env={**os.environ, **env})
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        return 'it hangs', e.stdout or b''


def read_hits(path):
    """What the recorder wrote: the number for trouble, its images, and the hits as pairs of an image and an address in it."""
    with open(path, 'rb') as f:
        data = f.read(64 + 1088 * 4096 + 16 * 1000000)
    magic, hits, _, images, room, _, _, trouble, begun = struct.unpack_from('<8sQQIIQQQQ', data)
    if magic != b'lmhits\0\1' or not begun:
        return 'not begun', [], []
    named = []
    for i in range(images):
        base, text, size, functions, alone, length, _ = struct.unpack_from('<QQQIIII', data, 64 + 1088 * i)
        named.append((os.path.basename(data[104 + 1088 * i:][:length].decode()), text, functions, alone))
    out = [struct.unpack_from('<IIQ', data, 64 + 1088 * room + 16 * i) for i in range(hits)]
    return trouble, named, [(named[i][0], named[i][1] + offset) for i, written, offset in out if written]


def in_order(ran):
    """What is wrong with the functions of the crowd: each thread comes to its own one after the other, and to number n of all before its own number n + 1."""
    at = {name: i for i, name in enumerate(ran)}
    for t in range(8):
        for i in range(1, 8):
            for before in ('_own_%d_%d' % (t, i - 1), '_all_%d' % (i - 1)):
                if at[before] > at['_own_%d_%d' % (t, i)]:
                    return '%s is behind _own_%d_%d' % (before, t, i)
    return None


def judge(tools, seed, runs, keep):
    """One program. Answers what was counted, the names that nobody else counts, and what is wrong."""
    program, folder, wrong = Program(random.Random(seed)), tempfile.mkdtemp(prefix='judged-'), []
    count, others = {'programs': 1, 'functions that ran': 0, 'left alone': 0}, set()
    try:
        plain, counted = os.path.join(folder, 'plain'), os.path.join(folder, 'counted')
        try:
            build(tools, program, plain, False)
            build(tools, program, counted, True)
        except RuntimeError as e:
            wrong.append('%d: it does not build: %s' % (seed, e))
            return count, others, wrong
        maps = {image: (Map(os.path.join(plain, image + '.map')), Map(os.path.join(counted, image + '.map'))) for image in program.sources}
        expected, said = start(plain, {}), start(counted, {'WITNESS': os.path.join(folder, 'witness')})
        if expected[0] == 'it hangs' or said != expected:
            wrong.append('%d: it is not the same program twice: %s and %s' % (seed, expected, said))
            return count, others, wrong
        # What the compiler counts, by where it is in the other build.
        ran, countable = [], set()
        with open(os.path.join(folder, 'witness')) as f:
            for line in f:
                what, image, offset = line.split()
                if image not in maps:
                    continue
                mine, theirs = maps[image]
                name = theirs.name[theirs.function_at(theirs.base + int(offset, 16))]
                if name not in mine.at:
                    continue
                place = (image, mine.at[name])
                countable.add(place)
                if what == 'ran' and place not in ran:
                    ran.append(place)
        # Those of the assembler count themselves.
        words = {('nimbus', a): n for (o, n), a in maps['nimbus'][0].at.items() if o == 'words.o' and n.startswith('_word_')}
        countable |= set(words)
        alone = {place for place, name in words.items() if name in program.mixed}
        name_of = lambda place: maps[place[0]][0].name[place[1]][1]
        crowd = {p for p in countable if re.match(r'_(own_\d|all)_\d$', name_of(p))}
        # What runs at the same time has no order. The crowd has to be where the others are, and a task of Swift can go on beside the thread that has started it.
        aside, beside = {p for p in countable if name_of(p).startswith('_aside_')}, set()
        for i, p in enumerate(ran):
            if name_of(p) == '_swift_async':
                beside = {q for q in ran[i + 1:] if maps[q[0]][0].name[q[1]][0] == 'ferry.o'}
        order = lambda places: ['...' if p in crowd else name_of(p) for p in places if p not in beside and p not in aside]
        # The end of such a task may not come before that of the program. What none of the runs has is missing all the same.
        never = set(beside)
        for n in range(runs):
            hits = os.path.join(folder, 'hits-%d' % n)
            got = start(plain, {'DYLD_INSERT_LIBRARIES': tools.recorder, 'LITTMANN_HITS': hits, 'LITTMANN_APP': plain if n % 2 else '.'})
            if got != expected:
                wrong.append('%d: with the recorder it is another program: %s and not %s' % (seed, got, expected))
                break
            trouble, images, recorded = read_hits(hits)
            if trouble:
                wrong.append('%d: the recorder has trouble: %s' % (seed, trouble))
                break
            strange = [p for p in recorded if p[1] not in maps[p[0]][0].name]
            if strange:
                wrong.append('%d: nothing begins at %s' % (seed, strange[:5]))
                break
            if len(set(recorded)) != len(recorded):
                wrong.append('%d: it has a function twice' % seed)
            others |= {name_of(p) for p in recorded if p not in countable}
            mine = [p for p in recorded if p in countable and p not in alone]
            due = [p for p in ran if p not in alone]
            never -= set(mine)
            for title, left, right in [('missing', due, beside | set(mine)), ('never ran', mine, set(due))]:
                rest = [name_of(p) for p in left if p not in right]
                if rest:
                    wrong.append('%d: %s: %s' % (seed, title, ' '.join(rest[:8])))
            if not wrong and order(mine) != order(due):
                i, one, other = next((i, *both) for i, both in enumerate(zip(order(mine), order(due))) if both[0] != both[1])
                wrong.append('%d: number %d is %s, and has to be %s' % (seed, i, one, other))
            if not wrong and any(p in crowd for p in due) and in_order([name_of(p) for p in mine if p in crowd]):
                wrong.append('%d: %s' % (seed, in_order([name_of(p) for p in mine if p in crowd])))
            if wrong:
                break
            count['functions that ran'], count['left alone'] = len(mine), sum(i[3] for i in images)
        if never and not wrong:
            wrong.append('%d: missing in each run: %s' % (seed, ' '.join(name_of(p) for p in list(never)[:8])))
        return count, others, wrong
    finally:
        if wrong and keep:
            shutil.copytree(folder, os.path.join(keep, str(seed)), dirs_exist_ok=True)
        shutil.rmtree(folder, ignore_errors=True)


def main():
    def option(name, usual):
        return sys.argv.pop(sys.argv.index(name) + 1) if name in sys.argv[:-1] else usual
    keep, runs = option('--keep', ''), int(option('--runs', '3'))
    numbers = [int(a) for a in sys.argv[1:] if a.isdigit()]
    if len(numbers) != 2 or not numbers[1]:
        sys.exit(__doc__)
    tools, total, others, wrong = Tools(), {}, set(), 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for count, names, bad in pool.map(lambda seed: judge(tools, seed, runs, keep), range(numbers[0], numbers[0] + numbers[1])):
            for k, n in count.items():
                total[k] = total.get(k, 0) + n
            others, wrong = others | names, wrong + bool(bad)
            for line in bad:
                print(line[:1500], flush=True)
    shutil.rmtree(os.path.dirname(tools.recorder), ignore_errors=True)
    print(', '.join('%d %s' % (n, k) for k, n in total.items()) + ', %d names that nobody else counts, %d programs with a mistake' % (len(others), wrong))
    if '--all' in sys.argv:
        print('\n'.join(sorted(others)))
    sys.exit(1 if wrong else 0)


if __name__ == '__main__':
    main()
