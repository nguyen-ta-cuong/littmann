// A part of Littmann, littmann.dev. It writes down which functions of an app run, in the order in which each of them runs for the first time.
//
// record.blood compiles this on the Mac of the user, and the simulator loads it into the app before any code of the app runs. So nothing of it is in what
// people build or ship.
//
//   LITTMANN_HITS  the file that it writes, in the layout that core/parsers/hits.blood describes. There must be none yet
//   LITTMANN_APP   the folder of the app. Only binaries in there are watched. "." is the one that the program itself is in, since nobody knows where a
//                  simulator puts an app
//
// Each binary says where its functions begin (LC_FUNCTION_STARTS). Before the first line of it runs, each of these places gets a breakpoint. Whoever comes to
// one stops, and a thread of the recorder hears of it. That one notes the function, puts the instruction back, and lets the other one go on. So a function
// stops one thread, once, and costs nothing after that.
//
// An app has to do the same with the recorder in it and without. That is what most of this file is about:
//
// - Tables lie among the functions and are listed with them. A breakpoint in one would be a wrong number, so `is_code` looks at every word first.
// - Instructions are written through a second view of the same memory (`open_view`). So code never loses its right to run while other threads are in it.
// - Code that the app maps once more somewhere else, as for trampolines, gets its instructions back before that (`map_again`). When it copies them itself, nobody
//   can help it, and the file says that there was trouble.
// - A crash reporter wants to hear of breakpoints too. It believes that it does (`set_for_task` and what follows), and it is asked about each one that is not
//   from here (`ask`). So a crash stays a crash.
// - The threads of the recorder take no signals and are in no list of threads. Some reporters stop all other threads for a moment. With the recorder among
//   them, the next breakpoint would wait for ever.
// - A process that the app forks gets its instructions back (`in_child`), because the app can end before it, and then nobody would hear of its breakpoints.
#include <CoreFoundation/CoreFoundation.h>
#include <dispatch/dispatch.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <libkern/OSCacheControl.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <mach-o/ldsyms.h>
#include <mach-o/loader.h>
#include <mach/mach.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

enum { IMAGES = 4096, HITS = 4000000 };

typedef struct { char magic[8]; _Atomic uint64_t hits; uint64_t room; _Atomic uint32_t images; uint32_t image_room; _Atomic uint64_t launched, active, trouble, begun; } Head;
typedef struct { uint64_t base, text, bytes; uint32_t functions, left_alone, path_bytes, zero; char path[1048]; } Image;
typedef struct { uint32_t image; _Atomic uint32_t written; uint64_t offset; } Hit;
_Static_assert(sizeof(Head) == 64 && sizeof(Image) == 1088 && sizeof(Hit) == 16, "this is the layout that core/parsers/hits.blood reads");

// It is that long from the beginning, and takes no room on the disk where nothing is written.
static struct { Head head; Image images[IMAGES]; Hit hits[HITS]; } *file;

// The first thing that went wrong. What was recorded is not to be trusted then, and whoever reads the file sees it.
static void trouble(kern_return_t e)
{
    uint64_t none = 0;
    if (e) atomic_compare_exchange_strong(&file->head.trouble, &none, (uint32_t)e);
}

// `brk #0x4c4d`. Compilers have numbers of their own for traps, and this is none of them.
static const uint32_t BREAKPOINT = 0xd4200000 | 0x4c4d << 5;

static bool is_breakpoint(uint32_t word) { return (word & 0xffe0001f) == 0xd4200000; }

// The code of an image: where it is, and how far from there the view is that can be written. It has no `bytes` when the image was let go or when nothing in it is
// watched. `behind` has a word for each word of the code: the instruction that a breakpoint stands for, or one of these numbers, none of which is an instruction.
enum { NOTHING, HAS_RUN, BEGINS, IS_DATA };
typedef struct { uint64_t from; _Atomic uint64_t bytes; intptr_t view; uint32_t *behind; } Code;
static Code codes[IMAGES];
static _Atomic uint32_t known;
static bool watching;

// What is code.

typedef struct { const uint32_t *words; const uint32_t *behind; uint64_t count, address; const struct segment_command_64 *segment; } Text;

// The four bits that say what kind of instruction a word is. Nothing has these three.
static bool can_be_instruction(uint32_t word)
{
    uint32_t kind = word >> 25 & 15;
    return kind != 0 && kind != 1 && kind != 3;
}

// Whether nothing behind this instruction runs without being called or jumped to: `ret`, `b`, `bl`, `br`, `blr`, their forms with a signature, and `brk`. A
// function can end with a call when what it calls never comes back.
static bool can_be_last(uint32_t word)
{
    return (word & 0xfffffc1f) == 0xd65f0000 || word == 0xd65f0bff || word == 0xd65f0fff || (word & 0x7c000000) == 0x14000000 || (word & 0xfffffc1f) == 0xd61f0000
        || (word & 0xfffffc1f) == 0xd63f0000 || (word & 0xfefff800) == 0xd61f0800 || is_breakpoint(word);
}

// How many words from here an instruction jumps, if it says so itself: `b` and `bl`, `b.eq` and `cbz` with their kin, `tbz` and `tbnz`.
static bool jumps(uint32_t word, int64_t *by)
{
    if ((word & 0x7c000000) == 0x14000000) *by = (int32_t)(word << 6) >> 6;
    else if ((word & 0xff000000) == 0x54000000 || (word & 0x7e000000) == 0x34000000) *by = (int32_t)(word << 8) >> 13;
    else if ((word & 0x7e000000) == 0x36000000) *by = (int32_t)(word << 13) >> 18;
    else return false;
    return true;
}

