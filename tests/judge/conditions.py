#!/usr/bin/env python3
"""conditions.py [--headers] [--words] [--all] [--system NAME] [--as NAME] FOLDER [FOLDER...]

Compares what the finder of dead code makes of a condition with what the compilers do. It takes every different `#if`, `#ifdef`,
`#ifndef` and `#elseif` out of the sources in Swift and in Objective-C in the folders, such as clones of public repositories. Clang and swiftc say
for an app for a phone and for the simulator, with DEBUG and without it, whether it has what stands behind each of them, and what stands behind the
`#else`. And littmann says whether an app can have it: a class that nobody declares is only missed there when it can.

- A branch that a build has and that littmann leaves out is a mistake: when a source is not here whose name only stands there, nobody hears of it, and
  what only that source uses is called certain. The exit code is 1 when there was one.
- One that no build has and that littmann leaves in is none. What nobody can work out leaves nothing out, and then an old class behind it is called
  missing. They are counted, and listed with --all.

With --system, the app is one for macOS, watchOS, tvOS, visionOS or macCatalyst. With --as, it is not built like most apps today: `old` has C99
without modules or automatic reference counting, Swift 4.2, and DEBUG for C alone, `new` has Swift 6, C17, and DEBUG for Swift alone, and `c++` has its
Objective-C in .mm files. A flag of somebody's own is not set here, neither for the compilers nor for littmann. With --headers, headers and sources of C
are asked as well, and with --words all that littmann knows by its name, whether anybody asks for it or not, and the headers that the compiler of C and the
frameworks of the SDK have: that needs no folder. What depends on the files of a project is another judge's: which headers a source gets (`headers.py`).

It takes the program from $LITTMANN, or from build/littmann. The sources of 45 repositories take a minute, their headers ten minutes more, and the words three.
"""
import collections
import concurrent.futures
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann')
OLDEST = '15.0'
LANES = 4
# The scan names a dozen of what is missing one by one, and counts the rest.
AT_ONCE = 10
IN_C = re.compile(r'^[ \t]*#[ \t]*(if|ifdef|ifndef|elif)\b(.*)$', re.M)
IN_SWIFT = re.compile(r'^[ \t]*#(if|elseif)\b(.*)$', re.M)


def conditions(folders, endings, pattern):
    """All different conditions in the files with these endings, each with how often it is there."""
    out = collections.Counter()
    for folder in folders:
        for place, inner, files in os.walk(folder):
            inner[:] = [x for x in inner if x not in ('.git', 'node_modules', '.build')]
            for name in files:
                if not name.endswith(endings):
                    continue
                try:
                    with open(os.path.join(place, name), encoding='utf-8', errors='replace') as f:
                        text = f.read()
                except OSError:
                    continue
                if pattern is IN_C:
                    text = re.sub(r'\\\r?\n', ' ', text)
                for word, rest in pattern.findall(text):
                    said = re.sub(r'//.*', '', re.sub(r'/\*.*?\*/', ' ', rest)).strip()
                    # Which headers are there depends on the project.
                    if said and '__has_include' not in said:
                        out[('if ' if word in ('elif', 'elseif') else word + ' ') + said] += 1
    return out


