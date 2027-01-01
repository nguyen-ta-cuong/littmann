#!/usr/bin/env python3
"""order.py SEED [COUNT]

Asks Apple's linker whether an order file does what Littmann says. Chance writes COUNT programs (1): object files, a library, a static framework and a package, which is one object file made of
several, and in half of the cases a framework beside the app. Many functions share their name with others, some lie on several pages, and some have the same code as others, so that the linker folds them as
in every Release build. Then

1. the program is linked, and chance says which of its functions run in a few launches,
2. Littmann writes the order file, and says which bytes of which page these launches would need then,
3. the program is linked once more, with that file, and Littmann says what the launches need now.

Both have to be the same, byte for byte. Every function has to be found again, and the linker has to have followed the file in each binary.

Then chance writes an order file of its own, with everything in it that people and other tools could write: other processors, object files that are not there, comments, spaces, names that are there twice.
The program is linked with that, and once without. Littmann says which lines count, and each function has to lie where these lines put it.

If anything is wrong, the exit code is 1, and the program stays in the folder that is printed.

It takes the reader from $JUDGE, or from build/judge: `blood build judge.main -o build/judge`. The same SEED makes the same programs, and each takes about a second.
"""
import collections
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
JUDGE = os.environ.get('JUDGE') or os.path.join(ROOT, 'build', 'judge')
SDK = subprocess.run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], capture_output=True, text=True).stdout.strip()
CLANG = ['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-isysroot', SDK]
# Names that functions of several object files have, in the forms that compilers give them.
SHARED = ['_same', '_helper', 'l_local', '-[Shop open:with:]', '+[Shop load]', '_$s6Nimbus5StoreV4loadyyF', '_OUTLINED_FUNCTION_3']
# Instructions in a function: many have few, and some fill more than a page.
SIZES = [1, 2, 3, 7, 7, 12, 40, 40, 300, 2000, 4095, 4096, 9000]
APP, KIT = 'Nimbus', 'Frameworks/Kit.framework/Kit'
MARKS = ['launched', 'active', 'end']
# Names that look like something else in an order file. No compiler makes them. A line can say the last four only with their object file in front.
ODD = ['_a b', '_x:y', ':_x', '_x;', '_\u00e9', 'arm:_x', 'arm64:_x', 'x86_64:_x', 'Store.o:_x', '_x.old:y']