// Whether there is code at `address` in another section, such as that of the stubs.
static bool is_other_code(const Text *t, uint64_t address)
{
    const struct section_64 *s = (const void *)(t->segment + 1);
    for (uint32_t i = 0; i < t->segment->nsects; i++) {
        if (address - s[i].addr < s[i].size && s[i].addr != t->address) return s[i].flags & (S_ATTR_PURE_INSTRUCTIONS | S_ATTR_SOME_INSTRUCTIONS);
    }
    return false;
}

// Whether the words from `from` to `end` are a function. Each has to be an instruction, and the last one has to leave. Each jump has to lead into the function,
// to a place where another one begins, or into the stubs. What compilers make is always like that, in 600,000 functions of public apps, libraries and programs,
// and a table is not. Assembler can jump into the middle of its neighbor. Such a function is left alone, which costs a line in an order file and harms nothing.
static bool is_code(const Text *t, uint64_t from, uint64_t end)
{
    const uint32_t *w = t->words;
    // A function that calls something before it has saved where it came from never gets back. A list of calls is a table: Mono finds its methods that way.
    if ((w[from] & 0xfc000000) == 0x94000000) return false;
    // The linker fills the gap to the next one.
    while (end > from + 1 && (w[end - 1] == 0xd503201f || !w[end - 1])) end--;
    if (end <= from || !can_be_last(w[end - 1])) return false;
    for (uint64_t i = from; i < end; i++) {
        int64_t by;
        if (!can_be_instruction(w[i])) return false;
        if (!jumps(w[i], &by)) continue;
        uint64_t to = i + (uint64_t)by;
        if (to >= from && to < end) continue;
        if (to < t->count ? t->behind[to] == NOTHING : !is_other_code(t, t->address + 4 * to)) return false;
    }
    return true;
}

// What runs.

// SDKs that want to hear of ports, memory or threads change where the imports of every library lead (fishhook). What is behind them then is code of the app, which
// could stop here in turn, and nobody would come. So the thread that all others wait for calls the system by these, which nobody finds.
#define DIRECTLY(name) static __typeof__(name) *volatile direct_##name = name;
DIRECTLY(mach_msg)
DIRECTLY(mach_port_deallocate)
DIRECTLY(sys_dcache_flush)
DIRECTLY(sys_icache_invalidate)

// Only one thread calls this. An entry is complete before it counts, since the app can end at any moment.
static void note(uint32_t image, uint64_t offset)
{
    uint64_t i = atomic_load(&file->head.hits);
    if (i < HITS) {
        file->hits[i].image = image;
        file->hits[i].offset = offset;
        atomic_store(&file->hits[i].written, 1);
    }
    atomic_store(&file->head.hits, i + 1);
}

// Opens a second view of the pages from `at` on, `view` bytes from there, that can be written. So code never loses its right to run.
static kern_return_t open_view(vm_address_t at, vm_size_t size, intptr_t *view)
{
    vm_address_t other = 0;
    vm_prot_t now, most;
    kern_return_t e = vm_remap(mach_task_self(), &other, size, 0, VM_FLAGS_ANYWHERE, mach_task_self(), at, false, &now, &most, VM_INHERIT_NONE);
    *view = (intptr_t)other - (intptr_t)at;
    return e ? e : vm_protect(mach_task_self(), other, size, false, VM_PROT_READ | VM_PROT_WRITE);
}

// Puts an instruction back at `at`, `view` bytes from where it can be written, and answers whether it is there.
static bool put_back(uint64_t at, intptr_t view, uint32_t instruction)
{
    uint32_t *word = (uint32_t *)(at + (uint64_t)view);
    *word = instruction;
    direct_sys_dcache_flush(word, 4);
    direct_sys_icache_invalidate((void *)at, 4);
    return *(volatile uint32_t *)at == instruction;
}

// A place that has a breakpoint or had one: in which image, how far from the beginning of its code, and the instruction that belongs there.
typedef struct { uint32_t image; uint64_t offset; uint32_t instruction; bool has_run; } Place;

static bool find_place(uint64_t at, Place *p)
{
    for (uint32_t i = atomic_load(&known); i-- > 0;) {
        uint64_t offset = at - codes[i].from;
        if (offset >= atomic_load(&codes[i].bytes)) continue;
        uint32_t behind = codes[i].behind[offset / 4];
        *p = (Place){ i, offset, behind == HAS_RUN ? *(uint32_t *)(at + (uint64_t)codes[i].view) : behind, behind == HAS_RUN };
        return p->has_run || behind > IS_DATA;
    }
    return false;
}

static uint32_t word_at(task_t task, uint64_t at)
{
    uint32_t word = 0;
    vm_size_t bytes;
    vm_read_overwrite(task, at, 4, (vm_address_t)&word, &bytes);
    return word;
}

// A thread of the app has stopped at `at`. Answers whether it can go on there: the breakpoint was from here, and the instruction is back.
static bool can_go_on(uint64_t at)
{
    Place p;
    if (!find_place(at, &p)) {
        // An app that hooks its functions keeps a copy of their first instructions, and nobody knows what was behind a breakpoint there.
        if (word_at(mach_task_self(), at) == BREAKPOINT) trouble(KERN_INVALID_ADDRESS);
        return false;
    }
    if (!p.has_run) note(p.image, p.offset);
    codes[p.image].behind[p.offset / 4] = HAS_RUN;
    // Two threads can come here at the same time, and then the first one has put it back. If a breakpoint is there now, the app has it there itself.
    uint32_t now = *(volatile uint32_t *)at;
    if (now != BREAKPOINT) return !is_breakpoint(now);
    if (put_back(at, codes[p.image].view, p.instruction)) return true;
    // An app that writes into its own code has made the page its own, and the view leads to what it was before.
    intptr_t view;
    kern_return_t e = open_view(trunc_page(at), vm_page_size, &view);
    trouble(e);
    bool is_back = !e && put_back(at, view, p.instruction);
    vm_deallocate(mach_task_self(), trunc_page(at) + (uint64_t)view, vm_page_size);
    return is_back;
}