def words_of_ours():
    """What `core/parsers/conditions.blood` has lists of, each word and each name in every form that can be asked: for C, and for Swift."""
    with open(os.path.join(ROOT, 'core', 'parsers', 'conditions.blood'), encoding='utf-8') as f:
        lists = {name: re.findall(r'"([^"]+)"', body) for name, body in re.findall(r'^priv const (\w+): \[[^\n]*?\] = \[(.*?)\]\n', f.read(), re.M | re.S)}
    c, swift = collections.Counter(), collections.Counter()
    for name in ('ALWAYS', 'NOTHING', 'NOWHERE', 'OF_THE_CHIP', 'OF_AN_OLD_MAC', 'OF_OTHER_CHIPS', 'IN_THE_SDK', 'IN_UIKIT', 'VERSIONS', 'SYSTEMS', 'SIMULATOR'):
        for word in lists[name]:
            if not word.startswith('__has') and re.fullmatch(r'[A-Za-z_]\w*', word):
                for form in ('ifdef {}', 'if {}', 'if {} == 1', 'if defined({}) && !{}'):
                    c[form.format(word, word)] += 1
    for word in ('DEBUG NDEBUG __OPTIMIZE__ __cplusplus __GNUC_MINOR__ __EXCEPTIONS __SSE2__ __AVX2__ _LIBCPP_VERSION NS_BLOCK_ASSERTIONS TARGET_OS_IPHONE TARGET_OS_IOS TARGET_OS_EMBEDDED TARGET_RT_BIG_ENDIAN '
                 '__ILP32__ __ARM64_ARCH_8_32__ __GNUG__ __cpp_lambdas __cpp_exceptions __SIZEOF_POINTER__ __STRICT_ANSI__ __INT_MAX__ __ARM_FEATURE_CRC32 OBJC_BOOL_IS_CHAR NULL MIN M_PI SQLITE_VERSION_NUMBER').split():
        c.update([f'ifdef {word}', f'if {word}', f'if {word} == 0'])
    for word, numbers in (('__STDC_VERSION__', (199901, 201112, 201710)), ('__cplusplus', (199711, 201103, 202002)), ('__ARM_ARCH', (7, 8, 9)), ('__GNUC__', (3, 4, 5)), ('__clang_major__', (9, 15)), ('MAC_OS_X_VERSION_MAX_ALLOWED', (1060, 101500)), ('MAC_OS_X_VERSION_MIN_REQUIRED', (1040, 1060)),
                          *((w, (90000, 130000, 260000)) for w in ('__IPHONE_OS_VERSION_MAX_ALLOWED', '__IPHONE_OS_VERSION_MIN_REQUIRED', '__MAC_OS_X_VERSION_MIN_REQUIRED', '__WATCH_OS_VERSION_MIN_REQUIRED'))):
        c.update(f'if {word} {sign} {n}' for n in numbers for sign in ('>=', '<', '=='))
    for name in lists['FEATURES'] + ['objc_arc', 'address_sanitizer', 'cxx_exceptions', 'nothing_at_all']:
        c.update([f'if __has_feature({name})', f'if __has_extension({name})'])
    c.update(f'if __has_attribute({name})' for name in lists['ATTRIBUTES'] + ['objc_direct', 'ns_error_domain', 'swift_name'])
    c.update(f'if __has_include({name})' for name in ('<UIKit/UIKit.h>', '<AppKit/AppKit.h>', '<WatchKit/WatchKit.h>', '<Foundation/Foundation.h>', '"sqlite3.h"', '<stdatomic.h>', '<Nothing/Nothing.h>', '"Nothing.h"', '<UIKit/Nothing.h>'))
    for name in lists['OF_SWIFT'] + lists['OF_SWIFT_6'] + lists['OF_NEWER_SWIFT'] + ['BuiltinSelect', 'ExistentialAny', 'Embedded', 'NothingAtAll']:
        swift.update([f'if hasFeature({name})', f'if ${name}'])
    swift.update(f'if hasAttribute({name})' for name in lists['ATTRIBUTES_OF_SWIFT'] + lists['ATTRIBUTES_OF_NEWER'] + ['nothingAtAll'])
    swift.update(f'if canImport({name})' for name in lists['OF_IOS'] + lists['NEWER_OF_IOS'] + lists['NOT_OF_IOS'] + ['WatchKit', 'TVUIKit', 'IOKit', 'NothingAtAll', 'UIKit.UIGestureRecognizerSubclass', 'UIKit.Nothing', 'os.log', 'NothingAtAll.Part'])
    swift.update(f'if {call}({name})' for call, names in {
        'arch': 'arm64 arm64_32 arm64e x86_64 i386 arm armv7k', 'os': 'iOS macOS OSX watchOS tvOS visionOS xrOS Linux Windows', 'targetEnvironment': 'simulator macCatalyst', '_endian': 'little big', '_pointerBitWidth': '_32 _64', '_runtime': '_ObjC _Native _multithreaded',
        'objectFormat': 'MachO ELF COFF', '_ptrauth': '_arm64e', '_hasAtomicBitWidth': '_32 _64 _128', 'swift': '>=4.2 >=5.0 >=5.9 >=5.10 >=6.0 >=6.2 <5.0', 'compiler': '>=5.9 >=6.0 >=6.2 <6.0 >=99'}.items() for name in names.split())
    return c, swift


