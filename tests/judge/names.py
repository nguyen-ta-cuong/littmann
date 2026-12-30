#!/usr/bin/env python3
"""names.py [--system NAME] [--lanes N] [--beside] [MODULE...]

Says every name that a module of iOS has, in an app that imports this module alone, and lists those that the finder of dead code calls missing: types, functions and values,
what is behind a type, what is behind a value, and the labels of initializers, functions and cases. The names are those of the symbol graph that the compiler makes of a module, and one that
swiftc does not take in such an app does not count. Every other one in the list is a mistake: an app that says it builds, and it would lose all certain entries of a target. The exit code is 1
when there was one that is not known.

Without a module, it goes through all frameworks of the SDK and the modules of C that people use, 333 of them with 225,000 names, in about five minutes with four lanes (`--lanes 4`). The
symbol graphs, half a gigabyte, stay in the folder for temporary files for the next time. With --beside, there is a module beside the code that keeps types to itself, called like all those of
the module and with nothing of what these have: none of them says anything about what the code means.

With --system, the app is one for macOS, watchOS, tvOS or visionOS. It takes the program from $LITTMANN, or from build/littmann.
"""
import concurrent.futures
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from conditions import LITTMANN, SYSTEMS, project, sdk

# For which system the symbol graphs are made: the newest one, so that nothing is left out for being new.
NEWEST = {'iOS': 'arm64-apple-ios{}', 'macOS': 'arm64-apple-macosx{}', 'watchOS': 'arm64_32-apple-watchos{}', 'tvOS': 'arm64-apple-tvos{}', 'visionOS': 'arm64-apple-xros{}'}
IN_C = ['CommonCrypto', 'Compression', 'Darwin', 'Dispatch', 'MachO', 'ObjectiveC', 'SQLite3', 'Synchronization', 'System', 'XPC', 'dnssd', 'libxml2', 'notify', 'os', 'simd', 'zlib', 'Swift', '_Concurrency', 'Observation', 'RegexBuilder']
WORDS = set('Any Protocol Self Type as associatedtype break case catch class continue default defer deinit do else enum extension fallthrough false fileprivate for func guard if import in init inout internal is let nil open operator private protocol public repeat rethrows return self static struct subscript super switch throw throws true try typealias var where while'.split())
KINDS = ('Types', 'Members', 'Labels', 'Calls', 'Inside', 'Handed')
# The scan names a dozen of what is missing one by one, so it is asked again without these.
ROUNDS = 12


def is_name(x):
    return re.fullmatch(r'[A-Za-z_]\w*', x) is not None


def quoted(x):
    return f'`{x}`' if x in WORDS else x


def symbols(folder, system):
    """The kind and the full name of everything in the symbol graphs in `folder` that is there for an app of today."""
    for path in sorted(glob.glob(os.path.join(folder, '*.json'))):
        with open(path, encoding='utf-8') as f:
            graph = json.load(f)
        for s in graph['symbols']:
            gone = any((a.get('domain') in (system, '*', None, 'swift') and (a.get('isUnconditionallyUnavailable') or 'obsoleted' in a)) or a.get('domain') == 'swift language mode' for a in s.get('availability', []))
            if not gone:
                yield s['kind']['identifier'].replace('swift.', ''), s['pathComponents']


