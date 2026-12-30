#!/usr/bin/env python3
"""judge.py {swift,objc} FIRST LAST [--size N] [--at-once N]

Has the compilers of Xcode judge what `littmann dead-code` takes out. For each number from FIRST to LAST, chance writes a
project whose types, functions, extensions, categories and protocols refer to each other in every way and share many names. All of it
compiles. Then all goes for which nothing in the project speaks, and after that eight choices of any entries by themselves (`--only`), and
what is left has to compile each time, in Objective-C without a new warning. A choice that needs something else to go has to be refused, and
is counted.

It takes the program from $LITTMANN, or from build/littmann. A project that broke stays in the folder that is printed, and the exit code
is 1. 120 projects of the usual size take about ten minutes, four at once.
"""
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann')
TEMP = os.path.join(tempfile.gettempdir(), 'littmann-judge')
TARGET = ['-target', 'arm64-apple-ios17.0-simulator']
# Names that many of them have, so that a name alone says little.
COMMON = ['showIt', 'loadIt', 'titleOf', 'nextOne', 'ownerOf', 'itemOf', 'goThere', 'makeOne', 'runIt', 'valueOf', 'refreshIt', 'closeIt']
# How many of the entries each choice takes. The first round takes what is certain, and says nothing about which. Nothing of Objective-C is,
# since a name can lead to it, so there it names all for which nothing else speaks.
SHARES = [None, .03, .08, .15, .3, .5, .7, .85, .95]


def run(*args, **more):
    return subprocess.run(args, capture_output=True, text=True, errors='replace', **more)


class World:
    """What both languages have in common: types with members, some of which inherit from others and conform to protocols."""

    def __init__(self, seed, size):
        self.chance, self.size, self.count = random.Random(seed), size, 0
        self.types, self.above, self.members, self.conforms = [], {}, {}, {}
        self.protocols, self.free = {}, {}

    def new(self, front):
        self.count += 1
        return '%s%d' % (front, self.count)

    def chain(self, t):
        """`t` and all that it inherits from."""
        out = []
        while t:
            out.append(t)
            t = self.above[t]
        return out

    def new_member(self, t):
        """A name that nothing above, below or beside `t` has in a protocol, and often one that others have as well."""
        related = [x for x in self.types if x in self.chain(t) or t in self.chain(x)]
        taken = {m for x in related for m in self.members[x]} | {m for p in self.protocols.values() for m in p}
        left = [x for x in COMMON if x not in taken]
        return self.chance.choice(left) if left and self.chance.random() < .6 else self.new('only')

    def conform(self, p):
        for t in self.chance.sample(self.types, self.chance.randint(0, 3)):
            if not any(p in self.conforms[x] for x in self.types if x in self.chain(t) or t in self.chain(x)):
                self.conforms[t].append(p)

    def all_members(self, t):
        out = {}
        for x in self.chain(t):
            for source in [self.members[x]] + [self.protocols[p] for p in self.conforms[x]]:
                for m, v in source.items():
                    out.setdefault(m, v)
        return out

    def steps(self):
        """How far an expression goes from one thing to the next."""
        return range(self.chance.choice([0, 0, 1, 1, 2, 3]))

    def body(self, make, room):
        return ''.join('%s%s\n' % (room, make()) for _ in range(self.chance.choice([0, 0, 1, 1, 2])))