def headers_there(system):
    """Whether each header is there that the compiler of C has itself, and three of each framework in the SDK, with one in each that nobody has."""
    own = subprocess.run(['xcrun', 'clang', '-print-resource-dir'], capture_output=True, text=True, check=True).stdout.strip() + '/include'
    names = sorted(x for x in os.listdir(own) if x.endswith('.h')) + ['sanitizer/asan_interface.h', 'profile/InstrProfData.inc', 'swift/bridging', 'stdnothing.h']
    for there in dict.fromkeys(sdk(name) for name, _ in SYSTEMS[system][0]):
        for path in sorted(glob.glob(f'{there}/System/Library/*Frameworks/*.framework')):
            kit = os.path.basename(path)[:-len('.framework')]
            if '/PrivateFrameworks/' not in path:
                names += [f'{kit}/{os.path.basename(x)}' for x in sorted(glob.glob(path + '/Headers/*.h'))[:3]] + [f'{kit}/LGNothing.h']
    return collections.Counter(f'if __has_include(<{x}>)' for x in dict.fromkeys(names))


def branch(item, body):
    """The lines that have `body` behind a condition, or behind the `#else` of it."""
    said, is_other = item
    return f'#{said}\n#else\n{body}\n#endif\n' if is_other else f'#{said}\n{body}\n#endif\n'


def sdk(name):
    return subprocess.run(['xcrun', '--sdk', name, '--show-sdk-path'], capture_output=True, text=True, check=True).stdout.strip()


# By system: what an app for it is compiled for, with which SDK, what Xcode has in its settings, and what its code takes in. One of the simulators is that of an old Mac.
SYSTEMS = {
    'iOS': ((('iphoneos', f'arm64-apple-ios{OLDEST}'), ('iphonesimulator', f'arm64-apple-ios{OLDEST}-simulator'), ('iphonesimulator', f'x86_64-apple-ios{OLDEST}-simulator')), {'SDKROOT': 'iphoneos', 'IPHONEOS_DEPLOYMENT_TARGET': OLDEST}, 'UIKit/UIKit.h'),
    'macOS': ((('macosx', 'arm64-apple-macos13.0'), ('macosx', 'x86_64-apple-macos13.0')), {'SDKROOT': 'macosx', 'MACOSX_DEPLOYMENT_TARGET': '13.0'}, 'AppKit/AppKit.h'),
    'watchOS': ((('watchos', 'arm64_32-apple-watchos10.0'), ('watchos', 'arm64-apple-watchos26.0'), ('watchsimulator', 'arm64-apple-watchos10.0-simulator')), {'SDKROOT': 'watchos', 'WATCHOS_DEPLOYMENT_TARGET': '10.0'}, 'WatchKit/WatchKit.h'),
    'tvOS': ((('appletvos', 'arm64-apple-tvos17.0'), ('appletvsimulator', 'arm64-apple-tvos17.0-simulator')), {'SDKROOT': 'appletvos', 'TVOS_DEPLOYMENT_TARGET': '17.0'}, 'UIKit/UIKit.h'),
    'visionOS': ((('xros', 'arm64-apple-xros1.0'), ('xrsimulator', 'arm64-apple-xros1.0-simulator')), {'SDKROOT': 'xros', 'XROS_DEPLOYMENT_TARGET': '1.0'}, 'UIKit/UIKit.h'),
    'macCatalyst': ((('macosx', f'arm64-apple-ios{OLDEST}-macabi'),), {'SDKROOT': 'iphoneos', 'IPHONEOS_DEPLOYMENT_TARGET': OLDEST, 'SUPPORTS_MACCATALYST': 'YES'}, 'UIKit/UIKit.h'),
}


# How an app is built: the flags for Clang with the ending of its sources, those for swiftc, which of both have DEBUG in one of two builds, and what Xcode has in its settings for all of that.
WAYS = {
    '': (('-x', 'objective-c', '-fobjc-arc', '-fmodules'), '.m', ('-swift-version', '5'), (True, True), {'CLANG_ENABLE_OBJC_ARC': 'YES', 'CLANG_ENABLE_MODULES': 'YES', 'SWIFT_VERSION': '5.0'}),
    'old': (('-x', 'objective-c', '-fno-objc-arc', '-std=gnu99'), '.m', ('-swift-version', '4.2'), (True, False), {'CLANG_ENABLE_OBJC_ARC': 'NO', 'CLANG_ENABLE_MODULES': 'NO', 'GCC_C_LANGUAGE_STANDARD': 'gnu99', 'SWIFT_VERSION': '4.2'}),
    'new': (('-x', 'objective-c', '-fobjc-arc', '-fmodules', '-std=gnu17'), '.m', ('-swift-version', '6'), (False, True), {'CLANG_ENABLE_OBJC_ARC': 'YES', 'CLANG_ENABLE_MODULES': 'YES', 'GCC_C_LANGUAGE_STANDARD': 'gnu17', 'SWIFT_VERSION': '6.0'}),
    'c++': (('-x', 'objective-c++', '-fobjc-arc', '-fmodules'), '.mm', ('-swift-version', '5'), (True, True), {'CLANG_ENABLE_OBJC_ARC': 'YES', 'CLANG_ENABLE_MODULES': 'YES', 'SWIFT_VERSION': '5.0'}),
}