// The same for a process that has come from the app and could not get its instructions back by itself (`in_child`), as with `vfork`. Its addresses are the same
// and its memory is another, and what runs there is nothing of the app.
static bool can_go_on_there(task_t task, uint64_t at)
{
    Place p;
    vm_address_t page = trunc_page(at);
    uint32_t now = word_at(task, at);
    if (!find_place(at, &p) || !now) return false;
    if (now != BREAKPOINT) return !is_breakpoint(now);
    if (vm_protect(task, page, vm_page_size, false, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY)) return false;
    kern_return_t e = vm_write(task, at, (vm_offset_t)&p.instruction, 4);
    vm_machine_attribute_val_t flush = MATTR_VAL_CACHE_FLUSH;
    vm_machine_attribute(task, page, vm_page_size, MATTR_CACHE, &flush);
    kern_return_t back = vm_protect(task, page, vm_page_size, false, VM_PROT_READ | VM_PROT_EXECUTE);
    return !e && !back;
}

// Messages of the kernel about a thread that has stopped, as <mach/mach_exc.defs> has them, and the answer to one.
#pragma pack(push, 4)
typedef struct {
    mach_msg_header_t head; mach_msg_body_t body; mach_msg_port_descriptor_t thread, task;
    NDR_record_t ndr; exception_type_t type; mach_msg_type_number_t count; int64_t codes[2];
} Stop;
typedef struct { mach_msg_header_t head; NDR_record_t ndr; kern_return_t result; } Answer;
typedef struct { mach_msg_header_t head; Stop stop; } Errand;
#pragma pack(pop)

static mach_port_t stops, errands;

// The threads of the recorder: the one that hears of breakpoints, and those that ask crash reporters. A reporter can trap in turn while it writes its report, and
// then it is asked about that as well. KSCrash has a second reporter for this.
enum { THREADS = 5 };
static mach_port_t mine[THREADS];

// The ports that the app has set for breakpoints: that of a thread, and first the one of all threads, which has no thread.
typedef struct { mach_port_t thread, port; exception_behavior_t behavior; thread_state_flavor_t flavor; } Reporter;
enum { REPORTERS = 4096 };
static Reporter reporters[REPORTERS];
static pthread_mutex_t door = PTHREAD_MUTEX_INITIALIZER;

static Reporter reporter_of(mach_port_t thread)
{
    Reporter found = { .thread = thread };
    pthread_mutex_lock(&door);
    for (int i = 0; i < REPORTERS; i++) if (reporters[i].thread == thread) { found = reporters[i]; break; }
    pthread_mutex_unlock(&door);
    return found;
}

// Lets the thread of `stop` go on, or leaves it to whoever comes next: a handler for signals, or the system, which ends the app.
static void answer(const Stop *stop, kern_return_t result)
{
    mach_msg_bits_t bits = MACH_MSGH_BITS(MACH_MSGH_BITS_REMOTE(stop->head.msgh_bits), 0);
    Answer a = { { bits, sizeof a, stop->head.msgh_remote_port, MACH_PORT_NULL, MACH_PORT_NULL, stop->head.msgh_id + 100 }, stop->ndr, result };
    direct_mach_msg(&a.head, MACH_SEND_MSG, sizeof a, 0, MACH_PORT_NULL, MACH_MSG_TIMEOUT_NONE, MACH_PORT_NULL);
    // Each message comes with a right to both.
    direct_mach_port_deallocate(mach_task_self(), stop->thread.name);
    direct_mach_port_deallocate(mach_task_self(), stop->task.name);
}

// What the other threads of the recorder are there for: to ask what a reporter says to a breakpoint, or to give Dispatch something to do.
enum { ASK, STIR };

static void *serve(void *unused)
{
    pthread_setname_np("littmann recorder");
    // The thread that people wait for waits for this one.
    pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
    for (bool is_quiet = true;;) {
        struct { Stop stop; mach_msg_max_trailer_t trailer; } m;
        Errand errand = { .head = { MACH_MSGH_BITS(MACH_MSG_TYPE_MAKE_SEND, 0), sizeof errand, errands, MACH_PORT_NULL, MACH_PORT_NULL, STIR } };
        kern_return_t e = direct_mach_msg(&m.stop.head, MACH_RCV_MSG | (is_quiet ? 0 : MACH_RCV_TIMEOUT), 0, sizeof m, stops, 100, MACH_PORT_NULL);
        if (e == MACH_RCV_INVALID_NAME || e == MACH_RCV_PORT_DIED) { trouble(e); return NULL; }
        if (e == MACH_RCV_TIMED_OUT) {
            // When threads for the background stop and go on by the dozen, macOS can forget that more of such work is there, and an app that waits for it would wait
            // for ever. Whatever else is asked of Dispatch reminds the system. So that happens once, as soon as nothing has stopped for a moment.
            direct_mach_msg(&errand.head, MACH_SEND_MSG | MACH_SEND_TIMEOUT, sizeof errand, 0, MACH_PORT_NULL, 0, MACH_PORT_NULL);
            is_quiet = true;
        }
        if (e) continue;
        is_quiet = false;
        uint64_t at = (uint64_t)m.stop.codes[1];
        if (m.stop.task.name == mach_task_self() ? can_go_on(at) : can_go_on_there(m.stop.task.name, at)) { answer(&m.stop, KERN_SUCCESS); continue; }
        // A reporter can take its time, and it runs code of the app for that, which may stop here in turn. So another thread waits for it.
        errand.head.msgh_id = ASK;
        errand.stop = m.stop;
        if (direct_mach_msg(&errand.head, MACH_SEND_MSG | MACH_SEND_TIMEOUT, sizeof errand, 0, MACH_PORT_NULL, 0, MACH_PORT_NULL)) answer(&m.stop, KERN_FAILURE);
    }
}

