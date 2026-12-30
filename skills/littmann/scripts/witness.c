// A part of the skill of Littmann, littmann.dev/docs/agents. A scan passes it, since it uses nothing of the app that it is for.
//
// witness STORE RANGES: what the compiler knows about code that is about to go.
//
// STORE is the index that Xcode writes while it builds (Index.noindex/DataStore). RANGES has a line for each piece of code
// that goes: an absolute path, its first and its last line, and an id, with tabs between them. The first line that fits counts. The id "-" is
// for the rest of a file that goes as a whole, such as an announcement in a header: what is said there is no use. prove.py compiles and calls this.
// It prints, with tabs between them:
//
//   seen  ID                     the compiler has read something that goes with ID
//   uses  ID  NAME  PATH  LINE   something that stays, at PATH:LINE, refers to NAME, which goes with ID
//   fills ID  NAME  OTHER        NAME overrides OTHER, or is what the protocol asks for with it, and OTHER stays
//
// witness STORE RANGES meant: what the rest refers to, all of which has to be the same once that code is gone.
//
//   meant PATH  HASH             a number for all that is said in PATH outside of RANGES, once for each way in which it was compiled
//   gives PATH  LINE  NAME  USR  OTHER  TYPE   USR is what TYPE has there for OTHER, which a protocol or the class above it asks for
//   gave  PATH  LINE  NAME  USR  OTHER  TYPE   the same for what stands in RANGES
//   went  PATH  USR                            USR is declared in RANGES
//
// witness STORE RANGES meant PATH: the same for one file, one by one.
//
//   means LINE  NAME  USR        what NAME on that line refers to
//
// The functions of libIndexStore, which is a part of Xcode, have no header there. So they are declared here.
#include <CoreFoundation/CoreFoundation.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef void *Ref;
typedef struct { const char *data; size_t length; } Str;
extern Ref indexstore_store_create(const char *, Ref *);
extern bool indexstore_store_units_apply_f(Ref, unsigned, void *, bool (*)(void *, Str));
extern Ref indexstore_unit_reader_create(Ref, const char *, Ref *);
extern void indexstore_unit_reader_dispose(Ref);
extern bool indexstore_unit_reader_is_system_unit(Ref);
extern bool indexstore_unit_reader_dependencies_apply_f(Ref, void *, bool (*)(void *, Ref));
extern int indexstore_unit_dependency_get_kind(Ref);
extern bool indexstore_unit_dependency_is_system(Ref);
extern Str indexstore_unit_dependency_get_name(Ref);
extern Str indexstore_unit_dependency_get_filepath(Ref);
extern Ref indexstore_record_reader_create(Ref, const char *, Ref *);
extern void indexstore_record_reader_dispose(Ref);
extern bool indexstore_record_reader_occurrences_apply_f(Ref, void *, bool (*)(void *, Ref));
extern Ref indexstore_occurrence_get_symbol(Ref);
extern uint64_t indexstore_occurrence_get_roles(Ref);
extern void indexstore_occurrence_get_line_col(Ref, unsigned *, unsigned *);
extern bool indexstore_occurrence_relations_apply_f(Ref, void *, bool (*)(void *, Ref));
extern Ref indexstore_symbol_relation_get_symbol(Ref);
extern uint64_t indexstore_symbol_relation_get_roles(Ref);
extern Str indexstore_symbol_get_name(Ref);
extern Str indexstore_symbol_get_usr(Ref);
extern int indexstore_symbol_get_kind(Ref);

enum { DECLARATION = 1, DEFINITION = 2, REFERENCE = 4, DYNAMIC = 1 << 6, CHILD_OF = 1 << 9, OVERRIDE_OF = 1 << 11, RECEIVED_BY = 1 << 12, CONTAINED_BY = 1 << 16, RECORD = 2, MODULE = 1 };

// One table for everything: texts by their hash.
typedef struct Entry { struct Entry *next; char *key; const char *value; } Entry;
typedef struct { Entry *slots[1 << 16]; } Table;

static uint64_t hash_of(const char *s, size_t n) { uint64_t h = 1469598103934665603ull; for (size_t i = 0; i < n; i++) h = (h ^ (unsigned char)s[i]) * 1099511628211ull; return h ^ (h >> 32); }

static unsigned slot_of(const char *s, size_t n) { return hash_of(s, n) & 0xffff; }

static Entry *find(Table *t, const char *s, size_t n) {
    for (Entry *e = t->slots[slot_of(s, n)]; e; e = e->next) if (strlen(e->key) == n && !memcmp(e->key, s, n)) return e;
    return NULL;
}

