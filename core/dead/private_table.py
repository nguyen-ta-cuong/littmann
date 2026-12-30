"""Writes private_table.blood: the names of the methods that classes of iOS have and no header says.

    python3 core/dead/private_table.py > core/dead/private_table.blood

A method of an app with such a name can take the place of one of the system, which then calls it. The names come from this Mac: a
program for Mac Catalyst has the UIKit of iOS, and asks each class that the headers of the SDK declare for its methods and for
those of what it inherits from. Run it again with each new Xcode. The table only answers "maybe" or "no": it is a Bloom filter."""
import base64, os, re, subprocess, sys, tempfile

ASK = r'''
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <dirent.h>
#include <dlfcn.h>
static void load(const char *folder) {
    DIR *d = opendir(folder);
    if (!d) return;
    for (struct dirent *e; (e = readdir(d));) {
        char name[256], path[1024];
        strlcpy(name, e->d_name, sizeof name);
        char *dot = strstr(name, ".framework");
        if (!dot) continue;
        *dot = 0;
        snprintf(path, sizeof path, "%s/%s.framework/%s", folder, name, name);
        dlopen(path, RTLD_LAZY);
    }
    closedir(d);
}
static void print(Class own, Class c) {
    unsigned n = 0;
    Method *all = class_copyMethodList(c, &n);
    for (unsigned i = 0; i < n; i++) printf("%s %s\n", class_getName(own), sel_getName(method_getName(all[i])));
    free(all);
}
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) load(argv[i]);
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\n")] = 0;
        for (Class c = objc_lookUpClass(line); c; c = class_getSuperclass(c)) { print(c, c); print(c, object_getClass(c)); }
    }
    return 0;
}
'''

def run(*a, **k): return subprocess.run(a, capture_output=True, text=True, errors='replace', check=True, **k).stdout

ios = run('xcrun', '--sdk', 'iphoneos', '--show-sdk-path').strip()
mac = run('xcrun', '--sdk', 'macosx', '--show-sdk-path').strip()
classes, said = set(), set()
for top, _, files in os.walk(ios + '/System/Library/Frameworks', followlinks=True):
    for f in files:
        if not f.endswith('.h'): continue
        text = open(os.path.join(top, f), errors='replace').read()
        classes |= set(re.findall(r'@interface\s+(\w+)\s*(?:<[^>]*>)?\s*:', text))
        # A name that a header has is looked up there.
        for m in re.finditer(r'^\s*[-+]\s*\([^;{]*?;', text, re.M | re.S):
            rest = re.sub(r'\([^()]*(?:\([^()]*(?:\([^()]*\)[^()]*)*\)[^()]*)*\)', ' ', m.group(0)[1:])
            said.add(''.join(re.findall(r'\w+\s*:', rest)).replace(' ', '') or (re.findall(r'\w+', rest) or [''])[0])
        for p in re.findall(r'@property[^;]*?(\w+)\s*(?:[A-Z_]+[^;]*)?;', text): said |= {p, 'set%s%s:' % (p[0].upper(), p[1:]), 'is%s%s' % (p[0].upper(), p[1:])}

with tempfile.TemporaryDirectory() as t:
    open(t + '/ask.m', 'w').write(ASK)
    run('xcrun', 'clang', '-O1', '-w', '-target', 'arm64-apple-ios17.0-macabi', '-isysroot', mac, '-iframework', mac + '/System/iOSSupport/System/Library/Frameworks', '-framework', 'Foundation', '-framework', 'UIKit', t + '/ask.m', '-o', t + '/ask')
    rows = run(t + '/ask', '/System/iOSSupport/System/Library/Frameworks', '/System/Library/Frameworks', input='\n'.join(sorted(classes)))

plain, others = set(), set()
for row in rows.splitlines():
    owner, name = row.split(' ', 1)
    if name.startswith('.') or name in said: continue
    # Those with a line in front are asked about anyway, unless a class only inherits from NSObject.
    if owner == 'NSObject': plain.add(name)
    elif not name.startswith('_'): others.add(name)
others -= plain

def hash64(text):
    h = 0xcbf29ce484222325
    for b in text.encode(): h = ((h ^ b) * 0x100000001b3) & 0xffffffffffffffff
    return h

ROUNDS = 8
def table(names):
    size = len(names) * 12 // 48 * 48 + 48
    bits = bytearray(size // 8)
    for n in names:
        h = hash64(n)
        a, b = h & 0xffffffff, (h >> 32) | 1
        for i in range(ROUNDS):
            at = (a + i * b) % size
            bits[at >> 3] |= 1 << (at & 7)
    text = base64.b64encode(bytes(bits)).decode()
    return size, [text[i:i + 192] for i in range(0, len(text), 192)]

version = run('xcrun', '--sdk', 'iphoneos', '--show-sdk-version').strip()
print('/// Written by private_table.py, from the classes that the headers of iOS %s declare. Bits of %d methods that every object has, and of' % (version, len(plain)))
print('/// %d others, as base64.' % len(others))
print('namespace dead\n')
for name, names, doc in [('EVERY_OBJECT', plain, 'What every object has.'), ('SOME_CLASS', others, 'What some class of iOS has.')]:
    size, lines = table(names)
    print('/// %s' % doc)
    print('priv const %s_BITS: u64 = %d' % (name, size))
    print('priv const %s: [str; %d] = [' % (name, len(lines)))
    for l in lines: print('    "%s",' % l)
    print(']\n')
print(sorted(others)[:3], len(plain), len(others), file=sys.stderr)