static char *put(char *to, const void *what, size_t bytes) { return (char *)memcpy(to, what, bytes) + bytes; }

// Asks a crash reporter of the app about a breakpoint that is not from here, as the kernel would: with the thread or with its registers or with both, and with
// numbers of 64 or of 32 bits.
static kern_return_t ask(Reporter r, const Stop *stop, mach_port_t back)
{
    int form = r.behavior & ~MACH_EXCEPTION_MASK;
    bool wide = r.behavior & MACH_EXCEPTION_CODES, with_thread = form != EXCEPTION_STATE, with_state = form != EXCEPTION_DEFAULT;
    if (!MACH_PORT_VALID(r.port) || form < EXCEPTION_DEFAULT || form > EXCEPTION_STATE_IDENTITY) return KERN_FAILURE;
    struct { mach_msg_header_t head; char rest[4 * THREAD_STATE_MAX + 256]; } m = {0};
    char *at = m.rest;
    if (with_thread) {
        mach_msg_body_t body = { 2 };
        mach_msg_port_descriptor_t both[2] = { stop->thread, stop->task };
        both[0].disposition = both[1].disposition = MACH_MSG_TYPE_COPY_SEND;
        at = put(put(at, &body, sizeof body), both, sizeof both);
    }
    at = put(put(put(at, &NDR_record, sizeof NDR_record), &stop->type, 4), &stop->count, 4);
    int32_t narrow[2] = { (int32_t)stop->codes[0], (int32_t)stop->codes[1] };
    at = wide ? put(at, stop->codes, sizeof stop->codes) : put(at, narrow, sizeof narrow);
    if (with_state) {
        natural_t state[THREAD_STATE_MAX];
        mach_msg_type_number_t count = THREAD_STATE_MAX;
        if (thread_get_state(stop->thread.name, r.flavor, state, &count)) return KERN_FAILURE;
        at = put(put(put(at, &r.flavor, 4), &count, 4), state, 4 * count);
    }
    int id = 2400 + form + (wide ? 4 : 0);
    mach_msg_bits_t bits = MACH_MSGH_BITS(MACH_MSG_TYPE_COPY_SEND, MACH_MSG_TYPE_MAKE_SEND_ONCE) | (with_thread ? MACH_MSGH_BITS_COMPLEX : 0);
    mach_msg_size_t bytes = (mach_msg_size_t)(at - (char *)&m);
    m.head = (mach_msg_header_t){ bits, bytes, r.port, back, MACH_PORT_NULL, id };
    if (mach_msg(&m.head, MACH_SEND_MSG | MACH_RCV_MSG, bytes, sizeof m, back, MACH_MSG_TIMEOUT_NONE, MACH_PORT_NULL)) return KERN_FAILURE;
    // When the reporter goes away without an answer, the kernel sends something else.
    if (m.head.msgh_id != id + 100) return KERN_FAILURE;
    struct { kern_return_t result; thread_state_flavor_t flavor; mach_msg_type_number_t count; } said;
    memcpy(&said, m.rest + sizeof NDR_record, sizeof said);
    if (said.result || !with_state || said.count > THREAD_STATE_MAX) return said.result;
    return thread_set_state(stop->thread.name, said.flavor, (thread_state_t)(m.rest + sizeof NDR_record + sizeof said), said.count);
}

static void nothing(void *unused) {}

// Whether anybody has used Dispatch in this process. A process that is forked before that may use it too, so the recorder must not be the first.
bool _dispatch_is_multithreaded(void);

static void *run_errands(void *unused)
{
    pthread_setname_np("littmann errands");
    mach_port_t back = MACH_PORT_NULL;
    trouble(mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &back));
    for (;;) {
        struct { Errand errand; mach_msg_max_trailer_t trailer; } m;
        kern_return_t e = mach_msg(&m.errand.head, MACH_RCV_MSG, 0, sizeof m, errands, MACH_MSG_TIMEOUT_NONE, MACH_PORT_NULL);
        if (e == MACH_RCV_INVALID_NAME || e == MACH_RCV_PORT_DIED) return NULL;
        if (!e && m.errand.head.msgh_id == STIR && _dispatch_is_multithreaded()) dispatch_async_f(dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0), NULL, nothing);
        if (e || m.errand.head.msgh_id == STIR) continue;
        const Stop *stop = &m.errand.stop;
        // First the port of the thread and then that of all, as the kernel does it.
        kern_return_t result = ask(reporter_of(stop->thread.name), stop, back);
        answer(stop, result ? ask(reporter_of(MACH_PORT_NULL), stop, back) : result);
    }
}

// What a crash reporter calls. The kernel has one port for breakpoints, and that stays ours.

static bool wants_breakpoints(exception_mask_t mask) { return watching && (mask & EXC_MASK_BREAKPOINT); }

// Takes or gives back rights to send to a port. An app can wait until nobody has one anymore, so none may be left over here.
static void hold(mach_port_t port, int by) { if (MACH_PORT_VALID(port)) mach_port_mod_refs(mach_task_self(), port, MACH_PORT_RIGHT_SEND, by); }

static bool has_ended(mach_port_t thread)
{
    mach_port_type_t type;
    return mach_port_type(mach_task_self(), thread, &type) || (type & MACH_PORT_TYPE_DEAD_NAME);
}

