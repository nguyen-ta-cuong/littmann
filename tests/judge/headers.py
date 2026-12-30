#!/usr/bin/env python3
"""headers.py [--all] SEED COUNT [--keep FOLDER]

Compares what the finder of dead code makes of macros that headers define with what Clang does. `conditions.py` asks what a compiler knows
by itself. This one puts COUNT small projects together by chance: headers that take each other in, some of them behind a condition, two with one name,
files of other kinds, a prefix header, flags of the settings and of a single source, macros of a source itself, one app or two from the same folder. Clang
says for every build of each of them which branches it has, with a header map like that of Xcode. And littmann says it by what it misses: in some projects a
class that nobody declares stands in each branch of the sources, in others a library that nobody has is taken in there, also by the headers.

- A branch that some build has and that littmann leaves out is a mistake. The exit code is 1 when there was one.
- One that no build has and that littmann leaves in is none, and counted. With --all, these are listed too. What stands in a header that no build gets
  is not asked.

What a header asks for, it or one that comes before it defines, as in every project that means to build: what depends on the order of two headers that
know nothing of each other, nobody here follows. The same SEED makes the same projects. It takes the program from $LITTMANN, or from build/littmann, and
needs two seconds for each project.
"""
import concurrent.futures
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann')
TARGET = 'arm64-apple-ios15.0'
WORDS = [f'LG_{x}' for x in 'ABCDEFGH']
# Those that only settings and flags define.
FLAGS = ['LG_BETA', 'LG_STORE', 'LG_LEVEL']


