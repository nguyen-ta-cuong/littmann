#!/usr/bin/env python3
"""closed.py [--lanes N] FOLDER...

Of each folder with a repository in it, takes the sources in Swift that import nothing but iOS and have no `#if`, has swiftc throw out whoever has an error until none is left, and makes an app of
the rest. All of that builds, so that the finder of dead code may call nothing in it missing. Every line that this prints about something missing is a mistake, and the exit code is
1 when there was one.

Nearly every public project lacks a library, and that switches most of these questions off. Here none is missing, so this shows forms of names that no whole project has: the helper
`` func `if`<Content: View>( ``, which many people copy from each other, made four of 29 repositories incomplete.

A repository takes a minute or two, and the sources that stand by themselves stay in the folder for temporary files for the next time. It takes the program from $LITTMANN, or from build/littmann.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from conditions import LITTMANN, project, sdk

# What an app for iOS can import without having it, but for what is only there for tests, and for another system.
MORE = {'Swift', 'Darwin', 'Dispatch', 'os', 'ObjectiveC', 'CommonCrypto', 'SQLite3', 'zlib', 'simd', 'Combine', 'RegexBuilder', 'Synchronization', 'Observation'}
OTHERS = {'XCTest', 'Testing', 'AppKit', 'Cocoa', 'WatchKit'}
IMPORT = re.compile(r'(?m)^\s*(?:@\w+(?:\(\w+\))?\s+)*(?:public |internal |private |package )?import\s+(?:struct |class |enum |protocol |func |var |typealias )?(\w+)')
# So many files of one repository, in the order of its folders, and so many turns until the compiler is content.
MOST, TURNS = 600, 40


def sources(folder, modules):
    """The text of each source that can stand by itself, with its name."""
    seen = set()
    for root, folders, files in os.walk(folder):
        folders[:] = sorted(d for d in folders if d != '.git' and not re.search(r'(?i)tests?$|mocks?$|watch|\btvos|macos|\bmac$', d))
        for name in sorted(files):
            path = os.path.join(root, name)
            if not name.endswith('.swift') or os.path.islink(path) or os.path.getsize(path) > 150_000 or name.startswith('Package') or re.search(r'Tests?\.swift$|Mock', name):
                continue
            with open(path, encoding='utf-8', errors='replace') as f:
                text = f.read()
            said = set(IMPORT.findall(text))
            if not said or not said <= modules or re.search(r'(?m)^\s*#(?:if|elseif)\b', text):
                continue
            # The app here has an `@main` of its own.
            text = re.sub(r'(?m)^(\s*)@(?:main|UIApplicationMain)\b', r'\1', text)
            if text in seen:
                continue
            seen.add(text)
            yield re.sub(r'[^A-Za-z0-9_]', '_', name[:-6]), text
            if len(seen) == MOST:
                return


def errors(files, there, cache):
    """What swiftc has against each of `files`, when it takes all of them together."""
    r = subprocess.run(['xcrun', 'swiftc', '-typecheck', '-wmo', '-parse-as-library', '-swift-version', '5', '-enable-bare-slash-regex', '-suppress-warnings', '-module-name', 'Case', '-sdk', there, '-target', 'arm64-apple-ios17.0', '-module-cache-path', cache, '-Xfrontend', '-typo-correction-limit', '-Xfrontend', '0', '-Xfrontend', '-solver-expression-time-threshold=5', '-diagnostic-style', 'llvm', *files], capture_output=True, text=True, errors='replace')
    out = {}
    for m in re.finditer(r'(?m)^(/.*?\.swift):\d+:\d+: error: (.*)$', r.stderr):
        out.setdefault(os.path.realpath(m.group(1)), []).append(m.group(2))
    return out, r


def closed(folder, to, there):
    """Makes the app in `to`, and says of how many sources of `folder` how many are left in it."""
    modules = {x[:-len('.framework')] for x in os.listdir(there + '/System/Library/Frameworks') if x.endswith('.framework')} | MORE
    project(to, 'App/More.swift', 'import Foundation\n', 'iOS', '')
    app = os.path.realpath(os.path.join(to, 'App'))
    n = 0
    for n, (name, text) in enumerate(sources(folder, modules - OTHERS), 1):
        with open(os.path.join(app, f'F{n}_{name}.swift'), 'w', encoding='utf-8') as f:
            f.write(text)
    for _ in range(TURNS):
        files = [os.path.join(app, f) for f in sorted(os.listdir(app)) if f.endswith('.swift')]
        said, r = errors(files, there, os.path.join(to, 'modules'))
        if not said:
            break
        # Of two that declare the same, one can stay.
        twice = [p for p, all_of in said.items() if all('invalid redeclaration' in x or 'ambiguous' in x for x in all_of)]
        for path in (sorted(twice)[1::2] or twice) if len(twice) == len(said) else said:
            if os.path.basename(path) not in ('App.swift', 'More.swift'):
                os.remove(path)
    shutil.rmtree(os.path.join(to, 'modules'), ignore_errors=True)
    if said or r.returncode:
        sys.exit(f'swiftc does not come to an end with {folder}: {r.stderr[-300:]}')
    return n, len(files) - 2


def judge(folder, there, keep):
    place = os.path.join(keep, re.sub(r'\W', '_', os.path.realpath(folder)))
    count = os.path.join(place, 'count.json')
    if not os.path.exists(count):
        shutil.rmtree(place, ignore_errors=True)
        os.makedirs(place)
        all_of = closed(folder, place, there)
        with open(count, 'w', encoding='utf-8') as f:
            json.dump(all_of, f)
    with open(count, encoding='utf-8') as f:
        n, left = json.load(f)
    r = subprocess.run([LITTMANN, 'dead-code', place, '--quiet', '--doubts', '--limit', '200'], capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'littmann ended with {r.returncode} for {folder}: {r.stderr[:400]}')
    said = json.loads(r.stdout)
    return folder, n, left, said['totals']['high']['declarations'], [d['text'] for d in said['doubts'] if d['kind'].startswith('missing')]


def main():
    lanes = int(sys.argv[sys.argv.index('--lanes') + 1]) if '--lanes' in sys.argv else 3
    folders = [a for i, a in enumerate(sys.argv) if i and not a.startswith('--') and sys.argv[i - 1] != '--lanes']
    if not folders:
        sys.exit(__doc__)
    there = sdk('iphoneos')
    keep = os.path.join(tempfile.gettempdir(), 'littmann-closed', os.path.basename(os.path.realpath(there)))
    mistakes = total = 0
    with concurrent.futures.ThreadPoolExecutor(lanes) as pool:
        for folder, n, left, high, missing in pool.map(lambda f: judge(f, there, keep), folders):
            total += left
            mistakes += len(missing)
            print(f'{folder}: {left} of {n} sources stand by themselves, {high} entries are certain, {len(missing)} things are called missing', flush=True)
            for text in missing:
                print('    ' + text)
    print(f'{total} sources of {len(folders)} repositories, and {mistakes} things in them are called missing')
    sys.exit(1 if mistakes else 0)


if __name__ == '__main__':
    main()
