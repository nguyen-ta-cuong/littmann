#!/usr/bin/env python3
"""asked.py [--lanes N] [MODULE...]

Gives every method and every property that a protocol of iOS asks for to a class that says nothing about that protocol, under the name that Swift has for it, and lists those that the finder of
dead code calls certain. There may be none: a type can get a protocol in more ways than anybody can list, and iOS then asks for something that no search sees. The names are what
`swift-synthesize-interface` of Xcode prints for a framework and all that is below it, so they are those that Swift makes of a selector or a property, and those that only the notes of a
framework give. The exit code is 1 when one of them is certain.

Without a module, it goes through all frameworks of the SDK, some 3,200 names in a minute or two. What Xcode prints, 60 MB, stays in the folder for temporary files for the next time. It takes the
program from $LITTMANN, or from build/littmann.
"""
import concurrent.futures
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

from conditions import LITTMANN, project, sdk
from names import quoted

PROTOCOL = re.compile(r'^(?:@\S+\s+)*(?:public|open)\s+protocol\s+(\w+)')
PART = re.compile(r'^\s+(?:@[\w.]+(?:\([^)]*\))?\s+)*(?:(?:optional|static|class|mutating|nonisolated|weak|unowned\S*)\s+)*(func|var)\s+`?(\w+)`?')


def interface(folder, module, there, cache):
    """What Swift sees of `module`, as Xcode shows it."""
    path = os.path.join(folder, module + '.swift')
    if not os.path.exists(path):
        # Only a target as new as the SDK has all that is in there.
        with open(there + '/SDKSettings.json', encoding='utf-8') as f:
            version = json.load(f)['Version']
        r = subprocess.run(['xcrun', 'swift-synthesize-interface', '-module-name', module, '-include-submodules', '-sdk', there, '-target', f'arm64-apple-ios{version}', '-F', there + '/System/Library/SubFrameworks', '-module-cache-path', cache], capture_output=True, text=True, errors='replace')
        with open(path + '.part', 'w', encoding='utf-8') as f:
            f.write(r.stdout)
        os.replace(path + '.part', path)
    with open(path, encoding='utf-8') as f:
        return f.read()


def asked_in(text):
    """What the protocols in it ask for: whether it is a function, its name, and the protocol."""
    around = None
    for line in re.sub(r'(?s)/\*.*?\*/', '', text).splitlines():
        line = line.split(' //')[0]
        begins = PROTOCOL.match(line)
        if begins:
            around = begins.group(1)
        part = PART.match(line) if around else None
        if part and part.group(2) not in ('init', 'subscript', 'self'):
            yield part.group(1) == 'func', part.group(2), around
        if line.startswith('}') or begins and '{' in line and line.count('{') == line.count('}'):
            around = None


def certain(folder, names):
    """The places of those of `names` that littmann calls certain."""
    code = ['import UIKit', 'import SwiftUI']
    code += [f'final class LGHas{i} {{ {f"func {quoted(name)}(_ zq: Int) {{}}" if is_function else f"var {quoted(name)}: Int {{ 0 }}"} }}' for i, (is_function, name) in enumerate(names)]
    # Something uses each of the classes, and one member that no protocol asks for has to be certain, or this proves nothing.
    code += ['final class LGProof { func zqNobody(_ zq: Int) {} }', 'func useAll() {', '    _ = LGProof()', *(f'    _ = LGHas{i}()' for i in range(len(names))), '}', '']
    project(folder, 'App/All.swift', '\n'.join(code), 'iOS', '')
    with open(os.path.join(folder, 'App', 'App.swift'), 'w', encoding='utf-8') as f:
        f.write('import SwiftUI\n@main struct Main: App {\n    init() { useAll() }\n    var body: some Scene { WindowGroup { Text("a") } }\n}\n')
    said, cursor = [], None
    while True:
        r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--confidence', 'high', '--limit', '200', *(['--cursor', cursor] if cursor else [])], capture_output=True, text=True, errors='replace')
        if r.returncode:
            sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
        page = json.loads(r.stdout)
        said += [row['name'] for row in page['rows']]
        cursor = page.get('next_cursor')
        if not cursor:
            break
    if not any(x.startswith('LGProof.') for x in said):
        sys.exit('nothing is certain in this project, not even what nobody can ask for, so this proves nothing')
    return sorted(int(x.group(1)) for x in (re.match(r'LGHas(\d+)\.', name) for name in said) if x)


def main():
    if {'-h', '--help'} & set(sys.argv):
        sys.exit(__doc__)
    lanes = int(sys.argv[sys.argv.index('--lanes') + 1]) if '--lanes' in sys.argv else 4
    modules = [a for i, a in enumerate(sys.argv) if i and not a.startswith('--') and sys.argv[i - 1] != '--lanes']
    there = sdk('iphoneos')
    modules = modules or sorted({os.path.basename(x)[:-len('.framework')] for x in glob.glob(there + '/System/Library/*Frameworks/*.framework') if '/PrivateFrameworks/' not in x})
    kept = os.path.join(tempfile.gettempdir(), 'littmann-interfaces-' + os.path.basename(there))
    os.makedirs(kept, exist_ok=True)
    asked = {}
    with tempfile.TemporaryDirectory(prefix='asked-') as own, concurrent.futures.ThreadPoolExecutor(lanes) as pool:
        for module, text in zip(modules, pool.map(lambda m: interface(kept, m, there, os.path.join(own, 'modules')), modules)):
            for is_function, name, around in asked_in(text):
                asked.setdefault((is_function, name), f'{around} in {module}')
        names = sorted(asked)
        wrong = [names[i] for i in certain(os.path.join(own, 'app'), names)] if names else []
    for x in wrong:
        print(f'{x[1]}{"()" if x[0] else ""} ({asked[x]})')
    print(f'{len(names)} names that protocols of {len(modules)} modules ask for, and {len(wrong)} of them are certain')
    sys.exit(1 if wrong else 0)


if __name__ == '__main__':
    main()