static bool add(Table *t, const char *s, size_t n, const char *value) {
    if (find(t, s, n)) return false;
    Entry *e = malloc(sizeof *e);
    if (!e) abort();
    e->key = strndup(s, n);
    e->value = value;
    unsigned i = slot_of(s, n);
    e->next = t->slots[i];
    t->slots[i] = e;
    return true;
}

typedef struct { char *path; unsigned from, to; char *id; } Range;
static Range *ranges;
static size_t count;

static const char *range_at(const char *path, unsigned line) {
    for (size_t i = 0; i < count; i++) if (line >= ranges[i].from && line <= ranges[i].to && !strcmp(ranges[i].path, path)) return ranges[i].id;
    return NULL;
}

typedef struct { char *name, *path; } Record;
static Record *records;
static size_t many, room;
static Table seen, going, said;
static Ref store;

// `ö` can be one letter or an `o` with two dots, and Xcode and Git do not write the same. Answers `path` with each as one.
static const char *composed(const char *path) {
    static char out[4096];
    bool ascii = true;
    for (const char *c = path; *c; c++) ascii = ascii && !(*c & 0x80);
    if (ascii) return path;
    CFStringRef text = CFStringCreateWithCString(NULL, path, kCFStringEncodingUTF8);
    if (!text) return path;
    CFMutableStringRef one = CFStringCreateMutableCopy(NULL, 0, text);
    CFStringNormalize(one, kCFStringNormalizationFormC);
    bool fits = CFStringGetCString(one, out, sizeof out, kCFStringEncodingUTF8);
    CFRelease(one);
    CFRelease(text);
    return fits ? out : path;
}

// /tmp and /var are links into /private, and tools write either. A header can be at `include/../LGShop.h`.
static const char *plain(const char *path) {
    static char out[4096];
    path = composed(path);
    if (!strncmp(path, "/private/tmp/", 13) || !strncmp(path, "/private/var/", 13)) path += 8;
    if (strlen(path) >= sizeof out || !strstr(path, "/../")) return path;
    strcpy(out, path);
    for (char *at; (at = strstr(out, "/../"));) {
        char *front = at;
        while (front > out && *--front != '/') { }
        if (front == at) break;
        memmove(front, at + 3, strlen(at + 3) + 1);
    }
    return out;
}

static char *copy(Str s) { return strndup(s.data ? s.data : "", s.data ? s.length : 0); }

static bool each_dependency(void *context, Ref d) {
    if (indexstore_unit_dependency_get_kind(d) != RECORD || indexstore_unit_dependency_is_system(d)) return true;
    Str name = indexstore_unit_dependency_get_name(d);
    if (!add(&seen, name.data, name.length, "")) return true;
    if (many == room) { room = room ? 2 * room : 1024; records = realloc(records, room * sizeof *records); if (!records) abort(); }
    char *path = copy(indexstore_unit_dependency_get_filepath(d));
    records[many++] = (Record){ copy(name), strdup(plain(path)) };
    free(path);
    return true;
}

static bool each_unit(void *context, Str name) {
    char *n = copy(name);
    Ref error = NULL, reader = indexstore_unit_reader_create(store, n, &error);
    if (reader) {
        if (!indexstore_unit_reader_is_system_unit(reader)) indexstore_unit_reader_dependencies_apply_f(reader, NULL, each_dependency);
        indexstore_unit_reader_dispose(reader);
    }
    free(n);
    return true;
}

// The first pass: what is declared in the code that goes.
static bool each_declared(void *path, Ref o) {
    if (!(indexstore_occurrence_get_roles(o) & (DECLARATION | DEFINITION))) return true;
    unsigned line, column;
    indexstore_occurrence_get_line_col(o, &line, &column);
    const char *id = range_at(path, line);
    if (!id || !strcmp(id, "-")) return true;
    Str usr = indexstore_symbol_get_usr(indexstore_occurrence_get_symbol(o));
    if (usr.length) add(&going, usr.data, usr.length, id);
    return true;
}

static bool each_receiver(void *known, Ref r) {
    if (indexstore_symbol_relation_get_roles(r) & RECEIVED_BY) *(bool *)known = true;
    return true;
}

// `[row title]` with a `row` of the type `id`: the compiler takes the first declaration of `title` that it has seen, and whoever has one can be meant. Only a
// receiver whose class is known says which one that is. Swift always means the one that it names, also when all that it knows of the receiver is `some Page`.
static bool is_for_anybody(const char *path, Ref o) {
    size_t n = strlen(path);
    if (!(indexstore_occurrence_get_roles(o) & DYNAMIC) || (n > 6 && !strcmp(path + n - 6, ".swift"))) return false;
    bool known = false;
    indexstore_occurrence_relations_apply_f(o, &known, each_receiver);
    return !known;
}

