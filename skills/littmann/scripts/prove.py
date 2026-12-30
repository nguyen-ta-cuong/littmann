#!/usr/bin/env python3
# A part of the skill of Littmann, littmann.dev/docs/agents. A scan passes it, since it uses nothing of the app that it is for.
"""prove.py [OPTIONS OF littmann dead-code] -- [XCODEBUILD ARGUMENTS]

Takes dead code out of a copy of the repository, and proves with Xcode that the app needs none of it:

  prove.py -- -scheme MyApp
  prove.py --path-prefix App/Old/ -- -workspace My.xcworkspace -scheme MyApp -scheme MyWidget
  prove.py --only dead_code:3f9a1c2e -- -scheme MyApp -destination 'platform=iOS Simulator,name=iPhone 17'

Run it in the folder with the Xcode project. In front of -- stands what `littmann dead-code` takes: without --only, all that is
certain goes. After it comes what goes to `xcodebuild`, with as many -scheme and -configuration as there are. Without a
-destination, everything is built for the simulator with its tests, in the configuration that the scheme says, and archived for
devices in Release, and nothing is started. With one that names a device, the tests run there, before and after.

The project itself is never touched, unless --apply is there: then the proven patch is applied at the end.

It builds the project, and with that it runs the scripts of the project and of its packages, and their macros and plug-ins. Xcode does
not ask about any of them here (-skipMacroValidation, -skipPackagePluginValidation). So it is only for code that you trust.

  prove.py --since HEAD~1 -- -scheme MyApp

proves something else: what somebody has changed by hand since that commit, whatever it is, committed or not. With the name of a branch,
`--since main`, that is since this one has left it. It builds the project as it was then and as it is now, and compares both in the same way. Only the options of `xcodebuild` go with that.

It prints one JSON document, whatever happens: `verdict` first, then `patch` with the command that applies it, and `items` with what
goes. `summary` is the path of the same in Markdown, ready as the text of a pull request, and `title` goes above it. Exit codes: 0 proven, or nothing to take
out; 1 somebody has to look (`reasons` says at what); 2 wrong arguments, or something is not installed; 3 the project did not build
before anything was changed; 70 a mistake in here; 130 somebody stopped it. Large apps take a while, so start it in the background:
`state.json` in the folder that the first line on stderr names says how far it is, and `report.json` has the document once it is
done. Everything is built from nothing, before and after. A second run on the same state of the project takes what was built before
from the first one, and a run after --apply what was built after.
"""
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import traceback
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
# What the compilers say when Objective-C lost something that it finds by name. They are no errors by themselves, and people have
# them in their projects already, so only new ones count.
WATCHED = ['objc-method-access', 'undeclared-selector', 'incomplete-implementation', 'protocol', 'objc-property-implementation', 'unused-function', 'unused-variable']
# These belong to one of them, and have a name of their own. What would be an error in the project is a warning here, so none may go by unread.
PARTS_OF_THEM = ['unused-const-variable', 'unneeded-internal-declaration']
ROUNDS = 6
# So many mistakes about something certain, or one in a hundred, and nobody should trust the rest.
MOST_WRONG = 3


class Stop(Exception):
    def __init__(self, code, verdict, reason):
        super().__init__(reason)
        self.code, self.verdict = code, verdict


def run(*args, **more):
    more.setdefault('stdout', subprocess.PIPE)
    more.setdefault('stderr', subprocess.PIPE)
    return subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, **more)


# Whoever stops a run wants to know where it was, and the project must never be left half changed.
SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def stopped(number, _):
    raise Stop(130, 'stopped', 'somebody stopped it (%s)' % signal.Signals(number).name)


def is_inside(path, folder):
    """Whether `path` is `folder`, or somewhere in it, whatever capitals and links say."""
    path = os.path.realpath(path)
    while True:
        try:
            if os.path.samefile(path, folder):
                return True
        except OSError:
            pass
        above = os.path.dirname(path)
        if above == path:
            return False
        path = above


def as_on_disk(path):
    """`path` with the capitals that the disk has, as far as it is there. xcodebuild writes these, and the folder for `shop` can be there since there was a `Shop`."""
    rest = []
    while not os.path.isdir(path) and os.path.dirname(path) != path:
        path, name = os.path.split(path)
        rest.insert(0, name)
    try:
        folder = os.open(path, os.O_RDONLY)
        try:
            path = os.fsdecode(fcntl.fcntl(folder, getattr(fcntl, 'F_GETPATH', 50), b'\0' * 1024).rstrip(b'\0')) or path
        finally:
            os.close(folder)
    except OSError:
        pass
    return os.path.join(path, *rest)


def text(data):
    return data.decode('utf-8', 'replace')


def counted(n, one, many=None):
    """`1 file`, and `2 files`."""
    return '%d %s' % (n, one if n == 1 else many or one + 's')


def temporary():
    """The folder for temporary files that nobody else can read. When no variable names it, macOS still knows it, and /tmp is open to every user."""
    folder = os.environ.get('TMPDIR') or text(run('getconf', 'DARWIN_USER_TEMP_DIR').stdout).strip()
    if not folder:
        raise Stop(2, 'setup', 'there is no folder for temporary files. Name one in TMPDIR, or one for this script in LITTMANN_DIR')
    return folder


def composed(said):
    """`ö` can be one letter or an `o` with two dots, and Xcode and Git do not write the same."""
    return said if said.isascii() else unicodedata.normalize('NFC', said)


def plain(path):
    """/tmp and /var are links into /private, and tools write either."""
    return composed(path[len('/private'):] if re.match(r'/private/(tmp|var)/', path) else path)


def unquoted(name, fronts=('a/', 'b/')):
    """The name of a file as a patch has it: `a/App/Shop.swift`, or `"a/App/\\303\\234ber.swift"`. A list of files has nothing in front of it."""
    name = name.split('\t')[0]
    if name.startswith('"'):
        name = name[1:-1].encode('latin-1', 'replace').decode('unicode_escape').encode('latin-1', 'replace').decode('utf-8', 'replace')
    return name[2:] if name[:2] in fronts else name


def parts_of(name):
    """The names in the one that the runtime has for a class: `Case`, `Shop` and `Row` of `_TtCC4Case4Shop3Row`, and anything else as it is."""
    if not name.startswith('_Tt'):
        return {name}
    out, rest = set(), re.sub(r'^_Tt[A-Za-z]+', '', name)
    while True:
        m = re.search(r'(\d+)', rest)
        if not m or not int(m.group(1)):
            return out
        end = m.end() + int(m.group(1))
        out.add(rest[m.end():end])
        rest = rest[end:]


def moved(before, after):
    """Where a type has something else now for what a protocol, or the class above it, asks for: each with the path, the line and the name. A compiler writes
    down what a type inherits in one build, and leaves it out in the next one. So something is only news when it was another one for the same type, or when what
    a protocol gave to all that conform to it is gone."""
    was = {}
    for part in ('gives', 'gave'):
        for key, all_of in before[part].items():
            was.setdefault(key, set()).update(all_of)
    # What somebody asks for, and has lost from a type or a protocol that stays without it.
    lost = {asked for holder, asked in before['gave'] if holder not in before['went'] and (holder, asked) not in after['gives'] and (holder, asked) not in after['gave']}
    out = []
    for (holder, asked), all_of in sorted(after['gives'].items()):
        known = was.get((holder, asked))
        for usr, place in sorted(all_of.items()):
            if known is not None and usr not in known or known is None and asked in lost:
                out.append(tuple(place))
    return out


def given_up(before, after):
    """What a type that stays had of its own for a protocol, or in place of something of the class above it, and has not anymore. The app calls that without
    a word in the code, `override func viewDidLoad()`, and builds without it."""
    out = set()
    for (holder, asked), all_of in before['gave'].items():
        if holder not in before['went'] and asked not in before['went'] and (holder, asked) not in after['gives'] and (holder, asked) not in after['gave']:
            out.update(tuple(place) for place in all_of.values())
    return sorted(out)


def has_code(data):
    """Whether there is more in the source `data` than imports and comments. Of any other, the compiler has nothing to say."""
    said = re.sub(r'/\*.*?\*/|//[^\n]*', ' ', text(data), flags=re.S)
    return bool(re.sub(r'^\s*(?:#.*|@?import\b.*|@(?:class|protocol)\s[^;{]*;)$', '', said, flags=re.M).strip())


def words(line):
    return set(re.findall(r'[^\W\d]\w*', line))


def told(error):
    """A message of a build with the place that it is about, when it has one."""
    path, line, message = error
    return ('%s:%d: ' % (path, line) if path and line else path + ': ' if path else '') + message


# What only follows from another mistake: somebody reads this file, and it was never made.
FOLLOWING = r"""no such file|couldn.t be opened|could not build module|emit-module command failed|Command \w+ failed|cannot load underlying module|missing required module"""


def marked(name):
    """`name` in a table of Markdown. What comes from the project is only shown."""
    return '`%s`' % re.sub(r'[\x00-\x1f`|]', ' ', name)


def for_page(line):
    """`line` as Markdown outside of code. In a pull request, GitHub sends a message to whoever has the name after an `@`, also after that of `@main`, but not in code. A `<` would begin a tag."""
    word = r'[\w./@-]*(?<![A-Za-z0-9_])@[A-Za-z0-9][\w./@-]*\w|[\w./@-]*(?<![A-Za-z0-9_])@[A-Za-z0-9]'
    return re.sub(r'`[^`]*`|%s|<' % word, lambda m: m[0] if m[0][0] == '`' else r'\<' if m[0] == '<' else '`%s`' % m[0], re.sub(r'\s+', ' ', line))


def classes_in(stub):
    """The classes of Objective-C that a library says it has: `objc-classes: [ MKMapView ]`, or `"objc_class": ["MKMapView"]`."""
    return {w.lstrip('_') for m in re.finditer(r'objc-classes:\s*\[([^\]]*)\]|"objc_class"\s*:\s*\[([^\]]*)\]', stub) for w in words(m.group(1) or m.group(2))}


