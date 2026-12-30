#!/usr/bin/env python3
"""names_objc.py [--lanes N] [HEADER...]

The same as `names.py` for Objective-C: says every name with a capital that a header of the iPhone declares, in a source that takes in the header which Xcode writes for Swift code, and lists those
that the finder of dead code calls missing. Such a source is asked for every class, protocol and value that Swift may have declared, so a name of iOS that the finder does not know
is a false alarm. The names are those that Clang lists for a header, and one that no code can say by itself, such as that of a category, does not count. The exit code is 1 when one is missing.

Without a header (`UIKit/UIKit.h`), it goes through all frameworks and the folders of C that people use, 700 headers in a minute or two. It takes the program from $LITTMANN, or from
build/littmann.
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

IN_C = ['objc', 'dispatch', 'os', 'mach', 'mach-o', 'sys', 'libxml', 'simd', 'CommonCrypto', 'net', 'netinet', 'xpc', 'unicode', 'pthread', 'libkern', 'arpa']
# So many names stand in one source, and so often the scan is asked again without those that it has named.
AT_ONCE, ROUNDS = 2000, 6


def clang(folder, name, text, there, *more):
    path = os.path.join(folder, re.sub(r'\W', '_', name) + '.m')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return subprocess.run(['xcrun', 'clang', '-isysroot', there, '-target', 'arm64-apple-ios17.0', '-x', 'objective-c', '-std=gnu17', '-w', '-ferror-limit=0', *more, path], capture_output=True, text=True, errors='replace')


def names_of(folder, header, there):
    """The names with a capital that `header` brings, as far as code can say them."""
    take = f'#import <{header}>\n'
    r = clang(folder, header, take, there, '-fsyntax-only', '-Xclang', '-ast-list')
    # Some take in what is not in the SDK, so nobody can take them in.
    if 'fatal error' in r.stderr:
        return []
    said = {x.strip() for x in r.stdout.splitlines()}
    said = sorted(x for x in said if re.fullmatch(r'[A-Z]\w+', x) and not re.fullmatch(r'[A-Z0-9_]+', x))
    if not said:
        return []
    r = clang(folder, header, take + 'void lg_all(void) {\n' + ''.join(f'(void)sizeof({x});\n' for x in said) + '}\n', there, '-fsyntax-only')
    gone = set(re.findall(r"undeclared identifier '(\w+)'", r.stderr))
    return [x for x in said if x not in gone]


def called_missing(folder, names):
    """Which of `names` littmann does not find in an app."""
    left, out = list(names), []
    for _ in range(ROUNDS):
        body = ''.join(f'    if (a == {x}) {{ }}\n' for x in left)
        project(folder, 'App/LGStart.m', f'#import <UIKit/UIKit.h>\n#import "Case-Swift.h"\n@interface LGStart : NSObject\n@end\n@implementation LGStart\n+ (void)load {{\n    long a = 0;\n{body}}}\n@end\n', 'iOS', '')
        r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--doubts', '--limit', '200'], capture_output=True, text=True, errors='replace')
        if r.returncode:
            sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
        found = {d['path'] for d in json.loads(r.stdout)['doubts'] if d['kind'].startswith('missing')} & set(left)
        if not found:
            break
        out += sorted(found)
        left = [x for x in left if x not in found]
    return out


def main():
    if {'-h', '--help'} & set(sys.argv):
        sys.exit(__doc__)
    lanes = int(sys.argv[sys.argv.index('--lanes') + 1]) if '--lanes' in sys.argv else 4
    headers = [a for i, a in enumerate(sys.argv) if i and not a.startswith('--') and sys.argv[i - 1] != '--lanes']
    there = sdk('iphoneos')
    if not headers:
        frameworks = sorted(os.path.basename(x)[:-len('.framework')] for x in glob.glob(there + '/System/Library/Frameworks/*.framework'))
        headers = [f'{x}/{x}.h' for x in frameworks if os.path.exists(f'{there}/System/Library/Frameworks/{x}.framework/Headers/{x}.h')]
        headers += [os.path.relpath(x, there + '/usr/include') for d in ['', *IN_C] for x in sorted(glob.glob(os.path.join(there, 'usr/include', d, '*.h')))]
    with tempfile.TemporaryDirectory(prefix='names-objc-') as own, concurrent.futures.ThreadPoolExecutor(lanes) as pool:
        where = {}
        for header, names in zip(headers, pool.map(lambda h: names_of(own, h, there), headers)):
            for x in names:
                where.setdefault(x, header)
        every = sorted(where)
        parts = [every[i:i + AT_ONCE] for i in range(0, len(every), AT_ONCE)]
        missing = [x for some in pool.map(lambda p: called_missing(os.path.join(own, f'app{p[0]}'), p[1]), enumerate(parts)) for x in some]
    for x in missing:
        print(f'{x} ({where[x]})')
    print(f'{len(every)} names of {len(headers)} headers, and {len(missing)} of them are called missing')
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main()