def builds(system, way, in_swift):
    for name, target in SYSTEMS[system][0]:
        for debug in (False, True):
            yield target, sdk(name), debug and WAYS[way][3][1 if in_swift else 0], SYSTEMS[system][2], way


def beside(there, target, option):
    """Where an app for the Mac that comes from iOS has its frameworks."""
    return [option, there + '/System/iOSSupport/System/Library/Frameworks'] if target.endswith('-macabi') else []


def clang(folder, some, build):
    """Which of `some` hold in `build`, by their places, or nothing when Clang does not take one of them."""
    target, there, debug, first, way = build
    path = os.path.join(folder, 'all' + WAYS[way][1])
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'#import <{first}>\n#include <sqlite3.h>\n' + ''.join(branch(x, f'LGYES_{i}') for i, x in enumerate(some)))
    r = subprocess.run(['xcrun', 'clang', '-E', '-P', *WAYS[way][0], '-Wno-everything', '-target', target, '-isysroot', there, *beside(there, target, '-iframework'), *(['-DDEBUG=1'] if debug else []), path], capture_output=True, text=True, errors='replace')
    return None if r.returncode else {int(x) for x in re.findall(r'LGYES_(\d+)', r.stdout)}


def swiftc(folder, some, build):
    """The same for Swift."""
    target, there, debug, _, way = build
    path = os.path.join(folder, 'all.swift')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(''.join(branch(x, f'#warning("LGYES_{i}")') for i, x in enumerate(some)))
    r = subprocess.run(['xcrun', 'swiftc', '-typecheck', *WAYS[way][2], '-target', target, '-sdk', there, *beside(there, target, '-Fsystem'), *(['-D', 'DEBUG'] if debug else []), path], capture_output=True, text=True, errors='replace')
    return None if r.returncode else {int(x) for x in re.findall(r'warning: LGYES_(\d+)', r.stderr)}


def taken(folder, some, build, compiler):
    """Those of `some` that the compiler takes."""
    if not some or compiler(folder, some, build) is not None:
        return some
    if len(some) == 1:
        return []
    half = len(some) // 2
    return taken(folder, some[:half], build, compiler) + taken(folder, some[half:], build, compiler)