def lines(folder, system):
    """By kind, a line of code for each name, with the name, and with a function that asks swiftc for the same. In the app, a value is an `Int`, since the finder follows no types. The compiler
    has to hear whose name it is."""
    out = {k: {} for k in KINDS}
    all_of = list(symbols(folder, system))
    kinds = {'.'.join(path): kind for kind, path in all_of}
    for kind, path in all_of:
        base = path[-1].split('(')[0]
        around = path[:-1]
        if not is_name(base) or not all(is_name(x) for x in around):
            continue
        whole, owner = '.'.join(path), '.'.join(around)
        labels = [x for x in path[-1][path[-1].find('(') + 1:-1].split(':') if x and x != '_' and is_name(x)] if '(' in path[-1] else []
        value = f'<T: {owner}>(v: T)' if kinds.get(owner) == 'protocol' else f'(v: {owner})'

        def add(sort, name, code, head='(v: Int)', proof=None):
            out[sort][name] = (code, head, proof or code)

        if kind in ('class', 'struct', 'enum', 'protocol', 'typealias', 'actor'):
            add('Types', whole, f'let v: {whole}? = nil')
        elif kind in ('type.property', 'type.method', 'enum.case') and around:
            add('Members', f'{around[-1]}.{base}', f'_ = {owner}.{quoted(base)}')
        elif kind == 'init' and around:
            for label in labels:
                if not label[0].isupper():
                    add('Labels', f'{around[-1]}({label}:)', f'_ = {owner}({quoted(label)}: v)')
        elif kind == 'func':
            add('Calls', base, f'{base}()')
        elif kind == 'var':
            add('Calls', base, f'use({base})')
        elif kind in ('property', 'method') and around:
            add('Inside', base, f'_ = v.{quoted(base)}', value)
        if kind == 'func' or kind in ('method', 'type.method', 'enum.case') and around:
            for label in labels:
                call = f'{quoted(base)}({quoted(label)}: 1)'
                add('Handed', f'{base}({label}:)', f'_ = {"" if kind == "func" else "v."}{call}', value if kind == 'method' else '()', f'_ = {"" if kind == "func" else "v." if kind == "method" else owner + "."}{call}')
    return out


def called_missing(folder, module, some, system, beside):
    """Which of the names in `some`, a kind with its lines, littmann does not find in an app that imports `module`."""
    said = {k: dict(v) for k, v in some.items()}
    out = []
    for _ in range(ROUNDS):
        project(folder, 'App/More.swift', '', system, '')
        if beside:
            os.makedirs(os.path.join(folder, 'Kit', 'Sources', 'Kit'), exist_ok=True)
            with open(os.path.join(folder, 'Kit', 'Package.swift'), 'w', encoding='utf-8') as f:
                f.write('// swift-tools-version:5.9\nimport PackageDescription\nlet package = Package(name: "Kit", products: [.library(name: "Kit", targets: ["Kit"])], targets: [.target(name: "Kit")])\n')
            with open(os.path.join(folder, 'Kit', 'Sources', 'Kit', 'Kit.swift'), 'w', encoding='utf-8') as f:
                f.write(''.join(f'final class {quoted(x)} {{ init(only9: Int) {{}} }}\n' for x in some['Types'] if is_name(x)))
        order = {}
        for kind, all_of in said.items():
            order[kind] = list(all_of)
            with open(os.path.join(folder, 'App', f'{kind}.swift'), 'w', encoding='utf-8') as f:
                f.write(f'import {module}\n\nstruct Says{kind} {{\n' + ''.join(f'  func t{i}(v: Int) {{ {all_of[name][0]} }}\n' for i, name in enumerate(order[kind])) + '}\n')
        r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--doubts', '--limit', '200'], capture_output=True, text=True, errors='replace')
        if r.returncode:
            sys.exit(f'littmann ended with {r.returncode} for {module}: {r.stderr[:400]}')
        found = 0
        for d in json.loads(r.stdout)['doubts']:
            at = re.match(r'App/(\w+)\.swift:(\d+) ', d['text'])
            if not d['kind'].startswith('missing') or not at:
                continue
            name = order[at.group(1)][int(at.group(2)) - 4]
            if said[at.group(1)].pop(name, None) is not None:
                out.append((at.group(1), name, some[at.group(1)][name]))
                found += 1
        if not found:
            break
    return out