// Keeps `now` for its thread, and answers what was there. The right to that port goes to the caller.
static Reporter exchange(Reporter now)
{
    Reporter before = { .thread = now.thread }, *at = NULL;
    pthread_mutex_lock(&door);
    for (int i = 0; i < REPORTERS && !at; i++) if (reporters[i].thread == now.thread) at = &reporters[i];
    if (at) before = *at;
    // The first place is that of all threads, and never free. When all are taken, one of a thread that has ended is.
    for (int i = 1; i < REPORTERS && !at; i++) if (!reporters[i].thread) at = &reporters[i];
    for (int i = 1; i < REPORTERS && !at; i++) if (has_ended(reporters[i].thread)) {
        at = &reporters[i];
        mach_port_deallocate(mach_task_self(), at->thread);
        hold(at->port, -1);
        at->thread = MACH_PORT_NULL;
    }
    if (at) {
        hold(now.port, 1);
        // As long as somebody has a right to it, the kernel gives its name to no other thread.
        if (now.thread != at->thread) hold(now.thread, 1);
        *at = now;
    }
    pthread_mutex_unlock(&door);
    return before;
}

// Adds `r` to the lists of ports that the app gets, the way the kernel makes them: rows that only differ in their mask are one, and the first exception of each
// says where it stands. The app gets a right to the port of each row. `is_given` says that it can have the one that came with `r`.
static void list(Reporter r, bool is_given, exception_mask_array_t masks, mach_msg_type_number_t *count, exception_handler_array_t ports,
    exception_behavior_array_t behaviors, exception_flavor_array_t flavors)
{
    mach_msg_type_number_t i = 0;
    exception_mask_t mask = EXC_MASK_BREAKPOINT;
    while (i < *count && !(ports[i] == r.port && behaviors[i] == r.behavior && flavors[i] == r.flavor)) i++;
    bool is_new = i == *count;
    if (is_new != is_given) hold(r.port, is_new ? 1 : -1);
    if (is_new) ++*count; else mask |= masks[i];
    for (; i > 0 && (masks[i - 1] & -masks[i - 1]) > (mask & -mask); i--) {
        masks[i] = masks[i - 1];
        ports[i] = ports[i - 1];
        behaviors[i] = behaviors[i - 1];
        flavors[i] = flavors[i - 1];
    }
    masks[i] = mask;
    ports[i] = r.port;
    behaviors[i] = r.behavior;
    flavors[i] = r.flavor;
}

static kern_return_t set_for_task(task_t task, exception_mask_t mask, mach_port_t port, exception_behavior_t behavior, thread_state_flavor_t flavor)
{
    if (task != mach_task_self() || !wants_breakpoints(mask)) return task_set_exception_ports(task, mask, port, behavior, flavor);
    kern_return_t e = task_set_exception_ports(task, mask & ~EXC_MASK_BREAKPOINT, port, behavior, flavor);
    if (!e) hold(exchange((Reporter){ MACH_PORT_NULL, port, behavior, flavor }).port, -1);
    return e;
}

static kern_return_t set_for_thread(thread_act_t thread, exception_mask_t mask, mach_port_t port, exception_behavior_t behavior, thread_state_flavor_t flavor)
{
    if (!wants_breakpoints(mask)) return thread_set_exception_ports(thread, mask, port, behavior, flavor);
    kern_return_t e = thread_set_exception_ports(thread, mask & ~EXC_MASK_BREAKPOINT, port, behavior, flavor);
    if (!e) hold(exchange((Reporter){ thread, port, behavior, flavor }).port, -1);
    return e;
}

static kern_return_t swap_for_task(task_t task, exception_mask_t mask, mach_port_t port, exception_behavior_t behavior, thread_state_flavor_t flavor,
    exception_mask_array_t masks, mach_msg_type_number_t *count, exception_handler_array_t ports, exception_behavior_array_t behaviors, exception_flavor_array_t flavors)
{
    if (task != mach_task_self() || !wants_breakpoints(mask)) return task_swap_exception_ports(task, mask, port, behavior, flavor, masks, count, ports, behaviors, flavors);
    kern_return_t e = task_swap_exception_ports(task, mask & ~EXC_MASK_BREAKPOINT, port, behavior, flavor, masks, count, ports, behaviors, flavors);
    if (!e) list(exchange((Reporter){ MACH_PORT_NULL, port, behavior, flavor }), true, masks, count, ports, behaviors, flavors);
    return e;
}

static kern_return_t swap_for_thread(thread_act_t thread, exception_mask_t mask, mach_port_t port, exception_behavior_t behavior, thread_state_flavor_t flavor,
    exception_mask_array_t masks, mach_msg_type_number_t *count, exception_handler_array_t ports, exception_behavior_array_t behaviors, exception_flavor_array_t flavors)
{
    if (!wants_breakpoints(mask)) return thread_swap_exception_ports(thread, mask, port, behavior, flavor, masks, count, ports, behaviors, flavors);
    kern_return_t e = thread_swap_exception_ports(thread, mask & ~EXC_MASK_BREAKPOINT, port, behavior, flavor, masks, count, ports, behaviors, flavors);
    if (!e) list(exchange((Reporter){ thread, port, behavior, flavor }), true, masks, count, ports, behaviors, flavors);
    return e;
}

static kern_return_t get_for_task(task_t task, exception_mask_t mask, exception_mask_array_t masks, mach_msg_type_number_t *count, exception_handler_array_t ports,
    exception_behavior_array_t behaviors, exception_flavor_array_t flavors)
{
    if (task != mach_task_self() || !wants_breakpoints(mask)) return task_get_exception_ports(task, mask, masks, count, ports, behaviors, flavors);
    kern_return_t e = task_get_exception_ports(task, mask & ~EXC_MASK_BREAKPOINT, masks, count, ports, behaviors, flavors);
    if (!e) list(reporter_of(MACH_PORT_NULL), false, masks, count, ports, behaviors, flavors);
    return e;
}