def quoted(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def project(folder, name, source, system, way):
    """An app for `system` that takes everything in its folder, with `source` in it, and with DEBUG in one of its two configurations, built that `way`."""
    os.makedirs(os.path.join(folder, 'App'), exist_ok=True)
    os.makedirs(os.path.join(folder, 'Case.xcodeproj'), exist_ok=True)
    for path, text in (('App/App.swift', 'import SwiftUI\n@main struct Main: App { var body: some Scene { WindowGroup { Text("a") } } }\n'), (name, source)):
        with open(os.path.join(folder, path), 'w', encoding='utf-8') as f:
            f.write(text)
    same = {**WAYS[way][4], **SYSTEMS[system][1]}
    debug = {key: said for key, said, is_on in (('GCC_PREPROCESSOR_DEFINITIONS', 'DEBUG=1', WAYS[way][3][0]), ('SWIFT_ACTIVE_COMPILATION_CONDITIONS', 'DEBUG', WAYS[way][3][1])) if is_on}
    objects = {
        'P': '{isa = PBXProject; buildConfigurationList = L; mainGroup = G; targets = (T);}',
        'G': '{isa = PBXGroup; children = (F); sourceTree = "<group>";}',
        'F': '{isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>";}',
        'L': '{isa = XCConfigurationList; buildConfigurations = (C0, C1); defaultConfigurationName = Release;}',
        'R': '{isa = PBXFileReference; path = Case.app; sourceTree = BUILT_PRODUCTS_DIR; explicitFileType = wrapper.application;}',
        'S': '{isa = PBXSourcesBuildPhase; files = ();}',
        'T': '{isa = PBXNativeTarget; name = Case; productType = "com.apple.product-type.application"; buildConfigurationList = L; buildPhases = (S); dependencies = (); fileSystemSynchronizedGroups = (F); productReference = R;}',
    }
    for i, (config, more) in enumerate((('Debug', debug), ('Release', {}))):
        objects[f'C{i}'] = '{isa = XCBuildConfiguration; name = %s; buildSettings = {%s};}' % (config, ' '.join(f'{k} = {quoted(v)};' for k, v in {**same, **more}.items()))
    with open(os.path.join(folder, 'Case.xcodeproj', 'project.pbxproj'), 'w', encoding='utf-8') as f:
        f.write('// !$*UTF8*$!\n{archiveVersion = 1; classes = {}; objectVersion = 77; objects = {\n' + '\n'.join(f'{k} = {v};' for k, v in objects.items()) + '\n}; rootObject = P;}\n')


def possible(folder, some, in_swift, system, way):
    """Which of `some` littmann leaves in, by their places."""
    if in_swift:
        project(folder, 'App/More.swift', 'import Foundation\n' + ''.join(branch(x, f'let a{i} = LGGone{i}.value') for i, x in enumerate(some)), system, way)
    else:
        body = ''.join(branch(x, f'[LGGone{i} show];') for i, x in enumerate(some))
        for name in os.listdir(os.path.join(folder, 'App')) if os.path.isdir(os.path.join(folder, 'App')) else ():
            os.remove(os.path.join(folder, 'App', name))
        project(folder, 'App/LGCart' + WAYS[way][1], f'#import <{SYSTEMS[system][2]}>\n#include <sqlite3.h>\n@interface LGCart : NSObject\n@end\n@implementation LGCart\n+ (void)load {{\n{body}}}\n@end\n', system, way)
    r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--doubts', '--limit', '200'], capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
    missing = {d['path'] for d in json.loads(r.stdout)['doubts']}
    return {i for i in range(len(some)) if f'LGGone{i}' in missing}


def compare(count, compiler, in_swift, show_all, system, way):
    """Has both judge all conditions in `count`, and answers how many were left out that a build has."""
    with tempfile.TemporaryDirectory(prefix='conditions-') as folder:
        all_builds = list(builds(system, way, in_swift))
        every = [(c, is_other) for c, _ in taken(folder, [(c, False) for c in sorted(count)], all_builds[0], compiler) for is_other in (False, True)]
        real = set()
        for build in all_builds:
            real |= compiler(folder, every, build) or set()

        def lane(k):
            out = set()
            for at in range(k * AT_ONCE, len(every), LANES * AT_ONCE):
                out |= {at + i for i in possible(os.path.join(folder, f'lane{k}'), every[at:at + AT_ONCE], in_swift, system, way)}
            return out
        with concurrent.futures.ThreadPoolExecutor(LANES) as pool:
            kept = set().union(*pool.map(lane, range(LANES)))
    lost, more = sorted(real - kept), sorted(kept - real)
    print(f'{system}{" as " + way if way else ""}, {"Swift" if in_swift else "C"}: {len(every) // 2} different conditions with {len(every)} branches. {len(real)} of these are in some build, and {len(lost)} of them are left out. Of the others, {len(more)} are left in.')
    for title, some in (('A build has it, and it is left out:', lost), ('No build has it, and it is left in:', more if show_all else [])):
        if some:
            print(title)
            for i in some:
                print(f'  {count[every[i][0]]:4}  {every[i][0][:180]}{" | else" if every[i][1] else ""}')
    return len(lost)


def option(name, values, otherwise):
    """What comes after `name` on the command line, one of `values`."""
    said = sys.argv[sys.argv.index(name) + 1] if name in sys.argv[:-1] else otherwise
    if said not in values:
        sys.exit(__doc__)
    return said


def main():
    system, way = option('--system', SYSTEMS, 'iOS'), option('--as', WAYS, '')
    folders = [a for i, a in enumerate(sys.argv) if i > 0 and not a.startswith('--') and sys.argv[i - 1] not in ('--system', '--as')]
    if not folders and '--words' not in sys.argv:
        sys.exit(__doc__)
    show_all = '--all' in sys.argv
    in_c = ('.m', '.mm', '.pch') + (('.h', '.c', '.hpp', '.cpp') if '--headers' in sys.argv else ())
    c, swift = conditions(folders, in_c, IN_C), conditions(folders, ('.swift',), IN_SWIFT)
    if '--words' in sys.argv:
        for mine, more in zip((c, swift), words_of_ours()):
            mine.update(more)
        c.update(headers_there(system))
    lost = compare(c, clang, False, show_all, system, way) + compare(swift, swiftc, True, show_all, system, way)
    sys.exit(1 if lost else 0)


if __name__ == '__main__':
    main()