def quoted(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def header_map(entries):
    """The bytes of a header map that finds each name of `entries` at its path."""
    size = 8
    while size < 2 * len(entries):
        size *= 2
    texts, at = b'\0', {}

    def place(text):
        nonlocal texts
        if text not in at:
            at[text] = len(texts)
            texts += text.encode() + b'\0'
        return at[text]
    buckets = [(0, 0, 0)] * size
    for name, path in entries.items():
        k = sum(ord(c) * 13 for c in name.lower()) % size
        while buckets[k][0]:
            k = (k + 1) % size
        buckets[k] = (place(name), place(os.path.dirname(path) + '/'), place(os.path.basename(path)))
    front = struct.pack('<IHHIIII', 0x686d6170, 1, 0, 24 + 12 * size, len(entries), size, max([len(p) for p in entries.values()] or [0]))
    return front + b''.join(struct.pack('<III', *b) for b in buckets) + texts


class Project:
    """One that `chance` puts together."""

    def __init__(self, chance):
        self.chance = chance
        self.files = {}
        # The headers in the order in which one can take in those before it, each with the words that whoever gets it can ask for.
        self.headers = []
        # Now and then a header defines what the settings do elsewhere.
        self.words = WORDS + (['DEBUG'] if chance.random() < 0.15 else [])
        # Where a library is missing, littmann says nothing about classes.
        self.libraries = chance.random() < 0.4
        # In which file each of the things that nobody has is asked for.
        self.gone = []
        names = ['LGOne.h', 'LGTwo.h', 'LGThree.h', 'LGFour.h', 'LGFive.h', chance.choice(['LGSix.inc', 'LGSix.def', 'LGSix.h'])]
        for name in names[:chance.randint(2, 6)]:
            self.header(name, chance.choice(['App', 'App', 'App/Sub', 'App/Pro']))
        if chance.random() < 0.3:
            # Another one with the same name.
            path, _ = chance.choice(self.headers)
            folder = chance.choice([f for f in ('App', 'App/Sub', 'App/Pro') if f != os.path.dirname(path)])
            self.header(os.path.basename(path), folder)
        self.apps = [self.app(name) for name in (['Pro', 'Lite'] if chance.random() < 0.35 else ['Shop'])]
        self.single = chance.choice(['', '', '', '-DLG_BETA=1', '-ULG_BETA', '-DLG_LEVEL=0', '-fno-objc-arc', '-include App/' + self.headers[0][0][4:]])
        self.sources = ['App/LGMain.m', 'App/Sub/LGMore.m']
        for path in self.sources:
            self.source(path)

    def says(self, path):
        """How a file in the folder of `path` can name a header."""
        c = self.chance
        other, _ = c.choice(self.headers)
        base = os.path.basename(other)
        near = os.path.relpath(other, os.path.dirname(path))
        return other, c.choice([base, base, near])

    def raw(self, known):
        c = self.chance
        return c.choice(['1', '0', '2', '', '(1 + 1)', c.choice(known), f'({c.choice(known)} && {c.choice(known)})', f'(!{c.choice(known)})', f'({c.choice(known)} + 1)'])

    def condition(self, known, path):
        c = self.chance
        a, b = c.choice(known), c.choice(known)
        plain = [f'ifdef {a}', f'ifndef {a}', f'if defined({a})', f'if !defined({a}) || defined({b})', f'if defined({a}) && !defined({b})', f'if ({a} + 0)', f'if ({a} + 0) >= 2', f'if ({a} + 0) == ({b} + 0)', f'if !({a} + 0)', 'ifdef __OBJC__', 'if TARGET_OS_IPHONE', 'if __has_feature(objc_arc)']
        if self.words == WORDS or 'DEBUG' in known:
            plain.append('ifdef DEBUG')
        other, said = self.says(path) if self.headers and c.random() < 0.15 else ('', '')
        # Whether Xcode finds one of another kind, a setting can say, and then nobody misses the library for whoever has none.
        if other and (other.endswith('.h') or not self.libraries):
            return c.choice([f'if __has_include("{said}")', f'if __has_include(<Kit/{os.path.basename(other)}>)', f'if __has_include("Nowhere/{os.path.basename(other)}")'])
        return c.choice(plain)

    def branches_of(self, words, path):
        """Two branches with something in each that nobody has."""
        n = len(self.gone)
        self.gone += [path, path]
        there, gone = (f'#import <LGKit{k}/LGKit{k}.h>' if self.libraries else f'[LGGone{k} show];' for k in (n, n + 1))
        return [f'#{self.condition(words, path)}', there, '#else', gone, '#endif']

    def header(self, name, folder):
        c, path = self.chance, f'{folder}/{name}'
        if path in self.files:
            return
        known, lines = set(FLAGS), []
        # What a header takes in from others can ask for anything, since nobody asks for something in there.
        asks = self.libraries and name.endswith('.h')
        lines += self.branches_of(self.words + FLAGS, path) if asks and c.random() < 0.3 else []
        for _ in range(c.choice([0, 1, 1, 2]) if self.headers else 0):
            other, said = self.says(path)
            if c.random() < 0.3:
                lines += [f'#{self.condition(sorted(known), path)}', f'#import "{said}"', '#endif']
            else:
                lines.append(f'#import "{said}"')
                known |= set.intersection(*(set(k) for p, k in self.headers if os.path.basename(p) == os.path.basename(other)))
        for _ in range(c.randint(1, 3)):
            word = c.choice(self.words)
            define = f'#define {word} {self.raw(sorted(known))}'.rstrip()
            form = c.random()
            if form < 0.5:
                lines += [f'#undef {word}', define] if word in known else [define]
            elif form < 0.7:
                lines += [f'#ifndef {word}', define, '#endif']
            else:
                lines += [f'#{self.condition(sorted(known), path)}', f'#undef {word}', define, '#else', f'#undef {word}', f'#define {word} {self.raw(sorted(known))}'.rstrip(), '#endif']
            known.add(word)
        lines += self.branches_of(self.words + FLAGS, path) if asks and c.random() < 0.3 else []
        guard = re.sub(r'\W', '_', name)
        text = '\n'.join(lines) + '\n'
        self.files[path] = f'#ifndef {guard}\n#define {guard}\n{text}#endif\n' if c.random() < 0.6 else f'#pragma once\n{text}'
        self.headers.append((path, sorted(known)))

    def app(self, name):
        c = self.chance
        flags = lambda: ' '.join(x for x in (c.choice(['', 'LG_BETA=1', 'LG_BETA=0', 'LG_BETA=']), c.choice(['', 'LG_STORE', "'LG_STORE=1'"]), c.choice(['', '', 'LG_LEVEL=2', 'LG_A=1'])) if x)
        app = {'name': name, 'definitions': {'Debug': flags() + c.choice([' DEBUG=1', ' DEBUG=1', ' DEBUG=1', '']), 'Release': flags()}, 'swift': c.choice(['DEBUG', '']), 'other': c.choice(['', '', '-ULG_BETA', '-DLG_LEVEL=3', '-D LG_STORE=0', '-include App/' + c.choice(self.headers)[0][4:]]), 'prefix': ''}
        if c.random() < 0.4:
            app['prefix'] = f'{name}/{name}-Prefix.pch'
            other, _ = c.choice(self.headers)
            self.files[app['prefix']] = '#ifdef __OBJC__\n#import <Foundation/Foundation.h>\n' + (f'#import "{os.path.basename(other)}"\n' if c.random() < 0.7 else '') + '#endif\n' + ('#define LG_H 1\n' if c.random() < 0.3 else '')
        return app

    def own(self):
        """What a source says about a macro itself."""
        c, word = self.chance, self.chance.choice(self.words)
        return c.choice([[f'#undef {word}', f'#define {word} {self.raw(self.words)}'], [f'#undef {word}'], [f'#ifndef {word}', f'#define {word} 1', '#endif']]) if c.random() < 0.15 else []

    def source(self, path):
        c, lines = self.chance, ['#import <Foundation/Foundation.h>']
        for _ in range(c.choice([0, 1, 1, 2, 3])):
            _, said = self.says(path)
            lines += self.own() + ([f'#{self.condition(self.words + FLAGS, path)}', f'#import "{said}"', '#endif'] if c.random() < 0.3 else [f'#import "{said}"'])
            lines += self.branches_of(self.words + FLAGS, path) if self.libraries and c.random() < 0.3 else []
        name = os.path.basename(path)[:-2]
        code = [f'@interface {name} : NSObject', '@end', f'@implementation {name}', '+ (void)load {']
        lines += [] if self.libraries else code
        # The scan names a dozen of what is missing one by one, and counts the rest.
        for _ in range(3):
            lines += self.own() + self.branches_of(self.words + FLAGS, path)
        self.files[path] = '\n'.join(lines + (code if self.libraries else []) + ['}', '@end', ''])

    def write(self, folder):
        self.files['App/App.swift'] = 'import SwiftUI\n@main struct Main: App { var body: some Scene { WindowGroup { Text("a") } } }\n'
        objects = {'F': '{isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>"; exceptions = (%s);}' % ', '.join(f'X{i}' for i in range(len(self.apps))), 'G': '{isa = PBXGroup; children = (F); sourceTree = "<group>";}'}
        same = {'SDKROOT': 'iphoneos', 'IPHONEOS_DEPLOYMENT_TARGET': '15.0', 'SWIFT_VERSION': '5.0', 'CLANG_ENABLE_OBJC_ARC': 'YES', 'CLANG_ENABLE_MODULES': 'YES'}

        def configurations(key, more):
            for config in ('Debug', 'Release'):
                objects[key + config] = '{isa = XCBuildConfiguration; name = %s; buildSettings = {%s};}' % (config, ' '.join(f'{k} = {quoted(v)};' for k, v in more(config).items()))
            objects[key] = '{isa = XCConfigurationList; buildConfigurations = (%sDebug, %sRelease); defaultConfigurationName = Release;}' % (key, key)
        configurations('L', lambda config: same)
        for i, app in enumerate(self.apps):
            configurations(f'L{i}', lambda config: {k: v for k, v in (('GCC_PREPROCESSOR_DEFINITIONS', app['definitions'][config]), ('OTHER_CFLAGS', app['other']), ('GCC_PREFIX_HEADER', app['prefix']), ('SWIFT_ACTIVE_COMPILATION_CONDITIONS', app['swift'] if config == 'Debug' else '')) if v})
            objects[f'R{i}'] = '{isa = PBXFileReference; path = %s.app; sourceTree = BUILT_PRODUCTS_DIR; explicitFileType = wrapper.application;}' % app['name']
            objects[f'S{i}'] = '{isa = PBXSourcesBuildPhase; files = ();}'
            objects[f'X{i}'] = '{isa = PBXFileSystemSynchronizedBuildFileExceptionSet; target = T%d; additionalCompilerFlagsByRelativePath = {%s};}' % (i, f'LGMain.m = {quoted(self.single)};' if self.single else '')
            objects[f'T{i}'] = '{isa = PBXNativeTarget; name = %s; productType = "com.apple.product-type.application"; buildConfigurationList = L%d; buildPhases = (S%d); dependencies = (); fileSystemSynchronizedGroups = (F); productReference = R%d;}' % (app['name'], i, i, i)
        objects['P'] = '{isa = PBXProject; buildConfigurationList = L; mainGroup = G; targets = (%s);}' % ', '.join(f'T{i}' for i in range(len(self.apps)))
        self.files['Case.xcodeproj/project.pbxproj'] = '// !$*UTF8*$!\n{archiveVersion = 1; classes = {}; objectVersion = 77; objects = {\n' + '\n'.join(f'{k} = {v};' for k, v in objects.items()) + '\n}; rootObject = P;}\n'
        for path, text in self.files.items():
            os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
            with open(os.path.join(folder, path), 'w', encoding='utf-8') as f:
                f.write(text)

    def maps(self, folder):
        """The header maps that Xcode can make for it: of two headers with one name, it has one."""
        ways = [{}]
        for path, _ in self.headers:
            if path.endswith('.h'):
                name = os.path.basename(path)
                ways = [{**w, name: os.path.join(folder, path)} for w in ways] + [w for w in ways if name in w]
        for i, w in enumerate(ways):
            path = os.path.join(folder, f'{i}.hmap')
            with open(path, 'wb') as f:
                f.write(header_map(w))
            yield path

    def branches(self, folder, sdk):
        """What some build of it asks for, or nothing when one of them does not get through the preprocessor. And what no build ever comes to."""
        out, read = set(), set()
        # Clang gets the libraries that nobody has, in a folder that littmann never sees.
        kits = folder + '-kits'
        for n in range(len(self.gone) if self.libraries else 0):
            os.makedirs(os.path.join(kits, f'LGKit{n}'))
            with open(os.path.join(kits, f'LGKit{n}', f'LGKit{n}.h'), 'w', encoding='utf-8') as f:
                f.write(f'LGGone{n}\n')
        for hmap in list(self.maps(folder)):
            for app in self.apps:
                for config in ('Debug', 'Release'):
                    for source in self.sources:
                        words = lambda text: [x.strip('\'') for x in text.split()]
                        more = words(app['other']) + (words(self.single) if source == 'App/LGMain.m' else [])
                        command = ['xcrun', 'clang', '-E', '-x', 'objective-c', '-fobjc-arc', '-Wno-everything', '-target', TARGET, '-isysroot', sdk, '-I', kits, '-iquote', hmap, *(['-include', app['prefix']] if app['prefix'] else []), *['-D' + x for x in words(app['definitions'][config])], *more, source]
                        r = subprocess.run(command, capture_output=True, text=True, errors='replace', cwd=folder)
                        if r.returncode:
                            return None, r.stderr
                        out |= {int(x) for x in re.findall(r'LGGone(\d+)', r.stdout)}
                        read |= {os.path.relpath(os.path.realpath(os.path.join(folder, x)), os.path.realpath(folder)) for x in re.findall(r'^# \d+ "([^"<]+)"', r.stdout, re.M)}
        return out, {n for n, path in enumerate(self.gone) if path not in read}


def missed(folder):
    """What littmann misses in the project in `folder`."""
    out, cursor = set(), None
    while True:
        r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--doubts', '--limit', '200', *(['--cursor', cursor] if cursor else [])], capture_output=True, text=True, errors='replace')
        if r.returncode:
            sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
        said = json.loads(r.stdout)
        out |= {int(x) for d in said['doubts'] for x in re.findall(r'\bLG(?:Gone|Kit)(\d+)\b', d['path'] + ' ' + d['text'])}
        cursor = said['next_cursor']
        if not cursor:
            return out


def judge(seed, sdk, keep):
    folder = tempfile.mkdtemp(prefix='headers-')
    try:
        p = Project(random.Random(seed))
        p.write(folder)
        real, more = p.branches(folder, sdk)
        if real is None:
            return seed, None, None, more
        said = missed(folder)
        if keep and real - said:
            shutil.copytree(folder, os.path.join(keep, str(seed)), dirs_exist_ok=True)
        return seed, sorted(real - said), sorted(said - real - more), len(real)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        shutil.rmtree(folder + '-kits', ignore_errors=True)


def main():
    keep = sys.argv[sys.argv.index('--keep') + 1] if '--keep' in sys.argv[:-1] else ''
    numbers = [int(a) for i, a in enumerate(sys.argv) if i > 0 and a.isdigit() and sys.argv[i - 1] != '--keep']
    if len(numbers) != 2:
        sys.exit(__doc__)
    sdk = subprocess.run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], capture_output=True, text=True, check=True).stdout.strip()
    refused, there, lost, more = 0, 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for seed, mine, others, n in pool.map(lambda s: judge(s, sdk, keep), range(numbers[0], numbers[0] + numbers[1])):
            if mine is None:
                refused += 1
                if '--all' in sys.argv:
                    print(f'{seed}: Clang refuses it: {(re.findall(r"error: .*", n) or [n[-200:]])[0]}')
                continue
            there, lost, more = there + n, lost + len(mine), more + len(others)
            if mine:
                print(f'{seed}: a build has these, and they are left out: {" ".join(f"LGGone{x}" for x in mine)}')
            if others and '--all' in sys.argv:
                print(f'{seed}: no build has these, and they are left in: {" ".join(f"LGGone{x}" for x in others)}')
    print(f'{numbers[1] - refused} projects, and {refused} that Clang refuses. {there} branches are in some build, and {lost} of them are left out. Of the others, {more} are left in.')
    sys.exit(1 if lost else 0)


if __name__ == '__main__':
    main()