static kern_return_t get_for_thread(thread_act_t thread, exception_mask_t mask, exception_mask_array_t masks, mach_msg_type_number_t *count, exception_handler_array_t ports,
    exception_behavior_array_t behaviors, exception_flavor_array_t flavors)
{
    if (!wants_breakpoints(mask)) return thread_get_exception_ports(thread, mask, masks, count, ports, behaviors, flavors);
    kern_return_t e = thread_get_exception_ports(thread, mask & ~EXC_MASK_BREAKPOINT, masks, count, ports, behaviors, flavors);
    Reporter r = reporter_of(thread);
    // Of a thread that never had a port of its own, there is nothing in the list.
    if (!e && (*count || r.behavior)) list(r, false, masks, count, ports, behaviors, flavors);
    return e;
}

// The threads of the app, without those of the recorder.
static kern_return_t threads_of(task_inspect_t task, thread_act_array_t *threads, mach_msg_type_number_t *count)
{
    kern_return_t e = task_threads(task, threads, count);
    if (e || !watching || task != mach_task_self()) return e;
    mach_msg_type_number_t n = 0;
    for (mach_msg_type_number_t i = 0; i < *count; i++) {
        thread_act_t t = (*threads)[i];
        bool is_mine = false;
        for (int k = 0; k < THREADS; k++) is_mine |= t == mine[k];
        if (is_mine) mach_port_deallocate(mach_task_self(), t); else (*threads)[n++] = t;
    }
    *count = n;
    return e;
}

// What would step on a breakpoint without knowing it.

// This makes a thread come back that waits in the system, and one that stands at a breakpoint waits there. It would take that for a crash.
static kern_return_t abort_thread(thread_act_t thread)
{
    Place p;
    arm_thread_state64_t state;
    mach_msg_type_number_t count = ARM_THREAD_STATE64_COUNT;
    bool stands = watching && !thread_get_state(thread, ARM_THREAD_STATE64, (thread_state_t)&state, &count) && find_place(arm_thread_state64_get_pc(state), &p);
    return stands ? KERN_SUCCESS : thread_abort(thread);
}

// An app can map its code once more somewhere else, as libffi does for callbacks. There, nobody would know a breakpoint. So this code gets its instructions back.
static kern_return_t map_again(vm_map_t to, vm_address_t *at, vm_size_t size, vm_address_t mask, int flags, vm_map_t from, vm_address_t source, boolean_t copy,
    vm_prot_t *now, vm_prot_t *most, vm_inherit_t inherit)
{
    for (uint32_t i = 0; watching && from == mach_task_self() && i < atomic_load(&known); i++) {
        const Code *c = &codes[i];
        for (uint64_t offset = source > c->from ? (source - c->from) & ~3ull : 0; offset < atomic_load(&c->bytes) && c->from + offset < source + size; offset += 4) {
            uint32_t behind = c->behind[offset / 4];
            if (behind > IS_DATA && put_back(c->from + offset, c->view, behind)) c->behind[offset / 4] = HAS_RUN;
        }
    }
    return vm_remap(to, at, size, mask, flags, from, source, copy, now, most, inherit);
}

#define IN_PLACE_OF(theirs, ours) __attribute__((used, section("__DATA,__interpose"))) static const struct { const void *with, *what; } for_##theirs = { (const void *)ours, (const void *)theirs };
IN_PLACE_OF(task_set_exception_ports, set_for_task)
IN_PLACE_OF(task_swap_exception_ports, swap_for_task)
IN_PLACE_OF(task_get_exception_ports, get_for_task)
IN_PLACE_OF(thread_set_exception_ports, set_for_thread)
IN_PLACE_OF(thread_swap_exception_ports, swap_for_thread)
IN_PLACE_OF(thread_get_exception_ports, get_for_thread)
IN_PLACE_OF(task_threads, threads_of)
IN_PLACE_OF(thread_abort, abort_thread)
IN_PLACE_OF(vm_remap, map_again)
// The same under the name that the headers of iOS keep to themselves.
kern_return_t mach_vm_remap(vm_map_t, vm_address_t *, vm_size_t, vm_address_t, int, vm_map_t, vm_address_t, boolean_t, vm_prot_t *, vm_prot_t *, vm_inherit_t);
IN_PLACE_OF(mach_vm_remap, map_again)

// What is loaded.

// The folder of the app, with a slash behind it.
static char app[PATH_MAX + 1];

static bool find_app(const char *said)
{
    char own[PATH_MAX];
    uint32_t room = sizeof own;
    if (!strcmp(said, ".")) {
        if (_NSGetExecutablePath(own, &room) || !realpath(own, app)) return false;
        *(strrchr(app, '/') + 1) = 0;
        return true;
    }
    return realpath(said, app) && strlcat(app, "/", sizeof app) < sizeof app;
}

// `/tmp` and `/var` are links into `/private`, and a path can go through either.
static bool is_of_app(const char *path)
{
    char real[PATH_MAX];
    size_t n = strlen(app);
    return !strncmp(path, app, n) || (realpath(path, real) && !strncmp(real, app, n));
}

// The next number of a list in which each byte has seven bits of one, and the eighth says whether more follow.
static uint64_t next(const uint8_t **at, const uint8_t *end)
{
    uint64_t n = 0;
    for (int shift = 0; *at < end && shift < 64; shift += 7) {
        uint8_t byte = *(*at)++;
        n |= (uint64_t)(byte & 0x7f) << shift;
        if (!(byte & 0x80)) break;
    }
    return n;
}

static pthread_mutex_t one_by_one = PTHREAD_MUTEX_INITIALIZER;

// Which image this is. A library that was let go and is loaded again is the same one as before, and what has run of it has run.
static uint32_t index_of(const char *path, const Image *about)
{
    uint32_t n = atomic_load(&known);
    for (uint32_t i = 0; i < n; i++) {
        const Image *m = &file->images[i];
        if (!atomic_load(&codes[i].bytes) && m->bytes == about->bytes && m->text == about->text && m->base == about->base && !strncmp(m->path, path, sizeof m->path - 1)) return i;
    }
    return n;
}