def run(*command):
    p = subprocess.run(command, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit('%s\n%s' % (' '.join(command)[:400], p.stderr[:2000]))
    return p.stdout


class Program:
    """A program that chance has written, in a folder of its own."""

    def __init__(self, seed, folder):
        self.chance, self.folder, self.count = random.Random(seed), folder, 0
        self.app = [self.source('app', n) for n in ('Store', 'Cart', '"My" Shop')] + self.library('libMaps.a', ('Tile', 'Store')) + self.library('Radar.framework/Radar', ('Ring', 'Cart')) + [self.package('Chat', 3)]
        self.chance.shuffle(self.app)
        main = os.path.join(folder, 'main')
        with open(main + '.c', 'w') as f:
            f.write('int main(void) { return 0; }\n')
        run(*CLANG, '-c', main + '.c', '-o', main + '.o')
        self.app.insert(0, main + '.o')
        self.kit = [self.source('kit', n) for n in ('Store', 'Tune')] + [self.package('Chat', 2)] if self.chance.random() < .5 else []

    def source(self, folder, name):
        """An object file with some functions."""
        out, used = ['.text'], set()
        for _ in range(self.chance.randint(1, 8)):
            self.count += 1
            name_of = self.chance.choice(SHARED if self.chance.random() < .9 else ODD) if self.chance.random() < .5 else '_f%d' % self.count
            if name_of in used:
                continue
            used.add(name_of)
            # The linker folds what has the same code, unless somebody else can use it by its name.
            code, size = (self.chance.randint(1, 3), 5) if self.chance.random() < .4 else (self.count, self.chance.choice(SIZES))
            alone = name_of not in SHARED + ODD
            out += ['.globl "%s"' % name_of] if alone else []
            out += ['.private_extern "%s"' % name_of] if alone and self.chance.random() < .7 else []
            out += ['.p2align 2', '"%s":' % name_of, '  movz w8, #%d' % code, '  .rept %d' % (size - 1), '  nop', '  .endr', '  ret']
        path = os.path.join(self.folder, folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.s', 'w') as f:
            f.write('\n'.join(out + ['.subsections_via_symbols', '']))
        run(*CLANG, '-c', path + '.s', '-o', path + '.o')
        return path + '.o'

    def library(self, name, sources):
        path = os.path.join(self.folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        run('xcrun', 'libtool', '-static', '-o', path, *[self.source('in ' + os.path.basename(name), s) for s in sources])
        return ['-Wl,-force_load,' + path]

    def package(self, name, count):
        """One object file that is made of several, as Xcode does with a package. Functions in it can share their names."""
        self.count += 1
        path = os.path.join(self.folder, 'package%d' % self.count, name + '.o')
        parts = [self.source('package%d' % self.count, 'Part%d' % i) for i in range(count)]
        run('xcrun', 'ld', '-r', '-arch', 'arm64', '-platform_version', 'ios', '17.0', '17.0', '-syslibroot', SDK, *parts, '-o', path)
        return path

    def link(self, name, order=None, folds=True):
        """The LinkMaps of all binaries, by their paths in the app."""
        maps = {APP: os.path.join(self.folder, name + '-app.txt')}
        # Without -O2, clang tells the linker to fold nothing.
        more = (['-O2'] if folds else []) + (['-Wl,-order_file,' + order] if order else [])
        flat = [x for a in self.app for x in (a if isinstance(a, list) else [a])]
        run(*CLANG, *flat, *more, '-Wl,-map,' + maps[APP], '-o', os.path.join(self.folder, 'app.out'))
        if self.kit:
            maps[KIT] = os.path.join(self.folder, name + '-kit.txt')
            run(*CLANG, '-dynamiclib', '-install_name', '@rpath/Kit.framework/Kit', *self.kit, *more, '-Wl,-map,' + maps[KIT], '-o', os.path.join(self.folder, 'kit.out'))
        return maps


def functions_in(path, binary):
    """The functions in a LinkMap, the way a recording has them."""
    objects, out, place, times = [], [], '', collections.Counter()
    text = None
    for line in open(path):
        line = line.rstrip('\n')
        if line.startswith('#'):
            place = line if line.endswith(':') else place
        elif place == '# Object files:':
            objects.append(line.split('] ', 1)[1].split('/')[-1])
        elif place == '# Sections:' and line.endswith('\t__TEXT\t__text'):
            begins, size = (int(n, 16) for n in line.split('\t')[:2])
            text = range(begins, begins + size)
        elif place == '# Symbols:' and line:
            address, size, rest = line.split('\t', 2)
            number, name = re.match(r'\[ *(\d+)\] (.*)', rest).groups()
            if int(address, 16) in text and int(size, 16) > 0:
                both = objects[int(number)], name
                out.append({'binary': binary, 'object': both[0], 'name': name, 'bytes': int(size, 16), 'nth': times[both]})
                times[both] += 1
    return out


def recording(chance, functions, binaries):
    """Up to three launches that run some of `functions`, and nearly the same in each. None of them runs one that no line can name: Littmann knows only roughly where that lies then, see judge_reader."""
    functions = [f for f in functions if f['name'] not in ODD[-4:]]
    ran = chance.sample(functions, chance.randint(1, min(len(functions), 25)))
    launches = []
    for _ in range(chance.randint(1, 3)):
        order = [i for i in range(len(ran)) if chance.random() < .95]
        for _ in range(3):
            if len(order) > 1:
                i = chance.randrange(len(order) - 1)
                order[i], order[i + 1] = order[i + 1], order[i]
        marks = sorted(chance.randint(0, len(order)) for _ in range(3))
        launches.append({'main': marks[0], 'launched': marks[1], 'active': marks[2], 'ran': order})
    return {'schema_version': '1.0', 'tool_version': '0.0.0', 'called': '', 'launches': launches, 'bundle_id': None, 'version': None, 'build': None, 'ios': '26.5',
            'binaries': [{'path': b, 'functions': 1, 'left_alone': 0, 'named': True, 'unnamed_ran': 0} for b in binaries], 'functions': ran}


def ask(folder, maps, recordings, follows=None):
    """What Littmann says about the build with these LinkMaps."""
    path = os.path.join(folder, 'asked')
    with open(path, 'w') as f:
        f.write(''.join('map\t%s\t%s\n' % x for x in maps.items()) + ''.join('recording\t%s\n' % r for r in recordings) + ('follows\t%s\n' % follows if follows else ''))
    out = collections.defaultdict(list)
    for line in run(JUDGE, 'launch', path).split('\n'):
        words = line.split('\t')
        out[words[0]].append(words[1:])
    return out


def order_by_chance(chance, functions):
    """An order file as people and other tools could write it. What they mean by a line is not always what the linker makes of it."""
    def rarely(*forms):
        return chance.choice(forms) if chance.random() < .15 else ''
    # A few functions, so that some lines are about the same one.
    few = chance.sample(functions, min(len(functions), 6)) + [f for f in functions if f[1] in ODD]
    objects = sorted({f[0] for f in functions}) + ['Nobody.o', 'libMaps.a[2](Tile.o)', 'app/Store.o', 'Store', '"Store.o']
    out = []
    for _ in range(chance.randint(1, 25)):
        own, name = chance.choice(few)
        of = chance.choice(['', own, own, chance.choice(objects)])
        line = of + (rarely(' : ', ': ', ' :', '\t:') or ':') + name if of else name
        front = rarely(' ', '\t', '\v', '#', '"') + rarely('arm64:', 'arm64 : ', 'x86_64:', 'arm64e :', 'arm:', 'ARM64:', 'arm64:arm64:')
        out.append(front + line + rarely(' ', '\t', '\f', '#', ' # x', ';', '"', ':') + rarely('\n', '\n\n# x', '\n"a text"'))
    return (rarely('\r\n') or '\n').join(out) + rarely('\n')


def judge_reader(p, folder):
    """What is wrong when the program is linked with an order file by chance, how many of its lines count, and in how many binaries they move something."""
    def link(*how):
        # What is folded has lost its object file, and then nobody can tell which line names it.
        return {b: [(f['object'], f['name']) for f in functions_in(m, b)] for b, m in p.link(*how, folds=False).items()}
    before, path = link('plain'), os.path.join(folder, 'odd.order')
    with open(path, 'w', newline='') as f:
        f.write(order_by_chance(p.chance, [f for functions in before.values() for f in functions]))
    places = {tuple(line): i for i, line in enumerate(ask(folder, {}, [], path)['read'])}
    after, wrong = link('odd', path), []

    def place(f):
        # A line with the object file decides about its function, wherever the name stands without it.
        return places.get(f, places.get(('', f[1]), len(places)))

    def asked_for(functions):
        # The linker of Xcode 27.3 puts what is called l… in front of all else that no line names. For a launch that makes no difference, and another linker need not do it.
        return [f for f in functions if place(f) < len(places) or not f[1].startswith('l')]
    for b in before:
        for i, (now, forecast) in enumerate(zip(asked_for(after[b]), sorted(asked_for(before[b]), key=place))):
            if now != forecast:
                wrong.append('odd.order, %s: function %d is %s:%s, and it should be %s:%s' % (b, i, *now, *forecast))
                break
    return wrong, collections.Counter(odd=len(places), moved=sum(before[b] != after[b] for b in before))


def judge(seed, folder):
    """What is wrong with the program of this number, and how many functions, names of folded ones and lines it has."""
    p = Program(seed, folder)
    maps = p.link('before')
    functions = [f for i, m in enumerate(maps.values()) for f in functions_in(m, i)]
    recordings = []
    for i in range(p.chance.choice([1, 1, 2])):
        recordings.append(os.path.join(folder, '%d.launch.json' % i))
        with open(recordings[-1], 'w') as f:
            json.dump(recording(p.chance, functions, list(maps)), f)
    said = ask(folder, maps, recordings)
    order = os.path.join(folder, 'a.order')
    with open(order, 'w') as f:
        f.write('# littmann:order 1\n' + ''.join(l[0] + '\n' for l in said['line']))
    after = ask(folder, p.link('after', order), recordings, order)
    wrong = ['%s of %s functions are found again' % tuple(f) for f in after['found'] if f[0] != f[1]]
    wrong += ['%s did not follow: %s of %s in place' % (b, there, found) for b, found, there, followed in after['follows'] if followed != 'true']
    for (mark, _, forecast), (_, now, _) in zip(said['way'], after['way']):
        if forecast != now:
            wrong.append('until %s: %s pages forecast, %s after linking' % (mark, forecast, now))
    # Of two recordings, another one can be the one that reads the most once the functions are in order.
    if len(recordings) == 1:
        now = {(mark, b): used for mark, b, used, _ in after['pages']}
        for mark, b, _, forecast in said['pages']:
            if now[mark, b] != forecast:
                wrong.append('until %s, %s: bytes on each page %s forecast, %s after linking' % (mark, b, forecast, now[mark, b]))
    # What is folded has no object file anymore. The linker puts names of its own there as well.
    folded = sum(re.match(r'0x\w+\t0x0+\t\[ *0\] (?!__mh_|___dso_)', line) is not None for m in maps.values() for line in open(m))
    more, count = judge_reader(p, folder)
    return wrong + more, count + collections.Counter(functions=len(functions), lines=len(said['line']), folded=folded, programs=1)


def main():
    numbers = [int(a) for a in sys.argv[1:] if a.isdigit()]
    # Without this, nothing would be wrong with no program at all.
    if len(numbers) not in (1, 2) or len(numbers) < len(sys.argv) - 1 or numbers[1:] == [0]:
        sys.exit(__doc__)
    seeds = range(numbers[0], numbers[0] + (numbers[1] if numbers[1:] else 1))
    top = tempfile.mkdtemp(prefix='littmann-order-')
    count, mistakes = collections.Counter(), 0

    def one(seed):
        folder = os.path.join(top, str(seed))
        os.makedirs(folder)
        return seed, folder, judge(seed, folder)

    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get('BLOOD_JOBS', os.cpu_count() or 4))) as pool:
        for seed, folder, (wrong, more) in pool.map(one, seeds):
            count.update(more)
            if wrong:
                mistakes += 1
                print('%d: %s\n   in %s' % (seed, '\n   '.join(wrong[:6]), folder))
            else:
                shutil.rmtree(folder)
    print('%d programs with %d functions, %d names of others that were folded into them, and %d lines in their order files. %d more lines, by chance, have moved something in %d binaries. Mistakes: %d' % (
        count['programs'], count['functions'], count['folded'], count['lines'], count['odd'], count['moved'], mistakes))
    if not mistakes:
        shutil.rmtree(top)
    return 1 if mistakes else 0


if __name__ == '__main__':
    sys.exit(main())