class Swift(World):
    ending = '.swift'

    def __init__(self, seed, size):
        super().__init__(seed, size)
        c = self.chance
        self.kinds, self.aliases = {}, {}
        for i in range(size):
            t, kind = 'Thing%dKind' % i, c.choice(['class', 'class', 'struct', 'final class', 'enum'])
            parents = [x for x in self.types if self.kinds[x] == 'class']
            self.above[t] = c.choice(parents) if kind == 'class' and parents and c.random() < .4 else None
            self.types.append(t)
            self.kinds[t], self.members[t], self.conforms[t] = kind, {}, []
        self.aliases = {self.new('Alias'): c.choice(self.types) for _ in range(size // 6)}
        self.protocols = {self.new('Proto'): {} for _ in range(size // 5)}
        self.inside = {t: [self.add(t, True) for _ in range(c.randint(1, 4))] + ([self.add(t, True, True)] if c.random() < .3 else []) for t in self.types}
        self.extensions = [(t, self.add(t, False)) for t in c.choices(self.types, k=size // 3)]
        self.given = {}
        for p in self.protocols:
            for _ in range(c.randint(1, 2)):
                self.protocols[p][self.new('needed')] = ('func', c.choice(self.types), None)
            needed = list(self.protocols[p])
            if c.random() < .6:
                self.protocols[p][self.new('given')] = ('func', c.choice(self.types), None)
            self.given[p] = [m for m in self.protocols[p] if m not in needed]
            self.conform(p)
        self.free = {self.new('free'): (c.choice(self.types), c.choice(self.types) if c.random() < .4 else None) for _ in range(size // 2)}

    def add(self, t, stored, static=False):
        c, m = self.chance, self.new_member(t)
        kind = c.choice(['static var', 'static func']) if static else c.choice(['stored', 'func', 'func', 'var'])
        if kind == 'stored' and not (stored and 'class' in self.kinds[t]):
            kind = 'var'
        self.members[t][m] = (kind, c.choice(self.types), c.choice(self.types) if 'func' in kind and c.random() < .5 else None)
        return m

    def spell(self, t):
        """The type `t`, sometimes by another name of it."""
        others = [a for a, x in self.aliases.items() if x == t]
        return self.chance.choice(others) if others and self.chance.random() < .3 else t

    @staticmethod
    def call(m, v):
        return m + ('(%s)' % ('nil' if v[2] else '') if 'func' in v[0] else '')

    def expression(self, t=None, param=None):
        """Something that begins with what is in sight in a member of `t`, and goes on from there."""
        c = self.chance
        own = [(m, v) for m, v in self.all_members(t).items() if 'static' not in v[0]] if t else []
        shared = [(x, m, v) for x in self.types for m, v in self.members[x].items() if 'static' in v[0]]
        start = c.choice(['own'] * 3 * bool(own) + ['param'] * 2 * bool(param) + ['type', 'free'] + ['shared'] * bool(shared))
        if start == 'own':
            m, v = c.choice(own)
            code, at = 'self.' + self.call(m, v), v[1]
        elif start == 'param':
            code, at = 'given', param
        elif start == 'free':
            f = c.choice(list(self.free))
            code, at = '%s(%s)' % (f, 'nil' if self.free[f][1] else ''), self.free[f][0]
        elif start == 'shared':
            x, m, v = c.choice(shared)
            code, at = self.spell(x) + '.' + self.call(m, v), v[1]
        else:
            at = c.choice(self.types)
            code = ('Optional(%s.one)' if self.kinds[at] == 'enum' else 'Optional(%s())') % self.spell(at)
        for _ in self.steps():
            left = [(m, v) for m, v in self.all_members(at).items() if 'static' not in v[0]]
            if not left:
                break
            m, v = c.choice(left)
            code, at = code + '?.' + self.call(m, v), v[1]
        return '_ = ' + code

    def member(self, t, m, v):
        kind, result, given = v
        if kind == 'stored':
            return '    var %s: %s?\n' % (m, self.spell(result))
        if kind == 'static var':
            return '    static var %s: %s? { nil }\n' % (m, self.spell(result))
        body = self.body(lambda: self.expression(None if 'static' in kind else t, given), '        ') + '        return nil\n'
        if kind == 'var':
            return '    var %s: %s? {\n%s    }\n' % (m, self.spell(result), body)
        return '    %s %s(%s) -> %s? {\n%s    }\n' % (kind, m, '_ given: %s?' % self.spell(given) if given else '', self.spell(result), body)

    def files(self):
        c, parts = self.chance, []
        for t in self.types:
            first = self.conforms[t] if c.random() < .5 else []
            heads = ([self.above[t]] if self.above[t] else []) + first
            needed = lambda p: ''.join(self.member(t, m, v) for m, v in self.protocols[p].items() if m not in self.given[p])
            parts.append('%s %s%s {\n%s%s%s}\n' % (self.kinds[t], t, ': ' + ', '.join(heads) if heads else '', '    case one\n' if self.kinds[t] == 'enum' else '', ''.join(self.member(t, m, self.members[t][m]) for m in self.inside[t]), ''.join(needed(p) for p in first)))
            parts += ['extension %s: %s {\n%s}\n' % (t, p, needed(p)) for p in self.conforms[t] if p not in first]
        parts += ['extension %s {\n%s}\n' % (self.spell(t), self.member(t, m, self.members[t][m])) for t, m in self.extensions]
        for p, all_of_it in self.protocols.items():
            parts.append('protocol %s {\n%s}\n' % (p, ''.join('    func %s() -> %s?\n' % (m, v[1]) for m, v in all_of_it.items() if m not in self.given[p])))
            if self.given[p]:
                parts.append('extension %s {\n%s}\n' % (p, ''.join('    func %s() -> %s? { nil }\n' % (m, all_of_it[m][1]) for m in self.given[p])))
        parts += ['typealias %s = %s\n' % x for x in self.aliases.items()]
        for f, (result, given) in self.free.items():
            parts.append('func %s(%s) -> %s? {\n%s    return nil\n}\n' % (f, '_ given: %s?' % self.spell(given) if given else '', self.spell(result), self.body(lambda: self.expression(None, given), '    ')))
        out = {'Part%d.swift' % i: 'import Foundation\n' for i in range(6)}
        for x in parts:
            out[c.choice(list(out))] += '\n' + x
        out['Main.swift'] = 'import SwiftUI\n\n@main\nstruct Judged: App {\n    init() {\n%s    }\n\n    var body: some Scene { WindowGroup { Text(verbatim: "x") } }\n}\n' % ''.join('        %s\n' % self.expression() for _ in range(3))
        return out

    @staticmethod
    def complaints(files):
        r = run('xcrun', 'swiftc', '-typecheck', '-sdk', SDK, *TARGET, '-swift-version', '5', '-module-name', 'Judged', '-suppress-warnings', '-module-cache-path', os.path.join(TEMP, 'modules'), *files)
        return [x for x in r.stderr.splitlines() if 'error:' in x], []


class ObjectiveC(World):
    ending = '.m'

    def __init__(self, seed, size):
        super().__init__(seed, size)
        c = self.chance
        for i in range(size):
            t = 'LGThing%dKind' % i
            self.above[t] = c.choice(self.types) if self.types and c.random() < .3 else None
            self.types.append(t)
            self.members[t], self.conforms[t] = {}, []
        self.protocols = {self.new('LGProto'): {} for _ in range(size // 6)}
        self.inside = {t: [self.add(t) for _ in range(c.randint(1, 4))] for t in self.types}
        # What a category adds is in a file of its own, which somebody has to import.
        self.categories = []
        for t in c.choices(self.types, k=size // 4):
            self.categories.append((t, self.new('Extra'), [self.add(t, False) for _ in range(c.randint(1, 2))]))
        self.file_of = {(t, m): '%s+%s' % (t, name) for t, name, all_of_it in self.categories for m in all_of_it}
        for p in self.protocols:
            for _ in range(c.randint(1, 2)):
                self.protocols[p][self.new('needed')] = ('method', c.choice(self.types), None)
            self.conform(p)
        self.free = {self.new('LGFree'): (c.choice(self.types), c.random() < .4, c.choice(self.types)) for _ in range(size // 2)}
        self.headers = set()

    def add(self, t, stored=True):
        c, m = self.chance, self.new_member(t)
        kind = c.choice(['property'] * stored + ['method', 'method', 'with', 'class'])
        self.members[t][m] = (kind, c.choice(self.types), c.choice(self.types) if kind == 'with' else None)
        return m

    def send(self, code, at, m, v):
        """A message to `code`, which is an `at`, with the headers that it takes."""
        self.headers.add(at)
        self.headers |= {self.file_of[(x, m)] for x in self.chain(at) if (x, m) in self.file_of}
        if v[0] == 'property' and code.startswith('[') and self.chance.random() < .5:
            return '%s.%s' % (code, m)
        return '[%s %s%s]' % (code, m, ':nil' if v[0] == 'with' else '')

    def expression(self, t=None, param=None, here=None):
        c = self.chance
        own = [(m, v) for m, v in self.all_members(t).items() if v[0] != 'class'] if t else []
        free = [f for f, (_, static, home) in self.free.items() if not static or home == here]
        shared = [(x, m, v) for x in self.types for m, v in self.members[x].items() if v[0] == 'class']
        start = c.choice(['own'] * 3 * bool(own) + ['param'] * 2 * bool(param) + ['new'] + ['free'] * bool(free) + ['shared'] * bool(shared))
        if start == 'own':
            m, v = c.choice(own)
            code, at = self.send('self', t, m, v), v[1]
        elif start == 'param':
            code, at = 'given', param
        elif start == 'free':
            code = c.choice(free) + '()'
            at, _, home = self.free[code[:-2]]
            self.headers.add(home)
        elif start == 'shared':
            x, m, v = c.choice(shared)
            code, at = self.send(x, x, m, v), v[1]
        else:
            at = c.choice(self.types)
            self.headers.add(at)
            code = '[%s new]' % at
        for _ in self.steps():
            left = [(m, v) for m, v in self.all_members(at).items() if v[0] != 'class']
            if not left:
                break
            m, v = c.choice(left)
            if c.random() < .12:
                # Without a type, any declaration of that name can say what comes back, so it ends here.
                return '(void)%s;' % self.send('((id)%s)' % code, at, m, v)
            code, at = self.send(code, at, m, v), v[1]
        return '(void)%s;' % code

    @staticmethod
    def head(m, v):
        return '%s (%s *)%s%s' % ('+' if v[0] == 'class' else '-', v[1], m, ':(%s *)given' % v[2] if v[0] == 'with' else '')

    def method(self, t, m, v):
        body = self.body(lambda: self.expression(None if v[0] == 'class' else t, v[2], t), '    ')
        return '%s {\n%s    return nil;\n}\n\n' % (self.head(m, v), body)

    def imports(self, *without):
        out = ''.join('#import "%s.h"\n' % h for h in sorted(self.headers - set(without)))
        self.headers = set()
        return out

    def files(self):
        out = {}
        announce = lambda all_of_it, *without: ''.join('@class %s;\n' % x for x in sorted({y for v in all_of_it for y in v[1:3] if y} - set(without)))
        for p, all_of_it in self.protocols.items():
            out[p + '.h'] = '#import <Foundation/Foundation.h>\n\n%s\n@protocol %s <NSObject>\n%s@end\n' % (announce(all_of_it.values()), p, ''.join(self.head(m, v) + ';\n' for m, v in all_of_it.items()))
        for t in self.types:
            mine = {m: self.members[t][m] for m in self.inside[t]}
            free = {f: x for f, x in self.free.items() if x[2] == t}
            named = ['#import "%s.h"\n' % x for x in ([self.above[t]] if self.above[t] else []) + self.conforms[t]]
            declared = ''.join('@property (nonatomic, strong) %s *%s;\n' % (v[1], m) if v[0] == 'property' else self.head(m, v) + ';\n' for m, v in mine.items())
            out[t + '.h'] = '#import <Foundation/Foundation.h>\n%s\n%s\n@interface %s : %s%s\n%s@end\n%s' % (''.join(named), announce(list(mine.values()) + [(None, x[0], None) for x in free.values()], t), t, self.above[t] or 'NSObject', ' <%s>' % ', '.join(self.conforms[t]) if self.conforms[t] else '', declared, ''.join('\n%s *%s(void);\n' % (x[0], f) for f, x in free.items() if not x[1]))
            methods = ''.join(self.method(t, m, v) for m, v in list(mine.items()) + [y for p in self.conforms[t] for y in self.protocols[p].items()] if v[0] != 'property')
            functions = ''.join('\n%s%s *%s(void) {\n%s    return nil;\n}\n' % ('static ' if x[1] else '', x[0], f, self.body(lambda: self.expression(None, None, t), '    ')) for f, x in free.items())
            before = ''.join('static %s *%s(void);\n' % (x[0], f) for f, x in free.items() if x[1])
            out[t + '.m'] = '#import "%s.h"\n%s\n%s\n@implementation %s\n\n%s@end\n%s' % (t, self.imports(t), before, t, methods, functions)
        for t, name, all_of_it in self.categories:
            mine = {m: self.members[t][m] for m in all_of_it}
            file = '%s+%s' % (t, name)
            out[file + '.h'] = '#import "%s.h"\n\n%s\n@interface %s (%s)\n%s@end\n' % (t, announce(mine.values(), t), t, name, ''.join(self.head(m, v) + ';\n' for m, v in mine.items()))
            # A static function of the class is out of sight here.
            methods = ''.join('%s {\n%s    return nil;\n}\n\n' % (self.head(m, v), self.body(lambda: self.expression(None if v[0] == 'class' else t, v[2]), '    ')) for m, v in mine.items())
            out[file + '.m'] = '#import "%s.h"\n%s\n@implementation %s (%s)\n\n%s@end\n' % (file, self.imports(t, file), t, name, methods)
        body = ''.join('    %s\n' % self.expression() for _ in range(3))
        out['main.m'] = '#import <UIKit/UIKit.h>\n%s\nint main(int argc, char *argv[]) {\n%s    return 0;\n}\n' % (self.imports(), body)
        return out

    @staticmethod
    def complaints(files):
        r = run('xcrun', 'clang', '-fsyntax-only', '-fobjc-arc', '-isysroot', SDK, *TARGET, '-Wall', '-Wno-unused-value', '-fmodules', '-fmodules-cache-path=' + os.path.join(TEMP, 'modules'), *files)
        lines = [re.sub(r':\d+:\d+', '', re.sub(r'.*/App/', '', x)) for x in r.stderr.splitlines()]
        return [x for x in lines if 'error:' in x], [x for x in lines if 'warning:' in x]


PROJECT = '''// !$*UTF8*$!
{
	archiveVersion = 1;
	classes = {};
	objectVersion = 77;
	objects = {
		A1 /* Judged.app */ = {isa = PBXFileReference; explicitFileType = wrapper.application; path = Judged.app; sourceTree = BUILT_PRODUCTS_DIR; };
		A2 /* App */ = {isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>"; };
		A3 = {isa = PBXGroup; children = (A2, A1); sourceTree = "<group>"; };
		A4 /* Sources */ = {isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; };
		A5 /* Judged */ = {isa = PBXNativeTarget; buildConfigurationList = A6; buildPhases = (A4); buildRules = (); dependencies = (); fileSystemSynchronizedGroups = (A2); name = Judged; productName = Judged; productReference = A1; productType = "com.apple.product-type.application"; };
		A6 = {isa = XCConfigurationList; buildConfigurations = (A7); defaultConfigurationName = Release; };
		A7 /* Release */ = {isa = XCBuildConfiguration; buildSettings = {GENERATE_INFOPLIST_FILE = YES; IPHONEOS_DEPLOYMENT_TARGET = 17.0; PRODUCT_BUNDLE_IDENTIFIER = com.example.Judged; PRODUCT_NAME = "$(TARGET_NAME)"; SDKROOT = iphoneos; SWIFT_VERSION = 5.0; }; name = Release; };
		A8 = {isa = PBXProject; buildConfigurationList = A6; mainGroup = A3; targets = (A5); };
	};
	rootObject = A8;
}
'''


def ask(folder, *args):
    r = run(LITTMANN, 'dead-code', folder, '--quiet', *args)
    if r.returncode != 0:
        raise SystemExit('littmann ended with %d in %s: %s' % (r.returncode, folder, r.stderr[-400:]))
    return json.loads(r.stdout)


def judge(kind, seed, size):
    """One project. Answers what was counted, and what broke."""
    world, name = kind(seed, size), '%s-%d' % (kind.__name__.lower(), seed)
    folder = os.path.join(TEMP, name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, 'App'))
    os.makedirs(os.path.join(folder, 'Judged.xcodeproj'))
    with open(os.path.join(folder, 'Judged.xcodeproj', 'project.pbxproj'), 'w') as f:
        f.write(PROJECT)
    for path, text in world.files().items():
        with open(os.path.join(folder, 'App', path), 'w') as f:
            f.write(text)

    def complaints(place):
        app = os.path.join(place, 'App')
        return kind.complaints([os.path.join(app, f) for f in sorted(os.listdir(app)) if f.endswith(kind.ending)])

    errors, known = complaints(folder)
    if errors:
        return {'odd': 1}, ['%s does not compile as it is: %s' % (folder, errors[0])]
    rows, page = [], {'next_cursor': ''}
    while page['next_cursor'] is not None:
        page = ask(folder, '--limit', '200', *(['--cursor', page['next_cursor']] if page['next_cursor'] else []))
        rows += page['rows']
    counts, broken = {'projects': 1, 'entries': len(rows), 'removed': 0, 'refused': 0}, []
    for i, share in enumerate(SHARES):
        chosen = []
        if share is None and not any(r['confidence'] == 'high' for r in rows):
            chosen = [x for r in rows if r['clear'] for x in ('--only', r['id'])]
        if share is not None:
            picked = [r for r in rows if world.chance.random() < share]
            # Every other time with all that they say they need, so that more of them can go.
            needed = {n['id'] for r in picked for n in r['needs']} if i % 2 else set()
            chosen = [x for r in rows if r in picked or r['id'] in needed for x in ('--only', r['id'])]
            if not chosen:
                continue
        patch = os.path.join(folder, '..', '%s-%d.patch' % (name, i))
        report = ask(folder, '--limit', '1', '--patch', patch, *chosen)['patch']
        counts['removed'] += report['declarations']
        counts['refused'] += report['left_out_total']
        copy = '%s-%d' % (folder, i)
        shutil.rmtree(copy, ignore_errors=True)
        if report['declarations']:
            run('cp', '-cR', folder, copy)
            applied = run('git', 'apply', os.path.abspath(patch), cwd=copy)
            errors, warnings = complaints(copy)
            new = errors + [w for w in warnings if w not in known]
            if applied.returncode or new:
                broken.append('%s: %s' % (copy, applied.stderr.strip() or new[0]))
                continue
            shutil.rmtree(copy)
        for x in (patch, patch + '.json'):
            os.remove(x)
    if not broken:
        shutil.rmtree(folder)
    return counts, broken


def main(args):
    if len(args) < 3 or args[0] not in ('swift', 'objc'):
        print(__doc__.strip())
        return 2
    options = dict(zip(args[3::2], args[4::2]))
    kind = Swift if args[0] == 'swift' else ObjectiveC
    size = int(options.get('--size', 70 if kind is Swift else 45))
    os.makedirs(TEMP, exist_ok=True)
    total, bad = {}, []
    with concurrent.futures.ThreadPoolExecutor(int(options.get('--at-once', 4))) as pool:
        for counts, broken in pool.map(lambda seed: judge(kind, seed, size), range(int(args[1]), int(args[2]) + 1)):
            for k, n in counts.items():
                total[k] = total.get(k, 0) + n
            bad += broken
            for line in broken:
                print(line, flush=True)
    print(', '.join('%d %s' % (n, k) for k, n in total.items()) + ', %d broken' % len(bad))
    return 1 if bad else 0


SDK = run('xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path').stdout.strip()

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