// Puts the breakpoints into the code of an image. `starts` says where functions begin, and `tables` where an assembler has said that there is data.
static void watch_code(const char *path, const struct segment_command_64 *segment, const struct section_64 *section, intptr_t slide, const uint8_t *starts, size_t starts_bytes,
    const struct data_in_code_entry *tables, size_t tables_count)
{
    Image about = { segment->vmaddr, section->addr, section->size, 0, 0, 0, 0, "" };
    uint32_t i = index_of(path, &about);
    if (i == IMAGES) { trouble(KERN_NO_SPACE); return; }
    Code *c = &codes[i];
    uint64_t count = section->size / 4;
    c->from = section->addr + (uint64_t)slide;
    if (!c->behind && !(c->behind = calloc(count + 1, 4))) { trouble(KERN_RESOURCE_SHORTAGE); return; }
    uint32_t *behind = c->behind;
    for (uint64_t w = 0; w < count; w++) if (behind[w] != HAS_RUN) behind[w] = NOTHING;
    uint64_t address = segment->vmaddr;
    for (const uint8_t *end = starts + starts_bytes; starts < end;) {
        uint64_t by = next(&starts, end), offset = (address += by) - section->addr;
        if (!by) break;
        // Something that begins in the middle of a word is no function, and the one before it ends there.
        if (offset / 4 < count && behind[offset / 4] != HAS_RUN) behind[offset / 4] = offset % 4 ? IS_DATA : BEGINS;
    }
    // Some assemblers say where they have put data.
    for (size_t t = 0; t < tables_count; t++) {
        uint64_t from = (segment->vmaddr + tables[t].offset - section->addr) / 4;
        for (uint64_t w = from; w < count && 4 * (w - from) < tables[t].length; w++) if (behind[w] == BEGINS) behind[w] = IS_DATA;
    }
    Text text = { (const uint32_t *)c->from, behind, count, section->addr, segment };
    for (uint64_t w = 0, end; w < count; w = end) {
        for (end = w + 1; end < count && !behind[end]; end++) {}
        if (behind[w] == BEGINS) behind[w] = is_code(&text, w, end) ? text.words[w] : IS_DATA;
        if (behind[w] == IS_DATA) about.left_alone++; else if (behind[w]) about.functions++;
    }
    if (about.functions) {
        // First the memory has to be one of this process alone. Nothing of it runs yet.
        vm_address_t at = trunc_page(c->from);
        vm_size_t size = round_page(c->from + section->size) - at;
        kern_return_t e = vm_protect(mach_task_self(), at, size, false, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY);
        if (!e) e = open_view(at, size, &c->view);
        kern_return_t back = vm_protect(mach_task_self(), at, size, false, VM_PROT_READ | VM_PROT_EXECUTE);
        trouble(e ? e : back);
        if (e || back) about.functions = 0;
    }
    about.path_bytes = (uint32_t)strlcpy(about.path, path, sizeof about.path);
    if (about.path_bytes >= sizeof about.path) about.path_bytes = sizeof about.path - 1;
    file->images[i] = about;
    atomic_store(&c->bytes, about.functions ? section->size : 0);
    if (i == atomic_load(&known)) {
        atomic_store(&known, i + 1);
        atomic_store(&file->head.images, i + 1);
    }
    if (!about.functions) return;
    // From here on, everybody who comes to a breakpoint is expected.
    for (uint64_t w = 0; w < count; w++) if (behind[w] > IS_DATA) ((uint32_t *)(c->from + (uint64_t)c->view))[w] = BREAKPOINT;
    sys_dcache_flush((void *)(c->from + (uint64_t)c->view), section->size);
    sys_icache_invalidate((void *)c->from, section->size);
}

// The system calls this for every image that is there already, and then for each new one before any code of that runs.
static void watch(const struct mach_header *header, intptr_t slide)
{
    Dl_info info;
    // Those of the system come out of one large file, and there are hundreds of them.
    if (!watching || (header->flags & MH_DYLIB_IN_CACHE) || header == (const void *)&_mh_dylib_header) return;
    if (!dladdr(header, &info) || !info.dli_fname || !is_of_app(info.dli_fname)) return;
    const struct segment_command_64 *text = NULL, *links = NULL;
    const struct section_64 *section = NULL;
    const struct linkedit_data_command *starts = NULL, *tables = NULL;
    const char *at = (const char *)header + sizeof(struct mach_header_64);
    for (uint32_t i = 0; i < header->ncmds; i++, at += ((const struct load_command *)at)->cmdsize) {
        const struct load_command *c = (const void *)at;
        if (c->cmd == LC_FUNCTION_STARTS) starts = (const void *)c;
        if (c->cmd == LC_DATA_IN_CODE) tables = (const void *)c;
        if (c->cmd != LC_SEGMENT_64) continue;
        const struct segment_command_64 *s = (const void *)c;
        if (!strncmp(s->segname, SEG_TEXT, 16)) text = s;
        if (!strncmp(s->segname, SEG_LINKEDIT, 16)) links = s;
    }
    for (uint32_t i = 0; text && i < text->nsects; i++) {
        const struct section_64 *s = (const struct section_64 *)(text + 1) + i;
        if (!strncmp(s->sectname, SECT_TEXT, 16)) section = s;
    }
    if (!section || !section->size) return;
    const uint8_t *said = links ? (const uint8_t *)(links->vmaddr + (uint64_t)slide - links->fileoff) : NULL;
    pthread_mutex_lock(&one_by_one);
    watch_code(info.dli_fname, text, section, slide, said && starts ? said + starts->dataoff : NULL, said && starts ? starts->datasize : 0,
        said && tables ? (const void *)(said + tables->dataoff) : NULL, said && tables ? tables->datasize / sizeof(struct data_in_code_entry) : 0);
    pthread_mutex_unlock(&one_by_one);
}