class Proof:
    def __init__(self, finder, builder):
        self.started = False
        self.littmann = shutil.which(os.environ.get('LITTMANN') or 'littmann')
        if not self.littmann:
            raise Stop(2, 'setup', 'there is no littmann at %s' % os.environ['LITTMANN'] if os.environ.get('LITTMANN') else 'there is no littmann on the PATH')
        self.littmann = os.path.abspath(self.littmann)
        for tool in ('git', 'xcodebuild', 'xcrun'):
            if not shutil.which(tool):
                raise Stop(2, 'setup', 'there is no %s on the PATH' % tool)
        if not os.path.isfile(os.path.join(HERE, 'witness.c')):
            raise Stop(2, 'setup', 'there is no witness.c beside this script. It reads the index of the compiler: copy both')
        for word in ('--patch', '--verify', '--baseline', '--about', '--format', '--limit', '--cursor', '--artifact', '--fail-on-new'):
            if any(a == word or a.startswith(word + '=') for a in finder):
                raise Stop(2, 'setup', '%s has no place here: this script takes code out, and makes the patch and the checks itself' % word)
        self.apply = '--apply' in finder
        self.finder = [a for a in finder if a != '--apply']
        self.since = None
        for i, a in enumerate(self.finder):
            if a == '--since' or a.startswith('--since='):
                self.since = a[len('--since='):] if '=' in a else (self.finder + [''])[i + 1]
                rest = self.finder[:i] + self.finder[i + (1 if '=' in a else 2):]
                if not self.since or rest or self.apply:
                    raise Stop(2, 'setup', '--since COMMIT stands alone in front of --: it proves what has changed since then, and takes nothing out')
                self.finder = []
                break
        self.here = here = os.path.realpath('.')
        top = run('git', 'rev-parse', '--show-toplevel')
        self.root = os.path.realpath(os.environ.get('LITTMANN_PROJECT') or (text(top.stdout).strip() if top.returncode == 0 else here))
        if os.path.commonpath([self.root, here]) != self.root:
            raise Stop(2, 'setup', 'this folder is not in %s' % self.root)
        temp = os.environ.get('LITTMANN_DIR') or os.path.join(temporary(), 'littmann', os.path.basename(self.root))
        self.out = as_on_disk(os.path.realpath(os.path.join(temp, 'proof')))
        if is_inside(self.out, self.root):
            raise Stop(2, 'setup', 'LITTMANN_DIR lies in the project')
        self.work, self.pristine, self.dd = (os.path.join(self.out, n) for n in ('work', 'pristine', 'dd'))
        # LITTMANN_PROJECT can be a folder above the repository, with a workspace in it. What is looked through is the repository.
        git = os.path.realpath(text(top.stdout).strip()) if top.returncode == 0 else self.root
        self.repository = git if os.path.commonpath([self.root, git]) == self.root else self.root
        self.source = os.path.normpath(os.path.join(self.work, os.path.relpath(self.repository, self.root)))
        self.cwd = os.path.join(self.work, os.path.relpath(here, self.root))
        self.patch = os.path.join(self.out, 'dead.patch')
        # Every way in which somebody can write the folder of the repository: /tmp is a link, and so can be anything on the way to here.
        spelled = os.path.normpath(os.path.join(os.environ.get('PWD') or here, os.path.relpath(self.root, here)))
        self.spelled = sorted({self.root, plain(self.root)} | ({spelled} if os.path.realpath(spelled) == self.root else set()), key=len, reverse=True)
        self.read_builder(builder)
        self.finder = self.from_the_root(self.finder)
        self.kept, self.took_back, self.reasons, self.open, self.tests, self.app = [], [], [], [], None, {}
        self.counts, self.items, self.changed, self.report, self.after, self.index_read, self.compared, self.modules, self.given = {}, [], [], {}, None, False, None, [], None
        self.xcode = ' '.join(text(run('xcodebuild', '-version').stdout).split())

    def in_copy(self, path):
        """Where `path` is in the copy, or None when it is not in the repository."""
        real = os.path.realpath(os.path.join(self.here, path))
        return os.path.normpath(os.path.join(self.work, os.path.relpath(real, self.root))) if os.path.commonpath([self.root, real]) == self.root else None

    def from_the_root(self, args):
        """What littmann is given, with paths from the root of the repository, which is what it reads: `--path-prefix App/Old/` is said from here."""
        out, beside = list(args), os.path.relpath(self.here, self.repository)
        for i, a in enumerate(out):
            front, value = ('--path-prefix=', a[len('--path-prefix='):]) if a.startswith('--path-prefix=') else ('', a) if i and out[i - 1] == '--path-prefix' else (None, a)
            if front is not None and beside != '.' and value and not os.path.isabs(value) and os.path.exists(os.path.join(self.here, os.path.dirname(value) or '.')) and not os.path.exists(os.path.join(self.repository, value)):
                out[i] = front + os.path.normpath(os.path.join(beside, value)) + ('/' if value.endswith('/') else '')
        return out

    def read_builder(self, args):
        """What goes to xcodebuild, with one job for each scheme and configuration."""
        schemes, configurations, self.device, self.base = [], [], None, []
        i = 0
        while i < len(args):
            a = args[i]
            if a in ('-scheme', '-configuration', '-destination') and i + 1 < len(args):
                if a == '-destination':
                    self.device = args[i + 1]
                else:
                    (schemes if a == '-scheme' else configurations).append(args[i + 1])
                i += 2
                continue
            if a in ('-derivedDataPath', '-resultBundlePath', '-archivePath') or not a.startswith('-') and re.match(r'(clean|build|test|archive|analyze)$', a):
                raise Stop(2, 'setup', '%s is set by this script' % a)
            if a in ('-project', '-workspace', '-xcconfig', '-clonedSourcePackagesDirPath', '-packageCachePath') and i + 1 < len(args):
                place = self.in_copy(args[i + 1])
                if place is None and a in ('-project', '-workspace'):
                    raise Stop(2, 'setup', '%s lies outside of %s, so the copy would not have it. Set LITTMANN_PROJECT to a folder that has both in it' % (args[i + 1], self.root))
                self.base += [a, place or os.path.realpath(os.path.join(self.here, args[i + 1]))]
                i += 2
                continue
            for spelled in self.spelled if os.path.isabs(a) or '=' in a else []:
                a = re.sub(re.escape(spelled) + r'''(?=/|$|["' ])''', lambda _: self.work, a)
            self.base.append(a)
            i += 1
        if not schemes:
            raise Stop(2, 'setup', 'name a scheme after --: prove.py -- -scheme MyApp. `xcodebuild -list` has their names')
        generic = self.device is None or self.device.startswith('generic/')
        platform = 'iOS' if self.device is None else re.sub(r'.*platform=([^,]*).*', r'\1', self.device).replace('generic/', '')
        self.runs_tests = not generic
        self.jobs = []
        for s in schemes:
            # Without a configuration, the scheme says which one its tests need.
            for c in configurations or [None, 'Release']:
                if self.device is None:
                    where = 'generic/platform=iOS' if c == 'Release' else 'generic/platform=iOS Simulator'
                else:
                    where = self.device if generic or c != 'Release' else 'generic/platform=' + platform.replace(' Simulator', '')
                self.jobs.append({'scheme': s, 'configuration': c, 'destination': where, 'tests': c != 'Release'})
        # What was asked for. A build finds out more about each of these.
        self.asked = repr(self.jobs)

    @staticmethod
    def of(job):
        """The arguments that say what to build."""
        return ['-scheme', job['scheme']] + (['-configuration', job['configuration']] if job['configuration'] else [])

    # What somebody who waits can see.
    def say(self, step, **more):
        state = dict(step=step, seconds=round(time.time() - START), pid=os.getpid(), **more)
        with open(os.path.join(self.out, 'state.json'), 'w') as f:
            json.dump(state, f)
        print('prove: %s%s' % (step, ''.join(', %s' % v for v in more.values())), file=sys.stderr, flush=True)

    def copy(self):
        os.makedirs(self.out, exist_ok=True)
        # Held until this process ends, however it does.
        self.lock = open(os.path.join(self.out, 'lock'), 'a+')
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.seek(0)
            raise Stop(2, 'setup', 'another run is at work in %s: process %s' % (self.out, self.lock.read().strip() or 'unknown'))
        self.lock.truncate(0)
        self.lock.write(str(os.getpid()))
        self.lock.flush()
        self.started = True
        print('prove: everything is in %s' % self.out, file=sys.stderr, flush=True)
        for name in ('report.json', 'dead.patch', 'dead.patch.json'):
            if os.path.exists(os.path.join(self.out, name)):
                os.remove(os.path.join(self.out, name))
        self.say('copying the repository')
        self.state = self.state_of_all()
        self.clone(self.root, self.pristine)
        self.untie()
        self.renew(True)

    def untie(self):
        """Has nothing in the copy lead back into the project: a build follows links, and writes where they lead."""
        out = []
        for top, folders, files in os.walk(self.pristine):
            folders[:] = [f for f in folders if f != '.git']
            for n in folders + files:
                path = os.path.join(top, n)
                if not os.path.islink(path):
                    continue
                to = os.readlink(path)
                if not os.path.isabs(to):
                    continue
                home = next((h for h in self.spelled if to == h or to.startswith(h + '/')), None)
                if home is None and is_inside(to, self.root):
                    home, to = self.root, os.path.realpath(to)
                if home is None:
                    out.append(os.path.relpath(path, self.pristine))
                    continue
                os.remove(path)
                os.symlink(os.path.relpath(os.path.join(self.pristine, os.path.relpath(to, home)), top), path)
        if out:
            self.open.append('%s out of the repository, and so does what a build writes there: %s' % (counted(len(out), 'link leads', 'links lead'), ', '.join(sorted(out)[:3])))
        # A repository that is a submodule of another one says where its history is as seen from its own place.
        git = os.path.join(self.pristine, '.git')
        if os.path.isfile(git):
            with open(git) as f:
                m = re.match(r'gitdir: (.*)', f.read())
            if m and not os.path.isabs(m.group(1)):
                with open(git, 'w') as f:
                    f.write('gitdir: %s\n' % os.path.normpath(os.path.join(self.root, m.group(1).strip())))

    @staticmethod
    def clone(what, place):
        """A copy of `what`. On the same disk it costs nothing."""
        run('rm', '-rf', place)
        if os.path.lexists(place):
            raise Stop(2, 'setup', 'cannot remove %s: something in it is locked. Remove it, and run this again' % place)
        if run('cp', '-cR', what, place).returncode != 0:
            run('rm', '-rf', place)
            r = run('cp', '-R', '-p', what, place)
            if r.returncode != 0:
                raise Stop(2, 'setup', 'cannot copy %s: %s' % (what, text(r.stderr)[-300:]))

    def renew(self, whole):
        """The copy as it was, without the patch and without what a build has left in it. For `whole`, nothing is built yet either:
        Xcode skips what it takes for unchanged, such as a script that reads a file and does not say so."""
        self.clone(self.pristine, self.work)
        for name in os.listdir(self.dd) if whole and os.path.isdir(self.dd) else []:
            if name != 'SourcePackages':
                run('rm', '-rf', os.path.join(self.dd, name))

    def files_of_all(self):
        """Every file of the project, with its size and when it was written."""
        out = {}
        for top, folders, files in os.walk(self.root):
            folders[:] = sorted(f for f in folders if f != '.git')
            for n in sorted(files):
                path = os.path.join(top, n)
                try:
                    s = os.lstat(path)
                except OSError:
                    continue
                out[os.path.relpath(path, self.root)] = (s.st_size, s.st_mtime_ns)
        return out

    def state_of_all(self):
        """The same as long as no file of the project has changed, nor how it is built."""
        self.files = self.files_of_all()
        h = hashlib.sha256(repr((self.root, self.cwd, self.base, self.device, self.asked, self.xcode)).encode())
        for path, (size, when) in self.files.items():
            h.update(('%s %d %d\n' % (path, size, when)).encode('utf-8', 'surrogateescape'))
        return h.hexdigest()

    def changed_since(self):
        """What is another file by now than the one that was copied. What Xcode and builds keep for themselves says nothing."""
        now = self.files_of_all()
        return sorted(p for p in set(now) | set(self.files) if now.get(p) != self.files.get(p) and not re.search(r'(^|/)(xcuserdata|DerivedData|\.build|build|\.DS_Store)(/|$)', p))

    def xcodebuild(self, log, *args):
        path = os.path.join(self.out, log)
        with open(path, 'wb') as f:
            code = run('xcodebuild', *self.base, *args, '-derivedDataPath', self.dd, '-skipPackagePluginValidation', '-skipMacroValidation', cwd=self.cwd, stdout=f, stderr=subprocess.STDOUT).returncode
        with open(path, 'rb') as f:
            return code, composed(text(f.read()))

    def short(self, path):
        """`path` in the copy, as it is called in the repository."""
        return os.path.relpath(plain(path), plain(self.work))

    def build(self, job, label):
        """Builds one job, and answers its errors and those warnings that say that something is missing."""
        log = '%s-%s-%s.log' % (label, re.sub(r'\W+', '_', job['scheme']), job['configuration'] or 'tests')
        self.say('building %s' % label, scheme='scheme ' + job['scheme'], configuration=job['configuration'] or 'as its tests need it', log=log)
        since = time.time()
        # An archive leaves out what is only there for previews, and is what goes to the App Store.
        action = 'build-for-testing' if job['tests'] else 'archive' if job['configuration'] == 'Release' else 'build'
        flags = [] if any(a.startswith('OTHER_CFLAGS=') for a in self.base) else ['OTHER_CFLAGS=$(inherited) ' + ' '.join('-W%s -Wno-error=%s' % (w, w) for w in WATCHED)]
        args = self.of(job) + ['-destination', job['destination'], '-IDEBuildingContinueBuildingAfterErrors=YES', 'CODE_SIGNING_ALLOWED=NO', 'COMPILER_INDEX_STORE_ENABLE=YES'] + flags
        to = ['-archivePath', os.path.join(self.archives(label), re.sub(r'\W+', '_', job['scheme']) + '.xcarchive')] if action == 'archive' else []
        code, out = self.xcodebuild(log, action, *args, *to)
        if code != 0 and action == 'archive' and re.search(r'not currently configured for the archive action', out):
            code, out = self.xcodebuild(log, 'build', *args)
        if code != 0 and job['tests'] and label == 'before':
            # Tests that are broken already say nothing about the change, and the app can be fine.
            none = re.search(r'not currently configured for the (build-for-testing|test) action', out)
            why = next((line.strip() for line in out.splitlines() if 'error:' in line), 'xcodebuild ended with %d' % code)
            job['tests'] = False
            self.open.append('%s has no tests' % job['scheme'] if none else 'the tests of %s do not build, before anything is changed: %s' % (job['scheme'], why[:300]))
            code, out = self.xcodebuild(log, 'build', *args)
        if code == 0 and job['tests'] and label == 'before' and not self.has_tests():
            job['tests'] = False
            self.open.append('%s has no tests' % job['scheme'])
        found = {'errors': [], 'warnings': set()}
        for line in out.splitlines():
            m = re.match(r'(/.*?):(\d+):(?:\d+:)? (?:fatal )?(error|warning): (.*)', line)
            if m and (m.group(3) == 'error' or any('[-W%s' % w in line for w in WATCHED + PARTS_OF_THEM)):
                path = self.short(m.group(1))
                if m.group(3) == 'error':
                    found['errors'].append((path, int(m.group(2)), m.group(4)))
                else:
                    found['warnings'].add((path, m.group(4)))
            elif re.match(r'(ld: |Undefined symbol|error: |.*: error: )', line):
                found['errors'].append(('', 0, line.strip().replace(self.work + '/', '').replace(plain(self.work) + '/', '')))
        found['errors'] = list(dict.fromkeys(found['errors']))
        # A file that is missing now because of another mistake says nothing new.
        first = [e for e in found['errors'] if not re.search(FOLLOWING, e[2])]
        found['errors'] = first or found['errors']
        if code != 0 and not found['errors']:
            found['errors'] = [('', 0, line.strip()) for line in out.splitlines() if 'error' in line.lower() or 'requires' in line][-5:] or [('', 0, 'xcodebuild ended with %d' % code)]
        job['seconds_%s' % label] = round(time.time() - since)
        return code == 0, found

    def has_tests(self):
        """Whether anything built so far has tests in it."""
        return any(f.endswith('.xctest') for _, folders, _ in os.walk(os.path.join(self.dd, 'Build', 'Products')) for f in folders)

    def archives(self, label):
        return os.path.join(self.out, 'archives-' + label)

    def build_all(self, label):
        errors, warnings = [], set()
        run('rm', '-rf', self.archives(label))
        for job in self.jobs:
            good, found = self.build(job, label)
            warnings |= {(job['scheme'], job['configuration']) + w for w in found['warnings']}
            if not good:
                errors += found['errors']
                break
        return errors, warnings

    def scan(self, only=None):
        """Makes the patch, without what was taken back, and answers how many declarations it takes out."""
        args = [self.littmann, 'dead-code', self.source, '--patch', self.patch, '--quiet', '--limit', '200']
        # A workspace above the repository says which packages beside it are the app's.
        workspace = self.base[self.base.index('-workspace') + 1] if '-workspace' in self.base else None
        if workspace and os.path.commonpath([self.source, workspace]) != self.source and not any(a.split('=')[0] == '--workspace' for a in self.finder):
            args += ['--workspace', workspace]
        packages = os.path.join(self.base[self.base.index('-clonedSourcePackagesDirPath') + 1] if '-clonedSourcePackagesDirPath' in self.base else os.path.join(self.dd, 'SourcePackages'), 'checkouts')
        if os.path.isdir(packages) and os.listdir(packages):
            args += ['--packages', packages]
        for k in self.kept:
            args += ['--keep', k]
        args += self.finder if only is None else self.without_choice()
        for i in only or []:
            args += ['--only', i]
        r = run(*args)
        if r.returncode != 0:
            raise Stop(2 if r.returncode == 2 else 70, 'setup', text(r.stderr).strip()[-600:] or 'littmann ended with %d' % r.returncode)
        report = json.loads(text(r.stdout))
        with open(self.patch + '.json') as f:
            removed = json.load(f)
        self.items, self.changed, self.report = removed['items'], removed['files'], report
        return report['patch']

    def without_choice(self):
        """What littmann was given, but for what says what goes."""
        out, skip = [], False
        for a in self.finder:
            if not skip and a not in ('--take-settled', '--take-agreed', '--only', '--also') and not a.startswith(('--only=', '--also=')):
                out.append(a)
            skip = a in ('--only', '--also') and not skip
        return out

    def named(self, args):
        """Where --only and --also in `args` say what goes: the place of each, what stands in front of it there, and the name or the id."""
        for i, a in enumerate(args):
            if a.startswith(('--only=', '--also=')):
                yield (i, a[:len('--only=')], a[len('--only='):])
            elif i and args[i - 1] in ('--only', '--also'):
                yield (i, '', a)

    def with_ids(self, args):
        """The same with ids in place of names. All that littmann answers is about an id, and only littmann knows which one a name means:
        of what should go and has to stay, it says just that."""
        out = list(args)
        for i, front, name in self.named(args):
            if not name.startswith('dead_code:'):
                self.kept = [name]
                out[i] = front + self.scan([name])['left_out'][0]['id']
        self.kept = []
        return out

    def take_out(self, patch):
        if patch['declarations'] == 0:
            return
        r = run('sh', '-c', patch['apply_cmd'], env={k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')})
        # Git answers 0 when it skipped every file, so only the files themselves say whether it did something. Nobody else changes them here.
        v = run(self.littmann, 'dead-code', self.source, '--verify', self.patch + '.json', '--quiet', '--limit', '1')
        if r.returncode != 0 or v.returncode != 0 or json.loads(text(v.stdout))['verification']['other_files_total']:
            raise Stop(70, 'review', 'the patch did not do what it says: %s %s' % (text(r.stderr)[-300:], text(v.stdout)[-600:]))

    def bring_back(self, item, because):
        """`item` stays, because of what somebody other than littmann knows."""
        if item['id'] in self.kept:
            return
        self.kept.append(item['id'])
        self.took_back.append({'id': item['id'], 'name': item['name'][:200], 'confidence': item['confidence'], 'because': because[:300]})
        wrong = [t for t in self.took_back if t['confidence'] == 'high']
        if len(wrong) > max(MOST_WRONG, self.counts.get('declarations', 0) // 100):
            raise Stop(1, 'review', 'littmann was wrong about %d things that it called certain. Something about this project is unlike others, so nothing should be taken out on its word. Please report this' % len(wrong))

    def make_reader(self):
        """The program that reads the index of the compiler. Without it nothing here is proven, so nobody waits for a build before that is known."""
        self.reader = os.path.join(self.out, 'witness')
        # It knows about DEVELOPER_DIR, also when somebody has written the path of the app there.
        tools = text(run('xcode-select', '-p').stdout).strip() + '/Toolchains/XcodeDefault.xctoolchain/usr/lib'
        r = run('xcrun', 'clang', '-O2', '-o', self.reader, os.path.join(HERE, 'witness.c'), '-L' + tools, '-lIndexStore', '-framework', 'CoreFoundation', '-Wl,-rpath,' + tools)
        if r.returncode != 0:
            raise Stop(2, 'setup', 'cannot compile witness.c, which reads the index of the compiler: %s' % text(r.stderr).strip()[:400])

    def ask_compiler(self):
        """The index of the build says who refers to what, whatever littmann thinks."""
        store, reader = os.path.join(self.out, 'index'), self.reader
        if not os.path.isdir(store):
            self.reasons.append('the build has left no index of the compiler to compare with')
            return
        ranges = os.path.join(self.out, 'ranges.tsv')
        with open(ranges, 'w') as f:
            for item in self.items:
                for p in item['places'] + item.get('previews', []):
                    f.write('%s\t%d\t%d\t%s\n' % (os.path.join(self.source, p['path']), p['line'], p['end_line'], item['id']))
            # `@class LGShop;` in a header that goes is no use of LGShop, and neither is one that goes from a header that stays.
            for gone in self.changed:
                if gone['after'] is None:
                    f.write('%s\t1\t%d\t-\n' % (os.path.join(self.source, gone['path']), 2 ** 31 - 1))
            self.write_lines(f, self.lines_of_patch()[0])
        lines = [line.split('\t') for line in text(run(reader, store, ranges).stdout).splitlines()]
        if not any(x[0] == 'read' and int(x[1]) > 0 for x in lines):
            self.reasons.append('the index of the compiler could not be read')
            return
        self.index_read = True
        by_id = {i['id']: i for i in self.items}
        # A build says nothing about code that is not in it: the scheme of another app, or an `#if` that is off.
        seen = {x[1] for x in lines if x[0] == 'seen'}
        code = [i for i in self.items if i['kind'] not in ('interface_file', 'source_file')]
        unseen = [i['name'] for i in code if i['id'] not in seen]
        if code and len(unseen) == len(code):
            self.reasons.append('none of these schemes compiles any of the code that goes, so their builds prove nothing about it. `xcodebuild -list` has the others')
        elif unseen:
            more = len(unseen) - 5
            self.open.append('these schemes do not compile %d of the %d declarations in code: %s%s' % (len(unseen), len(code), ', '.join(unseen[:5]), ' and %d more' % more if more > 0 else ''))
        for x in lines:
            item = by_id.get(x[1])
            if not item or x[0] in ('read', 'seen'):
                continue
            # The header that Xcode writes for the Swift code says again what that declares, and is written anew without it.
            if x[0] == 'uses' and x[3].endswith('-Swift.h') and x[3].startswith(plain(self.dd) + '/'):
                continue
            if x[0] == 'uses':
                self.bring_back(item, 'for the compiler, %s:%s refers to %s' % (self.short(x[3]), x[4], x[2]))
            elif item['kind'] in ('method', 'property', 'function') and re.split(r'[(:]', x[2])[0] in item['name']:
                self.bring_back(item, 'the compiler says that it is %s, which something else declares and can call' % x[3])

    def lines_of_patch(self):
        """By path the lines that the patch takes out, counted as they were, and those that it puts in, counted as they are then."""
        gone, came, _ = self.rows_of_patch()
        return gone, came

    def rows_of_patch(self):
        """The same, and what each line has that goes: a line that begins with two dashes looks like the head of a file there."""
        gone, came, texts, old, new, was, now = {}, {}, {}, None, None, 0, 0
        at_old = at_new = 0
        with open(self.patch, 'rb') as f:
            rows = text(f.read()).split('\n')
        for row in rows:
            if was > 0 or now > 0:
                if row.startswith('-'):
                    gone.setdefault(old, []).append(at_old)
                    texts[(composed(old), at_old)] = row[1:]
                    at_old, was = at_old + 1, was - 1
                elif row.startswith('+'):
                    came.setdefault(new, []).append(at_new)
                    at_new, now = at_new + 1, now - 1
                elif not row.startswith('\\'):
                    at_old, at_new, was, now = at_old + 1, at_new + 1, was - 1, now - 1
                continue
            m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', row)
            if m:
                at_old, at_new = int(m.group(1)), int(m.group(3))
                was, now = (int(m.group(k) if m.group(k) is not None else 1) for k in (2, 4))
            elif row.startswith('--- '):
                old = unquoted(row[4:])
            elif row.startswith('+++ '):
                new = unquoted(row[4:])
        return gone, came, texts

    def write_lines(self, f, lines):
        """Writes `lines`, numbers by path, as ranges that belong to nothing in the list."""
        for path, all_of in lines.items():
            first = last = None
            for n in all_of + [None]:
                if first is not None and n != last + 1:
                    f.write('%s\t%d\t%d\t-\n' % (os.path.join(self.source, path), first, last))
                    first = None
                first, last = n if first is None else first, n

    def meanings(self, store, lines, name):
        """What the index in `store` says that everything outside of `lines` refers to: by path a number for all of it. And what each type has for what a
        protocol, or the class above it, asks for: outside of `lines`, and in there, with all that is declared in there."""
        ranges, said, given, front = os.path.join(self.out, name), {}, {'gives': {}, 'gave': {}, 'went': set()}, plain(self.source) + '/'
        with open(ranges, 'w') as f:
            self.write_lines(f, lines)
        for line in text(run(self.reader, store, ranges, 'meant').stdout).splitlines():
            x = line.split('\t')
            if x[1].startswith(front):
                if x[0] == 'meant':
                    said.setdefault(x[1], set()).add(x[2])
                elif x[0] == 'went':
                    given['went'].add(x[2])
                else:
                    given[x[0]].setdefault((x[6], x[5]), {})[x[4]] = x[1:4]
        return said, given, ranges

    def compare_meaning(self):
        """What stays, and means something other than before: a call gets another function once the one that fitted better is gone, and a protocol another
        default. The compiler finds nothing wrong with that. Each with the name, and a sentence."""
        stores = os.path.join(self.out, 'index'), os.path.join(self.dd, 'Index.noindex', 'DataStore')
        if not all(os.path.isdir(s) for s in stores):
            self.reasons.append('there is no index of the compiler to compare what the rest means')
            return []
        gone, came = self.lines_of_patch()
        (was, gave, one), (now, gives, other) = self.meanings(stores[0], gone, 'gone.tsv'), self.meanings(stores[1], came, 'came.tsv')
        away = {plain(os.path.join(self.source, f['path'])) for f in self.changed if f['after'] is None}
        out = []
        for path in sorted(set(was) - away):
            if path not in now:
                # A header is only read when somebody asks for it, and of a source without any code, the compiler writes nothing down.
                if re.search(r'\.(swift|mm?|c|cc|cpp|cxx)$', path) and self.says_something(path):
                    out.append(('', '%s is not compiled anymore' % self.short(path)))
            elif was[path] != now[path]:
                out += self.shifts(path, stores, (one, other))
        for path, line, name in moved(gave, gives):
            out.append((name, '%s:%s: `%s` comes from another place now, for a protocol or a class that asks for it' % (self.short(path), line, name)))
        self.compared = {'files': len(set(was) & set(now)), 'same': not out}
        self.given = gave, gives
        return out

    def says_something(self, path):
        """Whether there is code in the source at `path` of the copy, as it is now."""
        try:
            with open(path, 'rb') as f:
                return has_code(f.read())
        except OSError:
            return True

    def shifts(self, path, stores, ranges):
        """The names in one file that refer to something else now."""
        both = []
        for store, lines in zip(stores, ranges):
            found = {}
            for line in text(run(self.reader, store, lines, 'meant', path).stdout).splitlines():
                _, at, name, usr = line.split('\t')[:4]
                found.setdefault((name, usr), []).append(at)
            both.append(found)
        was, now = both
        out = [(k[0], '%s:%s: `%s` is another declaration than before, on a line that nobody has changed' % (self.short(path), at[0], k[0])) for k, at in sorted(now.items()) if len(at) > len(was.get(k, []))]
        return out or [(k[0], '%s does not refer to `%s` anymore, on a line that nobody has changed' % (self.short(path), k[0])) for k, at in sorted(was.items()) if len(at) > len(now.get(k, []))]

    def named_like(self, name):
        """What goes and is called `name`, whatever it takes."""
        first = re.split(r'[(:]', name)[0]
        return [i for i in self.items if first and first == re.split(r'[(:]', re.sub(r'^[-+]\[\S+ (.*)\]$', r'\1', i['name']))[0].split('.')[-1]]

    def trace(self, errors, new):
        """What the errors and the new warnings are about, by the names in them and on their lines."""
        found = {}
        for path, line, message in [(p, l, m) for p, l, m in errors] + [(w[2], 0, w[3]) for w in new]:
            # Names stand in quotes. The rest is English: `Did you forget to declare this file` is not about a method called `forget`.
            quoted = re.findall(r"""'([^']*)'|"([^"]*)"|\u2018([^\u2019]*)\u2019|\u201c([^\u201d]*)\u201d""", message)
            said = words(' '.join(x for q in quoted for x in q)) if quoted else words(message) if re.match(r'(ld: |Undefined symbol)', message) else set()
            near = set()
            try:
                with open(os.path.join(self.work, path), 'rb') as f:
                    near = words(' '.join(text(f.read()).splitlines()[max(line - 2, 0):line + 1])) if line else set()
            except OSError:
                pass
            for item in self.items:
                own = [w for w in re.split(r'\W+', re.sub(r'\(.*', '', item['name'])) if len(w) > 2]
                last = own[-1:] if item['name'][:1] not in '-+' else own[1:]
                files = {os.path.basename(p['path']) for p in item['places']}
                if set(last) & said or any(f in message for f in files) or set(last) & near:
                    found.setdefault(item['id'], (item, told((path, line, message))))
        return list(found.values())

    def last_users(self, new):
        """Whose lines have the names in the new warnings. `unused function 'LGHelp'` is about something that stays, and has lost whoever used it."""
        names = {x for w in new for x in re.findall(r"'([^']+)'", w[3])}
        texts, found = self.rows_of_patch()[2], []
        for item in self.items:
            own = ' '.join(texts.get((composed(p['path']), n), '') for p in item['places'] for n in range(p['line'], min(p['end_line'], p['line'] + 5000) + 1))
            hit = next((w for w in sorted(new, key=str) if set(re.findall(r"'([^']+)'", w[3])) & words(own)), None) if names else None
            if hit:
                found.append((item, 'without it, the compiler has a new warning: ' + told((hit[2], 0, hit[3]))))
        return found

    def halve(self):
        """Finds one that breaks the build, when no message says which."""
        ids = [i['id'] for i in self.items]
        while len(ids) > 1:
            half = ids[:len(ids) // 2]
            self.renew(False)
            self.take_out(self.scan(half))
            errors, new = self.build_all('after')
            ids = half if errors or new - self.before else ids[len(ids) // 2:]
        self.renew(False)
        return ids[0]

    def build_before(self):
        """Builds the project as it is, and runs its tests. Answers how these went."""
        kept = os.path.join(self.out, 'before.json')
        parts = [os.path.join(self.out, n) for n in ('products', 'index')]
        try:
            with open(kept) as f:
                was = json.load(f)
            if was['state'] == self.state and all(os.path.isdir(p) for p in parts):
                self.say('nothing has changed since it was built before')
                self.jobs, self.open, self.before = was['jobs'], was['open'], {tuple(w) for w in was['warnings']}
                return was['tests']
        except (OSError, ValueError, KeyError):
            pass
        if os.path.exists(kept):
            os.remove(kept)
        errors, self.before = self.build_all('before')
        if errors:
            self.look_beside(' '.join(e[2] for e in errors))
            raise Stop(3, 'broken_before', 'the project does not build before anything is changed: ' + '; '.join(told(e) for e in errors[:3]))
        for built, place in zip((os.path.join(self.dd, 'Build', 'Products'), os.path.join(self.dd, 'Index.noindex', 'DataStore')), parts):
            run('rm', '-rf', place)
            if os.path.isdir(built):
                self.clone(built, place)
        tests = self.test('before') if self.runs_tests else None
        with open(kept, 'w') as f:
            json.dump({'state': self.state, 'jobs': self.jobs, 'open': self.open, 'warnings': sorted(self.before, key=str), 'tests': tests}, f)
        return tests

    def look_beside(self, said):
        """Stops when the copy lacks something that lies beside the repository, such as a local package at ../Kit."""
        for place in {self.out, plain(self.out)}:
            for m in re.finditer(re.escape(place) + r'/([^/\s\'":]+)', said):
                if m.group(1) not in ('work', 'dd', 'pristine') and not os.path.exists(os.path.join(self.out, m.group(1))):
                    raise Stop(2, 'setup', '%s lies beside the repository, so the copy does not have it. Set LITTMANN_PROJECT to a folder that has both in it' % m.group(1))

    def take_edits(self):
        """Writes what has changed since `self.since` as a patch, with files that git does not know yet, and takes it back in the copy."""
        # An index and a store of its own: the repository of the project stays as it is.
        store = os.path.join(self.out, 'objects')
        run('rm', '-rf', store)
        os.makedirs(store)
        real = text(run('git', 'rev-parse', '--git-path', 'objects', cwd=self.repository).stdout).strip()
        env = dict({k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE')}, GIT_INDEX_FILE=os.path.join(store, 'index'), GIT_OBJECT_DIRECTORY=store, GIT_ALTERNATE_OBJECT_DIRECTORIES=os.path.join(self.repository, real))
        git = lambda *a: run('git', '-c', 'core.quotePath=false', *a, cwd=self.repository, env=env)
        commit = text(git('rev-parse', '--verify', '--quiet', self.since + '^{commit}').stdout).strip()
        if not commit:
            raise Stop(2, 'setup', 'there is no commit %s' % self.since)
        # What others have added to `main` since this branch began was not taken out here.
        commit = text(git('merge-base', commit, 'HEAD').stdout).strip() or commit
        if git('read-tree', 'HEAD').returncode != 0 or git('add', '-A', '.').returncode != 0:
            raise Stop(2, 'setup', 'git cannot say what has changed since %s' % self.since)
        # Whatever somebody has told git about how a diff looks, this one has to be read again.
        diff = lambda *a: git('-c', 'diff.noprefix=false', '-c', 'diff.mnemonicPrefix=false', 'diff', '--cached', '--no-renames', '--no-ext-diff', '--no-textconv', '--no-color', '--submodule=short', '--src-prefix=a/', '--dst-prefix=b/', '--unified=3', *a, commit).stdout
        with open(self.patch, 'wb') as f:
            f.write(diff('--binary'))
        rows = [r.split('\t') for r in text(diff('--name-status')).splitlines()]
        self.changed = [{'path': unquoted(r[1], ()), 'after': None if r[0] == 'D' else ''} for r in rows if len(r) > 1]
        # `:160000 160000 1f2e 3d4c M\tKit` is a submodule at another commit. Its files are no part of this repository, so nobody takes that back here.
        rows = [r[1:].split('\t', 1) for r in text(diff('--raw')).splitlines() if r.startswith(':') and '\t' in r]
        self.modules = [unquoted(r[1], ()) for r in rows if '160000' in r[0].split()[:2]]
        self.state = hashlib.sha256(('%s since %s' % (self.state, commit)).encode()).hexdigest()
        return bool(self.changed)

    def back_then(self):
        """Makes the copy what the project was before these changes."""
        r = run('git', '-c', 'core.autocrlf=false', 'apply', '-R', '--whitespace=nowarn', self.patch, cwd=self.source, env=dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(self.source)))
        if r.returncode != 0:
            raise Stop(70, 'review', 'the changes cannot be taken back in the copy: %s' % text(r.stderr)[-300:])

    def prove_edits(self):
        """The same for what somebody has changed by hand. Nobody takes any of it back here."""
        if not self.take_edits():
            return 'nothing'
        gone, came = self.lines_of_patch()
        self.counts = {'declarations': 0, 'lines_removed': sum(map(len, gone.values())), 'files_changed': len([c for c in self.changed if c['after'] is not None]), 'files_deleted': len([c for c in self.changed if c['after'] is None])}
        self.back_then()
        self.fetch()
        before = self.build_before()
        self.renew(True)
        errors, now = self.build_all('after')
        if errors:
            raise Stop(1, 'review', 'the project does not build with these changes: ' + '; '.join(told(e) for e in errors[:3]))
        self.reasons += ['the compiler has a new warning: ' + told((w[2], 0, w[3])) for w in sorted(now - self.before, key=str)[:10]]
        self.say('comparing what the rest means')
        self.reasons += [why for _, why in self.compare_meaning()]
        for path, line, name in given_up(*self.given) if self.given else []:
            self.reasons.append('%s:%s was `%s`, which a protocol or the class above it asks for, and the type there has nothing of its own for that now' % (self.short(path), line, name))
        self.reasons += ['%s is a submodule, and was at another commit then. Both builds had it as it is now, so nothing is proven about what has changed in there: run this in its own repository' % m for m in self.modules]
        return self.judge(before, now, list(self.open))

    def fetch(self):
        self.say('fetching packages')
        for scheme in dict.fromkeys(j['scheme'] for j in self.jobs):
            code, said = self.xcodebuild('packages.log', '-resolvePackageDependencies', '-scheme', scheme)
            # There is nothing to build: no such scheme, project or folder.
            wrong = re.search(r'xcodebuild: error: (.*(?:scheme named|does not exist|does not contain|cannot be opened|must specify|option)[^\n]*)', said) if code else None
            if wrong:
                raise Stop(2, 'setup', wrong.group(1).replace(self.work, self.root)[:400])
            if code:
                self.look_beside(said)

    def prove(self):
        self.copy()
        self.make_reader()
        if self.since:
            return self.prove_edits()
        self.fetch()
        self.say('looking for dead code')
        self.finder = self.with_ids(self.finder)
        patch = self.scan()
        self.counts = {k: patch[k] for k in ('declarations', 'lines_removed', 'files_changed', 'files_deleted')}
        if patch['declarations'] == 0:
            return 'review' if self.left_named() else 'nothing'
        before = self.build_before()
        opened = list(self.open)
        self.say('asking the index of the compiler')
        self.ask_compiler()
        whole = True
        for _ in range(ROUNDS):
            self.renew(whole)
            if self.kept:
                patch = self.scan()
            if patch['declarations'] == 0:
                self.counts = {k: patch[k] for k in self.counts}
                return 'review' if self.wrong() or self.left_named() else 'nothing'
            self.take_out(patch)
            errors, now = self.build_all('after')
            if not whole and not errors and not now - self.before:
                # Only what a round had changed was built. What counts is all of it.
                self.renew(True)
                self.take_out(patch)
                errors, now = self.build_all('after')
            whole = False
            new = now - self.before
            if not errors and not new:
                self.say('comparing what the rest means')
                moved = self.compare_meaning()
                guilty = [(i, why) for name, why in moved for i in self.named_like(name)]
                if not guilty:
                    self.reasons += [why for _, why in moved]
                    break
                for item, why in guilty:
                    self.bring_back(item, 'without it, ' + why)
                continue
            guilty = self.trace(errors, new) or ([] if errors else self.last_users(new))
            if not guilty:
                one = self.halve()
                patch = self.scan()
                why = 'the build fails without it: ' + errors[0][2] if errors else 'without it, the compiler has a new warning: ' + sorted(new, key=str)[0][3]
                guilty = [(i, why) for i in self.items if i['id'] == one]
            for item, why in guilty:
                self.bring_back(item, why)
        else:
            raise Stop(1, 'review', 'the build still fails after %d rounds' % ROUNDS)
        self.counts = {k: patch[k] for k in ('declarations', 'lines_removed', 'files_changed', 'files_deleted')}
        return self.judge(before, now, opened)

    def judge(self, before, now, opened):
        """What a build that works does not say, and what all of it comes to."""
        self.say('comparing the apps')
        self.compare_products()
        after = self.test('after') if before is not None else None
        if before is not None:
            self.compare_tests(before, after)
        elif any(j['tests'] for j in self.jobs):
            self.open.append('no test ran: name a device with -destination to have them run')
        self.open.append('no build sees what is only found by its name while the app runs, such as a screen that a file or a server names')
        self.left_named()
        self.after = {'jobs': [dict(j) for j in self.jobs], 'open': opened, 'warnings': sorted(now, key=str), 'tests': after}
        return 'review' if self.wrong() or self.reasons else 'proven' if before else 'builds'

    def left_named(self):
        """Whether something that was asked for by its name or its id stays, which is a reason to look."""
        named = {x for _, _, x in self.named(self.finder)}
        own = {t['id'] for t in self.took_back}
        left = [(x['id'], x['reason']) for x in (self.report.get('patch') or {}).get('left_out', []) if x['id'] in named and x['id'] not in own]
        left += [('%s (%s)' % (t['name'], t['id']), t['because']) for t in self.took_back if t['id'] in named]
        said = ['%s stays, although it was asked for: %s' % x for x in left]
        self.reasons += [s for s in said if s not in self.reasons]
        return bool(left)

    def wrong(self):
        """Whether littmann was wrong about something that it called certain, which is a reason to look."""
        names = [t['name'] for t in self.took_back if t['confidence'] == 'high']
        if names:
            self.reasons.append('littmann called %s certain, but something needs that: `taken_back` says what. It stays. Look at the rest of the patch with that in mind' % ', '.join(names[:3] + (['%d more' % (len(names) - 3)] if len(names) > 3 else [])))
        return bool(names)

    # The built apps.
    def bundles(self, root):
        for top, folders, _ in os.walk(root):
            for f in list(folders):
                if f.endswith(('.app', '.framework', '.appex', '.xctest', '.bundle')) and os.path.relpath(top, root).split('/')[0] != 'PackageFrameworks':
                    if f.endswith(('.app', '.framework')):
                        yield os.path.relpath(os.path.join(top, f), root)
                    folders.remove(f)

    def symbols(self, path):
        """The classes in a binary by its symbols, those of Swift and those of Objective-C. The list that Objective-C has for itself lacks a class
        of Swift whose superclass only the running app can make, such as `UIHostingController<Row>`. An archive has the symbols beside the app."""
        beside = os.path.join(path.split('.xcarchive/')[0] + '.xcarchive', 'dSYMs', os.path.basename(os.path.dirname(path)) + '.dSYM', 'Contents', 'Resources', 'DWARF', os.path.basename(path))
        said = text(run('xcrun', 'nm', '-jU', beside if os.path.isfile(beside) else path).stdout).splitlines()
        spoken = subprocess.run(['xcrun', 'swift-demangle', '-compact'], input='\n'.join(s for s in said if s.startswith('_$s') and s.endswith('CMn')).encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        front = 'nominal type descriptor for '
        return {line[len(front):] for line in text(spoken).splitlines() if line.startswith(front)}, {s.split('$_', 1)[1] for s in said if s.startswith('__OBJC_CLASS_RO_$_')}

    def facts(self, bundle):
        """What the system sees of a built app: its classes, what each answers to, what it is linked with, and its files."""
        classes, own, links, files, size, named, swift, objc = {}, set(), set(), set(), 0, {}, set(), set()
        for top, folders, names in os.walk(bundle):
            folders[:] = [f for f in folders if not f.endswith('.xctest')]
            for n in names:
                path = os.path.join(top, n)
                if os.path.islink(path):
                    continue
                size += os.path.getsize(path)
                files.add(os.path.relpath(path, bundle))
                with open(path, 'rb') as f:
                    data = f.read()
                if data[:4] in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe'):
                    theirs = self.symbols(path)
                    swift |= theirs[0]
                    objc |= theirs[1]
                    links |= {(n, m) for m in re.findall(r'^\s+(?:[\w-]+\s+)*(/\S+)$', text(run('xcrun', 'dyld_info', '-linked_dylibs', path).stdout), re.M)}
                    current = None
                    for line in text(run('xcrun', 'dyld_info', '-objc', path).stdout).splitlines():
                        # What a protocol asks for is no method of a class, and its description goes with the last class that has it.
                        if re.match(r'\s*@protocol\b', line):
                            current = None
                        # `@interface NSString(LGText)` is a category, and the class is of somebody else.
                        m = re.match(r'\s*@interface ([^\s(:]+)\s*(\()?', line)
                        if m:
                            current = m.group(1)
                            classes.setdefault(current, set())
                            if not m.group(2):
                                own.add(current)
                        m = re.search(r'[-+]\[(\S+?)(?:\(\S*\))? ([^\]]+)\]', line)
                        if m and current:
                            classes.setdefault(m.group(1), set()).add(m.group(2))
                elif n.endswith(('.nib', '.plist', '.mom', '.cdm', '.actionsdata')) or '.nib' in top:
                    for w in set(re.findall(rb'[A-Za-z_][\w$]{3,}', data)):
                        named.setdefault(w, os.path.relpath(path, bundle))
        return classes, links, files, size, named, own, swift, objc

    def compare_products(self):
        """What a green build does not say: classes, methods and files that are gone although nobody took them out."""
        cut = '\n'.join(self.rows_of_patch()[2].values())
        # Only what the lines declare is meant to be gone. A class that they use can be gone too, once nothing else names it, and that is a loss.
        gone = {w for item in self.items for w in words(item['name'])}
        gone |= {m.group(1) for m in re.finditer(r'(?:\b(?:class|struct|enum|actor|protocol|extension|func|var|let|case|typealias)|@(?:interface|implementation|protocol|dynamic|synthesize))\s+(?:[\w.]*\.)?`?(\w+)', cut)}
        gone |= {m.group(1) for m in re.finditer(r'^\s*[-+]\s*(?:\([^)]*(?:\([^)]*\)[^)]*)*\)\s*)?(\w+)', cut, re.M)}
        gone |= {m.group(1) for m in re.finditer(r'^\s*@property\b[^;]*?(\w+)\s*(?:[A-Z_]+(?:\([^)]*\))?\s*)*;', cut, re.M)} | {w for m in re.finditer(r'(?:@objc|(?:getter|setter)\s*=|NS_SWIFT_NAME)\s*\(?([\w:.]+)', cut) for w in words(m.group(1))}
        interfaces = {re.sub(r'(~\w+)?\.\w+$', '', os.path.basename(i['name'])) for i in self.items if i['kind'] == 'interface_file'}
        deleted = {os.path.basename(f['path']) for f in self.changed if f['after'] is None}
        lost_classes, lost_ones = set(), set()
        pairs = [(os.path.join(self.out, 'products'), os.path.join(self.dd, 'Build', 'Products')), (self.archives('before'), self.archives('after'))]
        for old, new, b in [(old, new, b) for old, new in pairs for b in self.bundles(old)]:
            if not os.path.isdir(os.path.join(new, b)):
                self.reasons.append('%s is not built anymore' % b)
                continue
            was, now = self.facts(os.path.join(old, b)), self.facts(os.path.join(new, b))
            if b.endswith('.app') and ('Release' in b or '.xcarchive' in b) or not self.app:
                self.app = {'path': b, 'bytes_before': was[3], 'bytes_after': now[3]}
            lost = was[5] - now[5]
            for c in sorted(lost):
                if parts_of(c) & gone:
                    lost_classes.add(c)
                else:
                    self.reasons.append('%s lost the class %s, which the patch does not take out. Something that goes may have been the last to name it, and then the linker leaves it out: look whether something finds it by its name' % (b, c))
            # Of those of Swift, only their symbols say all.
            lost_ones |= was[6] - now[6] | was[7] - now[7]
            for c in sorted(was[6] - now[6]):
                # `Row #1 in Case.Shop.(titles in _0E4C)() -> [Swift.String]` is one in a function.
                local = re.match(r'(\w+) #\d+ in ', c)
                last = local.group(1) if local else re.sub(r'\((\w+) in \w+\)', r'\1', c).split('.')[-1]
                if last not in gone and not any(last in x for x in lost):
                    self.reasons.append('%s lost the class %s, which the patch does not take out. Something that goes may have been the last to name it, and then it is not in the app anymore: look whether something finds it by its name' % (b, c))
            for c in sorted(set(was[0]) - lost):
                for s in sorted(was[0][c] - now[0].get(c, set())):
                    first = s.split(':')[0]
                    plain = re.sub(r'^(set|is|get)(?=[A-Z])', '', first)
                    if s.startswith('.cxx') or any(first == w or first.startswith(w + 'With') or first.startswith(w) and len(w) > 3 or plain[:1].lower() + plain[1:] == w for w in gone):
                        continue
                    self.reasons.append('%s lost -[%s %s], which the patch does not name' % (b, c, s))
            for f in sorted(was[2] - now[2]):
                # A header that others get went with its file.
                if os.path.basename(f) not in deleted and not any(part.split('.')[0].split('~')[0] in interfaces for part in f.split('/')) and '_CodeSignature' not in f:
                    self.reasons.append('%s lost the file %s' % (b, f))
            for binary, library in sorted(was[1] - now[1]):
                name = os.path.basename(library)
                sdk = text(run('xcrun', '--sdk', 'iphoneos', '--show-sdk-path').stdout).strip()
                try:
                    with open('%s/System/Library/Frameworks/%s.framework/%s.tbd' % (sdk, name, name), errors='replace') as f:
                        theirs = classes_in(f.read())
                except OSError:
                    theirs = set()
                missed = next((c for c in sorted(theirs) if c.encode() in now[4]), None)
                if missed:
                    self.reasons.append('%s is not linked with %s anymore, and %s in it names the class %s from there' % (b, name, now[4][missed.encode()], missed))
            for c in lost:
                short = re.sub(r'^_Tt[A-Z]+\d+\w*?\d+(?=[A-Z_])', '', c)
                where = now[4].get(c.encode()) or now[4].get(short.encode())
                if where:
                    self.reasons.append('%s in %s still names the class %s' % (where, b, short))
            if b.endswith('.app') and not self.since:
                v = run(self.littmann, 'dead-code', self.source, '--verify', self.patch + '.json', '--artifact', os.path.join(new, b), '--quiet', '--limit', '5')
                if v.returncode in (0, 1):
                    said = json.loads(text(v.stdout))['verification'] or {}
                    for x in said.get('leftovers', []):
                        self.reasons.append('%s still has the name %s' % (os.path.relpath(x['path'], new) if os.path.isabs(x['path']) else x['path'], x['name']))
                    if said.get('unseen_names'):
                        more = said['unseen_names_total'] - len(said['unseen_names'])
                        self.open.append('%s does not tell whether these are gone: %s%s' % (b, ', '.join(said['unseen_names']), ' and %d more' % more if more > 0 else ''))
                else:
                    self.reasons.append('%s could not be searched: %s' % (b, text(v.stderr)[-200:]))
        self.app['classes_gone'] = len(lost_ones) or len(lost_classes)
        if not self.app.get('path'):
            self.open.append('no app was built, so there was none to compare')

    # The tests.
    def ran(self, job, label, *more):
        """Runs the tests of one job, or those that `more` names, and answers what Xcode says about them, or nothing."""
        bundle = os.path.join(self.out, '%s-%s.xcresult' % (label, re.sub(r'\W+', '_', job['scheme'])))
        run('rm', '-rf', bundle)
        self.xcodebuild('tests-%s.log' % label, 'test-without-building', *self.of(job), '-destination', self.device, '-resultBundlePath', bundle, *more)
        try:
            return json.loads(text(run('xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', bundle).stdout))
        except ValueError:
            return None

    def test(self, label):
        counts = {'total': 0, 'passed': 0, 'skipped': 0, 'failed': []}
        for job in self.jobs:
            if not job['tests']:
                continue
            self.say('running the tests %s' % label, scheme=job['scheme'])
            s = self.ran(job, label)
            if s is None:
                continue
            counts['total'] += s.get('totalTestCount', 0)
            counts['passed'] += s.get('passedTests', 0)
            counts['skipped'] += s.get('skippedTests', 0)
            counts['failed'] += ['%s/%s' % (f.get('targetName', ''), f.get('testIdentifierString', f.get('testName', ''))) for f in s.get('testFailures', [])]
        return counts

    def compare_tests(self, before, after):
        new = sorted(set(after['failed']) - set(before['failed']))
        steady = []
        for t in new[:10]:
            # One that only sometimes fails says nothing about the change. One that did not run again has said nothing either.
            again = [self.ran(job, 'again', '-only-testing:' + t, '-test-iterations', '3', '-retry-tests-on-failure') for job in self.jobs if job['tests']]
            again = [s for s in again if s and s.get('totalTestCount', 0) > 0]
            if not again or any(s.get('failedTests', 0) for s in again):
                steady.append(t)
        if len(steady) < len(new):
            # Alone it passes. In a run of all of them, what another one leaves behind can be what it fails about.
            whole = set(self.test('once-more')['failed'])
            steady += [t for t in new if t not in steady and t in whole]
        unsteady = [t for t in new if t not in steady]
        self.tests = {'before': before['total'], 'after': after['total'], 'passed_before': before['passed'], 'passed_after': after['passed'], 'skipped_before': before['skipped'], 'skipped_after': after['skipped'], 'failed_before': len(before['failed']), 'new_failures': steady, 'unsteady': unsteady}
        if before['total'] == 0:
            self.reasons.append('no test ran, although there is a device for them')
        if after['total'] < before['total']:
            self.reasons.append('%s ran before and %d after' % (counted(before['total'], 'test'), after['total']))
        self.reasons += ['the test %s fails now' % t for t in steady]
        # One that is skipped now, or expected to fail, has lost what it was there for.
        if not steady and after['passed'] + len(unsteady) < before['passed']:
            self.reasons.append('%s passed before and %d after, and none failed. Skipped: %d before and %d after' % (counted(before['passed'], 'test'), after['passed'], before['skipped'], after['skipped']))

    def keep_patch(self):
        """Puts the patch and its list under a name of their own. The next run writes its own ones, and somebody may apply or check this one tomorrow."""
        with open(self.patch, 'rb') as f:
            path = os.path.join(self.out, 'dead-%s.patch' % hashlib.sha256(f.read()).hexdigest()[:8])
        for end in ('', '.json'):
            shutil.copyfile(self.patch + end, path + end)
        self.patch = path

    def hand_on(self):
        """What was built after is what the next run builds before: the project is that now."""
        if not self.after:
            return
        kept = os.path.join(self.out, 'before.json')
        if os.path.exists(kept):
            os.remove(kept)
        for built, place in ((os.path.join(self.dd, 'Build', 'Products'), os.path.join(self.out, 'products')), (os.path.join(self.dd, 'Index.noindex', 'DataStore'), os.path.join(self.out, 'index')), (self.archives('after'), self.archives('before'))):
            run('rm', '-rf', place)
            if os.path.isdir(built):
                self.clone(built, place)
        with open(kept, 'w') as f:
            json.dump(dict(self.after, state=self.state_of_all()), f)

    def summary(self, doc):
        """The same as `doc` for people: the text of a pull request."""
        n = doc['declarations']
        how = {'proven': 'The app builds before and after, and its tests say the same.', 'builds': 'The app builds before and after. No test ran.'}.get(doc['verdict'], '**Somebody has to look at this first.**')
        whole = bool(doc['compared'])
        lines, files = counted(doc['lines_removed'], 'line'), '%s changed and %d deleted' % (counted(doc['files_changed'], 'file'), doc['files_deleted'])
        out = ['`prove.py` built the project as it was at `%s` and as it is now, and compared both: %s gone, %s.' % (self.since, lines, files) if whole else '`prove.py` was to compare the project as it was at `%s` with what it is now, %s gone, %s, and did not come to the end of that.' % (self.since, lines, files)] if self.since else ['`littmann dead-code` found that nothing uses %s, and `prove.py` took %s out in a copy of the repository: %s, %s.' % ('this declaration' if n == 1 else 'these %d declarations' % n, 'it' if n == 1 else 'them', lines, files), '', '| What goes | Kind | Confidence | Where it was |', '| :--- | :--- | :--- | :--- |']
        out += ['| %s | %s | %s | %s |' % (marked(i['name']), i['kind'].replace('_', ' '), i['confidence'], marked('%s:%d' % (i['path'], i['line'])) if i['path'] else '') for i in doc['items'][:50]]
        if n > len(doc['items'][:50]):
            out.append('\n%s in the list beside the patch.' % counted(n - len(doc['items'][:50]), 'more is', 'more are'))
        out += ['', '## How sure this is', '', how, '']
        for b in doc['builds']:
            # What it did not come to, it says nothing about.
            if b.get('seconds_after') is None and self.since:
                out.append('- %s, %s, for %s: %s' % (marked(b['scheme']), b['configuration'] or 'as the scheme says', b['destination'].replace('generic/platform=', ''), 'not built' if b.get('seconds_before') is None else 'only built, or tried, as it was then'))
                continue
            out.append('- %s, %s, for %s: %s' % (marked(b['scheme']), b['configuration'] or 'as the scheme says', b['destination'].replace('generic/platform=', ''), 'built with its tests' if b['tests'] else 'archived' if b['configuration'] == 'Release' else 'built'))
        out.append('- With %s.' % self.xcode if self.xcode else '- With an Xcode that does not say its version.')
        if self.index_read:
            out.append('- The index of the compiler knows of nothing that stays and refers to any of this.')
        if self.compared and self.compared['same']:
            out.append('- The compiler has read %s, and every name in there means what it meant before.' % counted(self.compared['files'], 'file that stays', 'files that stay'))
        if self.app.get('path'):
            gone, less = self.app.get('classes_gone', 0), self.app['bytes_before'] - self.app['bytes_after']
            size = 'Its files take as many bytes as before' if less == 0 else 'Its files take %s %s' % (counted(abs(less), 'byte'), 'less' if less > 0 else 'more')
            out.append('- %s was compared before and after.%s' % (marked(os.path.basename(self.app['path'])), '' if self.reasons else ' It has lost %s, and nothing that is not in the list above. %s, where Xcode rounds up what belongs to a binary to 16 KB.' % (counted(gone, 'class', 'classes') if gone else 'no class', size)))
        if self.tests:
            out.append('- %s ran before and %d after. %s' % (counted(self.tests['before'], 'test'), self.tests['after'], 'None fails now that did not before.' if not self.tests['new_failures'] else 'These fail now: ' + ', '.join(marked(t) for t in self.tests['new_failures'][:10])))
        for title, lines in (('Look at this first', doc['reasons']), ('What nobody has proven', doc['not_proven']), ('What goes along with it', ['%s %s' % (marked(x['id']), x['reason']) for x in doc['along']]), ('What stays although it was asked for', ['%s %s' % (marked(x['id']), x['reason']) for x in doc['left_out']]), ('Files that declare nothing anymore', ['%s %s' % (marked(x['path']), x['reason']) for x in doc['emptied']])):
            if lines:
                out += ['', '## ' + title, ''] + ['- ' + for_page(x) for x in lines]
        if not self.since:
            out += ['', '## When something has to stay', '', 'Write `// littmann:keep` and why above it, or put its name under `keep` in `.littmann-dead-code.json`, on the branch that this goes to. Otherwise the next run finds it again.']
        return '\n'.join(out) + '\n'

    def title(self):
        """What the change does, in one line: for a commit or a pull request."""
        names = [re.sub(r'\s+', ' ', i['name'].split('/')[-1]) for i in self.items]
        rest = len(names) - 2
        said = ' and '.join(names) if rest <= 0 else '%s, %s and %d more' % (names[0], names[1], rest)
        return 'Take out %s, which nothing uses' % said if len(said) <= 90 else 'Take out %s that nothing uses' % counted(len(names), 'declaration')

    def command(self):
        """The command that applies the patch to the repository itself, and not to the copy."""
        args = shlex.split(self.report['patch']['apply_cmd'])
        args[-1] = self.patch
        i = args.index('-C') + 1
        args[i] = os.path.normpath(os.path.join(self.root, os.path.relpath(os.path.realpath(args[i]), os.path.realpath(self.work))))
        return ' '.join(shlex.quote(a) for a in args)

    def original(self, f):
        """The text of the file `f` of the patch as it was copied."""
        with open(os.path.join(self.pristine, os.path.relpath(self.repository, self.root), f['path']), 'rb') as b:
            return b.read()

    def same_as_copied(self):
        for f in self.changed:
            try:
                with open(os.path.join(self.repository, f['path']), 'rb') as a:
                    if a.read() != self.original(f):
                        return False
            except OSError:
                return False
        return True

    def apply_it(self, doc):
        """Changes the project itself, all of it or nothing, whatever somebody types meanwhile."""
        new = self.changed_since()
        if new:
            return 'the project has changed since it was copied, for example %s: run this again' % new[0]
        signal.pthread_sigmask(signal.SIG_BLOCK, SIGNALS)
        try:
            r = run('sh', '-c', doc['apply_cmd'], start_new_session=True)
            v = run(self.littmann, 'dead-code', self.repository, '--verify', self.patch + '.json', '--quiet', '--limit', '1', start_new_session=True)
            if r.returncode == 0 and v.returncode == 0:
                doc['applied'] = True
                self.hand_on()
                return None
            for f in self.changed:
                path = os.path.join(self.repository, f['path'])
                os.makedirs(os.path.dirname(path), exist_ok=True)
                was = self.original(f)
                try:
                    with open(path, 'rb') as a:
                        if a.read() == was:
                            continue
                except OSError:
                    pass
                shutil.copyfile(os.path.join(self.pristine, os.path.relpath(self.repository, self.root), f['path']), path)
            return 'the patch could not be applied, and every file is as it was: %s' % (text(r.stderr)[-300:].strip() or text(v.stdout)[-300:].strip())
        finally:
            # Whoever wanted to stop it meanwhile is too late, and has to hear what became of the project.
            for s in SIGNALS:
                signal.signal(s, signal.SIG_IGN)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, SIGNALS)

    def document(self, verdict, reason=None):
        reasons = ([reason] if reason else []) + self.reasons
        totals, left = self.report.get('totals') or {}, self.report.get('patch') or {}
        # What the filters leave, and not all of the project.
        open_ones = self.report.get('rows_total', 0)
        if verdict == 'nothing' and self.since:
            reasons.append('nothing has changed since %s' % self.since)
        elif verdict == 'nothing' and left.get('left_out_total'):
            reasons.append('%d of these cannot be taken out: `left_out` says why' % left['left_out_total'])
        elif verdict == 'nothing' and open_ones:
            reasons.append('nothing here is certain, and %s for somebody to look at. This lists them: `%s`. What may go is named with `--also`' % (counted(open_ones, 'declaration is', 'declarations are'), ' '.join(shlex.quote(a) for a in ['littmann', 'dead-code', '.'] + self.without_choice())))
        useful = verdict in ('proven', 'builds', 'review') and self.counts.get('declarations') and os.path.exists(self.patch) and not reason and not self.since
        if useful:
            self.keep_patch()
        doc = {'verdict': verdict, 'reasons': reasons[:20], 'reasons_total': len(reasons), 'patch': self.patch if useful else None, 'apply_cmd': self.command() if useful else None, 'applied': False, 'title': self.title() if useful else None, 'summary': None}
        doc.update({k: self.counts.get(k, 0) for k in ('declarations', 'lines_removed', 'files_changed', 'files_deleted')})
        doc.update(taken_back=self.took_back[:20], taken_back_total=len(self.took_back), xcode=self.xcode, compared=self.compared, builds=[dict(j) for j in self.jobs], tests=self.tests, app=self.app or None, not_proven=self.open, folder=self.out)
        # What littmann could not see is as open as what no build says.
        doc.update(complete=self.report.get('complete'), totals=totals or None, warnings=[w['message'] for w in self.report.get('warnings', [])][:10])
        doc['verify_cmd'] = ' '.join(shlex.quote(a) for a in (self.littmann, 'dead-code', self.repository, '--verify', self.patch + '.json')) if doc['patch'] else None
        if useful and not self.same_as_copied():
            doc['verdict'], doc['patch'], doc['apply_cmd'], doc['verify_cmd'] = 'review', None, None, None
            doc['reasons'].insert(0, 'the project has changed since it was copied: run this again')
        own = {t['id']: 'this script took it back: ' + t['because'] for t in self.took_back}
        doc.update(left_out=[{'id': x['id'], 'reason': own.get(x['id'], x['reason'])[:300]} for x in left.get('left_out', [])[:20]], left_out_total=left.get('left_out_total', 0))
        # A preview that showed something else as well, and what is `static` in C, go although nobody has named them.
        doc.update(along=left.get('along', []) if useful else [], along_total=left.get('along_total', 0) if useful else 0)
        doc.update(emptied=left.get('emptied', []), emptied_total=left.get('emptied_total', 0))
        doc['items'] = [dict({k: i[k] for k in ('id', 'name', 'kind', 'confidence')}, path=i['places'][0]['path'] if i['places'] else '', line=i['places'][0]['line'] if i['places'] else 0) for i in (self.items if useful else [])[:200]]
        if useful and self.apply and doc['verdict'] in ('proven', 'builds'):
            why = self.apply_it(doc)
            if why:
                doc['verdict'] = 'review'
                doc['reasons'].insert(0, why)
        if useful or self.since and self.started and self.counts:
            doc['summary'] = re.sub(r'\.patch$', '.md', self.patch)
            with open(doc['summary'], 'w') as f:
                f.write(self.summary(doc))
        return doc


START = time.time()


def main(argv):
    if '-h' in argv or '--help' in argv:
        print(__doc__.strip())
        return 0
    at = argv.index('--') if '--' in argv else len(argv)
    proof = None
    for s in SIGNALS:
        signal.signal(s, stopped)
    try:
        proof = Proof(argv[:at], argv[at + 1:])
        doc = proof.document(proof.prove())
        code = 0 if doc['verdict'] in ('proven', 'builds', 'nothing') else 1
    except Stop as e:
        print('prove: %s' % e, file=sys.stderr)
        for s in SIGNALS:
            signal.signal(s, signal.SIG_IGN)
        doc, code = proof.document(e.verdict, str(e)) if proof else {'verdict': e.verdict, 'reasons': [str(e)], 'reasons_total': 1}, e.code
    except Exception as e:
        traceback.print_exc()
        doc, code = {'verdict': 'failed', 'reasons': ['this script made a mistake: %s: %s' % (type(e).__name__, e)], 'reasons_total': 1, 'folder': proof.out if proof else None}, 70
    printed = json.dumps(doc, indent=1, ensure_ascii=False)
    # Another run may be at work in that folder.
    if proof and proof.started:
        with open(os.path.join(proof.out, 'report.json'), 'w') as f:
            f.write(printed + '\n')
        proof.say(doc['verdict'])
    print(printed)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