typedef struct { const char *path, *id; Str name; } Place;

static void tell(const char *line) { if (add(&said, line, strlen(line), "")) puts(line); }

static bool each_relation(void *context, Ref r) {
    Place *p = context;
    if (!(indexstore_symbol_relation_get_roles(r) & OVERRIDE_OF)) return true;
    Ref other = indexstore_symbol_relation_get_symbol(r);
    Str usr = indexstore_symbol_get_usr(other), name = indexstore_symbol_get_name(other);
    if (find(&going, usr.data, usr.length)) return true;
    char line[4096];
    snprintf(line, sizeof line, "fills\t%s\t%.*s\t%.*s", p->id, (int)p->name.length, p->name.data, (int)name.length, name.data);
    tell(line);
    return true;
}

// The second one: who refers to that from elsewhere, and what it stands in for.
static bool each_use(void *path, Ref o) {
    Ref symbol = indexstore_occurrence_get_symbol(o);
    Str usr = indexstore_symbol_get_usr(symbol), name = indexstore_symbol_get_name(symbol);
    Entry *e = find(&going, usr.data, usr.length);
    if (!e) return true;
    uint64_t roles = indexstore_occurrence_get_roles(o);
    unsigned at, column;
    indexstore_occurrence_get_line_col(o, &at, &column);
    const char *here = range_at(path, at);
    if ((roles & REFERENCE) && !here && !is_for_anybody(path, o)) {
        char line[4096];
        snprintf(line, sizeof line, "uses\t%s\t%.*s\t%s\t%u", e->value, (int)name.length, name.data, (const char *)path, at);
        tell(line);
    }
    if ((roles & (DECLARATION | DEFINITION)) && here) indexstore_occurrence_relations_apply_f(o, &(Place){ path, e->value, name }, each_relation);
    return true;
}

static size_t behind_digits(Str s, size_t i) {
    while (i < s.length && s.data[i] >= '0' && s.data[i] <= '9') i++;
    return i;
}

static bool says(Str s, size_t i, const char *what) { return i + strlen(what) <= s.length && !memcmp(s.data + i, what, strlen(what)); }

// Compilers tell some things apart by where they stand in their file, and that moves when something above goes. For clang, it is `c:LGShop.m@1204@F@total@a`.
// For Swift, it is the line of a macro at the top of a file, such as `#Preview`: `s:4Case108$s4Case19HomeCardswift_DJEEdfMX14_0_33_...`, where 108 is the
// length of all that comes behind it, and one less when line 10 becomes line 9.
static size_t without_place(Str usr, char *into, size_t room) {
    size_t n = 0;
    bool of_c = says(usr, 0, "c:");
    for (size_t i = 0; i < usr.length && n + 4 < room; i++) {
        size_t k = behind_digits(usr, i);
        if (!of_c && k > i && says(usr, k, "$s")) i = k;
        if (!of_c && says(usr, i, "fMX")) {
            memcpy(into + n, "fMX", 3);
            n += 3;
            i = behind_digits(usr, i + 3);
            if (i < usr.length && usr.data[i] == '_') i = behind_digits(usr, i + 1);
            if (i >= usr.length) break;
        }
        into[n++] = usr.data[i];
        k = behind_digits(usr, i + 1);
        if (of_c && usr.data[i] == '@' && k > i + 1 && k < usr.length && usr.data[k] == '@') i = k - 1;
    }
    into[n] = 0;
    return n;
}

typedef struct { const char *path; uint64_t sum; bool tells; const char *word; unsigned line; const char *usr; char type[8192]; Str name; } Meaning;

// The type that an occurrence is about: the one with the declaration in it, or the one that gets something from elsewhere for a protocol.
static bool each_holder(void *context, Ref r) {
    Meaning *m = context;
    if (indexstore_symbol_relation_get_roles(r) & (CHILD_OF | CONTAINED_BY)) without_place(indexstore_symbol_get_usr(indexstore_symbol_relation_get_symbol(r)), m->type, sizeof m->type);
    return true;
}

// Which declaration a type has for what a protocol asks for: another one, once the one that fitted better is gone. A compiler writes that down for a type that
// inherits it, or does not, from build to build.
static bool each_filled(void *context, Ref r) {
    Meaning *m = context;
    if (!(indexstore_symbol_relation_get_roles(r) & OVERRIDE_OF)) return true;
    char asked[8192];
    size_t n = without_place(indexstore_symbol_get_usr(indexstore_symbol_relation_get_symbol(r)), asked, sizeof asked);
    if (n && !m->tells) printf("%s\t%s\t%u\t%.*s\t%s\t%s\t%s\n", m->word, m->path, m->line, (int)m->name.length, m->name.data, m->usr, asked, m->type);
    return true;
}