// Another library can come to the same place later.
static void forget(const struct mach_header *header, intptr_t slide)
{
    if (!watching) return;
    pthread_mutex_lock(&one_by_one);
    for (uint32_t i = 0; i < atomic_load(&known); i++) {
        uint64_t bytes = atomic_load(&codes[i].bytes);
        if (!bytes || codes[i].from != file->images[i].text + (uint64_t)slide || file->images[i].base + (uint64_t)slide != (uint64_t)header) continue;
        atomic_store(&codes[i].bytes, 0);
        vm_address_t view = trunc_page(codes[i].from) + (uint64_t)codes[i].view;
        vm_deallocate(mach_task_self(), view, round_page(codes[i].from + bytes) - trunc_page(codes[i].from));
    }
    pthread_mutex_unlock(&one_by_one);
}

static void in_child(void)
{
    if (!watching) return;
    watching = false;
    for (uint32_t i = 0; i < atomic_load(&known); i++) {
        uint64_t bytes = atomic_load(&codes[i].bytes), from = trunc_page(codes[i].from), size = round_page(codes[i].from + bytes) - from;
        if (!bytes || vm_protect(mach_task_self(), from, size, false, VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY)) continue;
        uint32_t *code = (uint32_t *)codes[i].from;
        for (uint64_t w = 0; w < bytes / 4; w++) if (codes[i].behind[w] > IS_DATA && code[w] == BREAKPOINT) code[w] = codes[i].behind[w];
        vm_protect(mach_task_self(), from, size, false, VM_PROT_READ | VM_PROT_EXECUTE);
        sys_icache_invalidate((void *)codes[i].from, bytes);
    }
}

// How far the app is.

static void reach(CFNotificationCenterRef center, void *mark, CFNotificationName name, const void *object, CFDictionaryRef more)
{
    uint64_t none = 0;
    // The first time counts, and a process that was forked has the same file.
    if (watching) atomic_compare_exchange_strong((_Atomic uint64_t *)mark, &none, atomic_load(&file->head.hits) + 1);
}

static kern_return_t start_thread(void *(*body)(void *), mach_port_t *port)
{
    pthread_t t;
    if (pthread_create(&t, NULL, body, NULL)) return KERN_RESOURCE_SHORTAGE;
    *port = pthread_mach_thread_np(t);
    pthread_detach(t);
    return KERN_SUCCESS;
}

static kern_return_t listen_for_stops(void)
{
    vm_map_t self = mach_task_self();
    mach_port_limits_t many = { MACH_PORT_QLIMIT_LARGE };
    kern_return_t e = mach_port_allocate(self, MACH_PORT_RIGHT_RECEIVE, &stops);
    if (!e) e = mach_port_allocate(self, MACH_PORT_RIGHT_RECEIVE, &errands);
    if (!e) e = mach_port_insert_right(self, stops, stops, MACH_MSG_TYPE_MAKE_SEND);
    if (!e) e = mach_port_set_attributes(self, errands, MACH_PORT_LIMITS_INFO, (mach_port_info_t)&many, MACH_PORT_LIMITS_INFO_COUNT);
    // A signal goes to any thread that takes it, and its handler is code of the app.
    sigset_t all, before;
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, &before);
    for (int i = 0; !e && i < THREADS; i++) e = start_thread(i ? run_errands : serve, &mine[i]);
    pthread_sigmask(SIG_SETMASK, &before, NULL);
    if (e) return e;
    // Whoever has started the app may have set a port as well.
    exception_mask_t masks[EXC_TYPES_COUNT];
    mach_msg_type_number_t count = EXC_TYPES_COUNT;
    mach_port_t ports[EXC_TYPES_COUNT];
    exception_behavior_t behaviors[EXC_TYPES_COUNT];
    thread_state_flavor_t flavors[EXC_TYPES_COUNT];
    e = task_swap_exception_ports(self, EXC_MASK_BREAKPOINT, stops, EXCEPTION_DEFAULT | MACH_EXCEPTION_CODES, ARM_THREAD_STATE64, masks, &count, ports, behaviors, flavors);
    if (!e && count) reporters[0] = (Reporter){ MACH_PORT_NULL, ports[0], behaviors[0], flavors[0] };
    return e;
}

__attribute__((constructor)) static void begin(void)
{
    const char *path = getenv("LITTMANN_HITS"), *folder = getenv("LITTMANN_APP");
    if (!path || !folder || !find_app(folder)) return;
    // What the app starts may have the recorder in it as well, and has to leave the file alone.
    int f = open(path, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (f < 0) return;
    void *room = ftruncate(f, sizeof *file) ? MAP_FAILED : mmap(NULL, sizeof *file, PROT_READ | PROT_WRITE, MAP_SHARED, f, 0);
    close(f);
    if (room == MAP_FAILED) return;
    file = room;
    memcpy(file->head.magic, "lmhits\0\1", 8);
    file->head.room = HITS;
    file->head.image_room = IMAGES;
    for (const char **name = (const char *[]){ "LITTMANN_HITS", "LITTMANN_APP", "DYLD_INSERT_LIBRARIES", NULL }; *name; name++) unsetenv(*name);
    kern_return_t e = listen_for_stops();
    trouble(e);
    if (!e) {
        watching = true;
        pthread_atfork(NULL, NULL, in_child);
        CFNotificationCenterRef center = CFNotificationCenterGetLocalCenter();
        CFNotificationCenterAddObserver(center, &file->head.launched, reach, CFSTR("UIApplicationDidFinishLaunchingNotification"), NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        CFNotificationCenterAddObserver(center, &file->head.active, reach, CFSTR("UIApplicationDidBecomeActiveNotification"), NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        _dyld_register_func_for_remove_image(forget);
        _dyld_register_func_for_add_image(watch);
    }
    atomic_store(&file->head.begun, 1);
}