def real(folder, module, some, there, target):
    """Those among them that swiftc knows: an app that says one of these builds."""
    if not some:
        return some
    path = os.path.join(folder, 'proof.swift')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'import {module}\n' + ''.join(f'func t{i}{head} {{ {proof} }}\n' for i, (_, _, (_, head, proof)) in enumerate(some)))
    r = subprocess.run(['xcrun', 'swiftc', '-typecheck', '-parse-as-library', '-swift-version', '5', '-sdk', there, '-target', target, '-module-cache-path', os.path.join(folder, 'modules'), '-Xfrontend', '-typo-correction-limit', '-Xfrontend', '0', path], capture_output=True, text=True, errors='replace')
    unknown = set()
    for line in r.stderr.splitlines():
        said = re.search(r'proof\.swift:(\d+):\d+: error: (.*)', line)
        # A label that is only written another way says so by both spellings.
        both = re.search(r"have '(\w+):.*?expected '(\w+):", said.group(2)) if said else None
        # And a generic type needs its arguments, `Just<Int>`, where nothing else says them.
        is_open = said and some[int(said.group(1)) - 2][0] == 'Types' and re.search(r'requires arguments in|could not be inferred', said.group(2))
        if said and (is_open or re.search(r'renamed|unavailable|cannot find|has no member|no type named|not a member type|obsolete|only available', said.group(2)) or both and both.group(1) != both.group(2) and both.group(1).lower() == both.group(2).lower()):
            unknown.add(int(said.group(1)) - 2)
    return [x for i, x in enumerate(some) if i not in unknown]


def judge(module, system, graphs, there, target, beside):
    folder = os.path.join(graphs, module)
    if not glob.glob(os.path.join(folder, '*.json')):
        os.makedirs(folder, exist_ok=True)
        subprocess.run(['xcrun', 'swift-symbolgraph-extract', '-module-name', module, '-target', target, '-sdk', there, '-minimum-access-level', 'public', '-output-dir', folder], capture_output=True)
    some = lines(folder, system)
    count = sum(len(x) for x in some.values())
    if not count:
        return module, 0, []
    with tempfile.TemporaryDirectory(prefix='names-') as own:
        return module, count, real(own, module, called_missing(os.path.join(own, 'app'), module, some, system, beside), there, target)


# What the finder does not know, and never will: `Category` of Objective-C, since people call something of their own that, and types of `Darwin` that a macro declares, so that no header says their
# names in a way that anybody could read.
KNOWN = re.compile(r'(?:Category|virtual_memory_guard_exception_code_t|timeval32|cryptex_auth_type_t|graftdmg_type_t)\b')


def main():
    if {'-h', '--help'} & set(sys.argv):
        sys.exit(__doc__)
    options = {a: sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a in ('--system', '--lanes')}
    modules = [a for i, a in enumerate(sys.argv) if i and not a.startswith('--') and sys.argv[i - 1] not in ('--system', '--lanes')]
    system = options.get('--system', 'iOS')
    if system not in NEWEST:
        sys.exit(__doc__)
    there = sdk(SYSTEMS[system][0][0][0])
    version = re.search(r'(\d+)\.\d+(?:\.\d+)?\.sdk$', os.path.realpath(there))
    target = NEWEST[system].format(f'{version.group(1)}.0' if version else '26.0')
    # An overlay such as _MapKit_SwiftUI is nothing that anybody imports.
    modules = modules or sorted({os.path.basename(x)[:-len('.framework')] for x in glob.glob(there + '/System/Library/Frameworks/*.framework') if os.path.isdir(x + '/Modules')} - {'Matter'}) + IN_C
    graphs = os.path.join(tempfile.gettempdir(), 'littmann-names', os.path.basename(os.path.realpath(there)))
    if shutil.disk_usage(tempfile.gettempdir()).free < 2_000_000_000:
        sys.exit('The symbol graphs need two gigabytes of free space')
    mistakes = total = known = 0
    with concurrent.futures.ThreadPoolExecutor(int(options.get('--lanes', '3'))) as pool:
        for module, count, some in pool.map(lambda m: judge(m, system, graphs, there, target, '--beside' in sys.argv), modules):
            total += count
            new = [x for x in some if not KNOWN.match(x[1])]
            known += len(some) - len(new)
            mistakes += len(new)
            for kind, name, (code, _, _) in new:
                print(f'{module}: {name} ({kind.lower()}): {code}', flush=True)
    print(f'{system}: {total} names of {len(modules)} modules, and {mistakes} of them are called missing' + (f', besides {known} that are known (KNOWN)' if known else ''))
    sys.exit(1 if mistakes else 0)


if __name__ == '__main__':
    main()