static bool each_meant(void *context, Ref o) {
    Meaning *m = context;
    Ref symbol = indexstore_occurrence_get_symbol(o);
    // An import goes with the last thing that needed it, and names no code.
    if (indexstore_symbol_get_kind(symbol) == MODULE) return true;
    unsigned line, column;
    indexstore_occurrence_get_line_col(o, &line, &column);
    // What is on the lines that go, or that have come, only counts for what it was there for.
    bool stays = !range_at(m->path, line);
    char usr[8192];
    size_t n = without_place(indexstore_symbol_get_usr(symbol), usr, sizeof usr);
    m->line = line;
    m->usr = usr;
    m->word = stays ? "gives" : "gave";
    m->type[0] = 0;
    m->name = indexstore_symbol_get_name(symbol);
    indexstore_occurrence_relations_apply_f(o, m, each_holder);
    indexstore_occurrence_relations_apply_f(o, m, each_filled);
    if (!stays && !m->tells && (indexstore_occurrence_get_roles(o) & (DECLARATION | DEFINITION))) printf("went\t%s\t%s\n", m->path, usr);
    if (!stays || !(indexstore_occurrence_get_roles(o) & REFERENCE)) return true;
    if (is_for_anybody(m->path, o)) n = (size_t)snprintf(usr, sizeof usr, "id %.*s", (int)(m->name.length < 4096 ? m->name.length : 4096), m->name.data);
    m->sum += hash_of(usr, n) * 0x9e3779b97f4a7c15ull;
    if (m->tells) printf("means\t%u\t%.*s\t%s\n", line, (int)m->name.length, m->name.data, usr);
    return true;
}

static void tell_meaning(const char *path) {
    const char *only = path ? strdup(plain(path)) : NULL;
    for (size_t i = 0; i < many; i++) {
        if (only && strcmp(records[i].path, only)) continue;
        Ref error = NULL, reader = indexstore_record_reader_create(store, records[i].name, &error);
        if (!reader) continue;
        Meaning m = { .path = records[i].path, .tells = only != NULL };
        indexstore_record_reader_occurrences_apply_f(reader, &m, each_meant);
        if (!only) printf("meant\t%s\t%016llx\n", m.path, (unsigned long long)m.sum);
        indexstore_record_reader_dispose(reader);
    }
}

static void each_record(bool (*visit)(void *, Ref)) {
    for (size_t i = 0; i < many; i++) {
        Ref error = NULL, reader = indexstore_record_reader_create(store, records[i].name, &error);
        if (!reader) continue;
        indexstore_record_reader_occurrences_apply_f(reader, records[i].path, visit);
        indexstore_record_reader_dispose(reader);
    }
}

int main(int argc, char **argv) {
    if (argc < 3 || argc > 5 || (argc > 3 && strcmp(argv[3], "meant"))) { fprintf(stderr, "usage: witness STORE RANGES [meant [PATH]]\n"); return 2; }
    FILE *f = fopen(argv[2], "r");
    if (!f) { perror(argv[2]); return 2; }
    char *line = NULL;
    size_t size = 0;
    for (ssize_t n; (n = getline(&line, &size, f)) > 0;) {
        line[strcspn(line, "\n")] = 0;
        char *rest = line, *path = strsep(&rest, "\t"), *from = strsep(&rest, "\t"), *to = strsep(&rest, "\t"), *id = strsep(&rest, "\t");
        if (!id) continue;
        ranges = realloc(ranges, (count + 1) * sizeof *ranges);
        if (!ranges) abort();
        ranges[count++] = (Range){ strdup(plain(path)), (unsigned)atoi(from), (unsigned)atoi(to), strdup(id) };
    }
    fclose(f);
    Ref error = NULL;
    store = indexstore_store_create(argv[1], &error);
    if (!store) { fprintf(stderr, "witness: there is no index at %s\n", argv[1]); return 2; }
    indexstore_store_units_apply_f(store, 1, NULL, each_unit);
    if (argc > 3) {
        tell_meaning(argc > 4 ? argv[4] : NULL);
        return 0;
    }
    each_record(each_declared);
    size_t declared = 0;
    for (size_t i = 0; i < 1 << 16; i++) for (Entry *e = going.slots[i]; e; e = e->next) {
        char known[4096];
        snprintf(known, sizeof known, "seen\t%s", e->value);
        tell(known);
        declared++;
    }
    each_record(each_use);
    printf("read\t%zu\t%zu\n", many, declared);
    return 0;
}
