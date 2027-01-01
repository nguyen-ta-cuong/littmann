#!/usr/bin/env python3
"""simulator.py

Goes the whole way of a launch with the Xcode that is there, a real simulator and the app in examples/ferry-ios:

1. Xcode builds the app, and `littmann record` starts it in the simulator.
2. Somebody adds a method that runs before `main` and a class that the app starts with. Xcode builds that, and it is recorded as well. `littmann launch --since` has to name
   what they have added, and nothing in any other file.
3. The same build once more: nearly all of the same functions have to run.
4. `launch --order-file` writes an order file, Xcode links the app with it, and `launch --follows` has to say that the linker has used it.

A simulator that was off has to be off again after each recording, and one that ran has to run on. In the end nothing may be left: no app, no recorder and no file.

No test starts a simulator, so this is what notices when a new Xcode or a new iOS does something that `record` does not expect. It makes a simulator for itself and deletes it, and never looks at
another one. With an iOS that starts for the first time, that takes some minutes.

If anything is wrong, the exit code is 1, and what was built stays in the folder that is printed. The program is $LITTMANN, or build/littmann: `blood build littmann.main -o build/littmann`.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.path.realpath(os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann'))
WRONG = []

# What somebody adds. The method runs before the first line of the app, and the class when the app starts.
LOAD = '''
+ (void)load {
    NSLog(@"A banner is there");
}

@end'''
CLASS = '''
final class TideTable {
    static let shared = TideTable()
    private var heights: [Double] = []

    @inline(never) func load(days: Int) { for d in 0..<days { heights.append(height(on: d)) } }
    @inline(never) private func height(on day: Int) -> Double { Double(ProcessInfo.processInfo.processorCount + day) * 0.4 }
}
'''


def expect(right, what):
    print('%s %s' % ('  ok ' if right else 'WRONG', what), flush=True)
    if not right:
        WRONG.append(what)


def run(*command, seconds=1800, may_fail=False):
    started = time.monotonic()
    p = subprocess.run(command, capture_output=True, text=True, timeout=seconds)
    if p.returncode != 0 and not may_fail:
        raise RuntimeError('%s ended with %d\n%s\n%s' % (' '.join(command)[:300], p.returncode, p.stdout[-1500:], p.stderr[-3000:]))
    print('      %3.0f s  %s' % (time.monotonic() - started, ' '.join(os.path.basename(c) for c in command)[:110]), flush=True)
    return p


def simctl(*words, **how):
    return run('xcrun', 'simctl', *words, **how).stdout


class Simulator:
    """A simulator of our own, with the newest iOS that is here and the newest iPhone that this has."""

    def __enter__(self):
        runtimes = [r for r in json.loads(simctl('list', '-j', 'runtimes'))['runtimes'] if r['isAvailable'] and '.iOS-' in r['identifier']]
        if not runtimes:
            raise RuntimeError('there is no simulator with iOS here')
        newest = max(runtimes, key=lambda r: [int(n) for n in r['version'].split('.')])
        phones = [t['identifier'] for t in newest['supportedDeviceTypes'] if '.iPhone-' in t['identifier']]
        self.ios, self.udid = newest['version'], simctl('create', 'Littmann referee', phones[0], newest['identifier']).strip()
        print('iOS %s, %s, %s' % (self.ios, phones[0].rsplit('.', 1)[1], self.udid), flush=True)
        return self

    def __exit__(self, *_):
        for words in (('shutdown', self.udid), ('delete', self.udid)):
            simctl(*words, may_fail=True)

    def state(self):
        for devices in json.loads(simctl('list', '-j', 'devices'))['devices'].values():
            for d in devices:
                if d['udid'] == self.udid:
                    return d['state']
        return 'gone'


class Project:
    """A copy of the example, which Xcode builds as the docs tell people to."""

    def __init__(self, folder):
        self.source, self.built = os.path.join(folder, 'ferry-ios'), os.path.join(folder, 'built')
        shutil.copytree(os.path.join(ROOT, 'examples', 'ferry-ios'), self.source)

    def change(self, path, old, new):
        path = os.path.join(self.source, path)
        with open(path) as f:
            text = f.read()
        if text.count(old) != 1:
            raise RuntimeError('%s has changed: %r is there %d times' % (path, old, text.count(old)))
        with open(path, 'w') as f:
            f.write(text.replace(old, new))

    def build(self, *settings):
        """The app and its LinkMap."""
        run('xcodebuild', 'build', '-project', os.path.join(self.source, 'Ferry.xcodeproj'), '-scheme', 'Ferry', '-configuration', 'Release', '-destination', 'generic/platform=iOS Simulator',
            '-derivedDataPath', self.built, 'LD_GENERATE_MAP_FILE=YES', 'ARCHS=arm64', *settings)
        maps = glob.glob(os.path.join(self.built, 'Build', 'Intermediates.noindex', '**', 'Ferry-LinkMap-normal-arm64.txt'), recursive=True)
        if len(maps) != 1:
            raise RuntimeError('Xcode has written %d LinkMaps' % len(maps))
        return os.path.join(self.built, 'Build', 'Products', 'Release-iphonesimulator', 'Ferry.app'), maps[0]


def record(build, simulator, path):
    """Records the build, and answers what `record` says about it."""
    said = json.loads(run(LITTMANN, 'record', build[0], '--linkmap', build[1], '--simulator', simulator.udid, '--output', path).stdout)
    expect(len(said['launches']) == 3 and all(0 < x['active'] <= x['end'] for x in said['launches']), 'three launches, all of them until the app was active: %s' % [x['active'] for x in said['launches']])
    expect(said['same_pct'] >= 90 and said['ios'] == simulator.ios, '%d%% of the functions ran each time, with iOS %s' % (said['same_pct'], said['ios']))
    return said


def launch(build, path, *options):
    return json.loads(run(LITTMANN, 'launch', build[0], '--linkmap', build[1], '--recording', path, *options).stdout)


def whole_way(folder, simulator):
    project = Project(folder)
    old, new, again = (os.path.join(folder, name + '.launch.json') for name in ('old', 'new', 'again'))
    first = project.build()
    record(first, simulator, old)
    expect(simulator.state() == 'Shutdown', 'a simulator that was off is off again')
    before = launch(first, old)
    ran = before['totals']['ran']
    expect(ran > 20 and before['recordings'][0]['found_pct'] == 100, '%d functions run until the app is active, and all of them are in the build' % ran)
    expect(before['warnings'] == [], 'nothing is wrong with it: %s' % before['warnings'])

    project.change('Ferry/Legacy/FYPromoBanner.m', '\n@end', LOAD)
    project.change('Ferry/FerryApp.swift', '    var body', '    init() { TideTable.shared.load(days: 3) }\n\n    var body')
    with open(os.path.join(project.source, 'Ferry', 'FerryApp.swift'), 'a') as f:
        f.write(CLASS)
    second = project.build('MARKETING_VERSION=2.2.0')
    simctl('boot', simulator.udid, may_fail=True)
    simctl('bootstatus', simulator.udid)
    record(second, simulator, new)
    expect(simulator.state() == 'Booted', 'a simulator that ran runs on')
    now = launch(second, new, '--since', old, '--top-n', '1000')
    since = now['since']
    names, files = [f['name'] for f in since['new_functions']], sorted({f['object'] for f in since['files']})
    expect('+[FYPromoBanner load]' in names and any('TideTable' in n and 'load' in n for n in names), 'what was added is new: %d functions' % since['added'])
    expect(files == ['FYPromoBanner.o', 'FerryApp.o'], 'and it is from the files that have changed: %s' % ', '.join(files))
    phases = {p['phase']: p['functions'] for p in now['phases']}
    expect(phases.get('before_main', 0) > 0 and now['before_main']['load_methods'] == 1, 'the method runs before main')
    stale = [w['code'] for w in launch(second, old)['warnings']]
    expect(stale == ['W_RECORDING_OTHER_VERSION'], 'the first recording says that it is of another version: %s' % stale)

    record(second, simulator, again)
    twice = launch(second, again, '--since', new)['since']
    # What an app does at its start is never quite the same.
    expect(twice['added'] + twice['gone'] <= max(3, twice['functions'] // 20), 'the same build does the same: %d of %d are other functions' % (twice['added'] + twice['gone'], twice['functions']))

    order = os.path.join(folder, 'Ferry.order')
    wrote = launch(second, new, '--order-file', order)['order_file']
    third = project.build('MARKETING_VERSION=2.2.0', 'ORDER_FILE=' + order)
    follows = launch(third, new, '--follows', order)['follows']
    expect(wrote['names'] > 20 and follows['found_pct'] >= 90 and follows['binaries'] and all(b['followed'] for b in follows['binaries']),
           'the linker has used the order file: %d of %d names, %s' % (follows['found'], follows['names'], [(b['path'], b['in_place'], b['followed']) for b in follows['binaries']]))

    container = simctl('get_app_container', simulator.udid, 'com.example.ferry', 'data').strip()
    left = [p for p in glob.glob(os.path.join(container, '**', '*'), recursive=True) if 'littmann' in os.path.basename(p).lower()]
    apps = subprocess.run(['pgrep', '-f', simulator.udid + '.*/Ferry.app/Ferry'], capture_output=True, text=True).stdout.split()
    expect(not left and not apps, 'nothing is left in the simulator: %s %s' % (left, apps))


def main():
    if len(sys.argv) > 1:
        raise SystemExit(__doc__)
    if not os.path.exists(LITTMANN):
        raise SystemExit('there is no program at %s: blood build littmann.main -o build/littmann' % LITTMANN)
    print(run('xcodebuild', '-version').stdout.strip().replace('\n', ', '), flush=True)
    folder = tempfile.mkdtemp(prefix='littmann-referee.')
    try:
        with Simulator() as simulator:
            whole_way(folder, simulator)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        expect(False, str(e))
    if WRONG:
        raise SystemExit('%d mistakes, and what was built is in %s' % (len(WRONG), folder))
    shutil.rmtree(folder)
    print('The whole way is right.')


main()
