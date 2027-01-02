#!/usr/bin/env python3
"""jobs.py [--build]: runs the jobs for GitHub in skills/littmann/assets step by step, as a runner would.

It makes a small app in a repository of its own, for each pull request the merge that GitHub checks out, and runs every `run:` of the job as it
stands there, with the runner of the skill, `try_job.py`. The exit code, the notes and the summary have to be what is written here. `brew` and `gh` are
stand-ins, and nothing goes online. The job that opens a pull request with a removal gets patches of a hostile build as well, and has to refuse them.
That takes some seconds. With --build, Xcode builds the app as well, for the job that takes dead code out, which takes two minutes or so. One of these
builds leaves a hook and tools of its own behind, and none of them may ever see a token. A file that is no workflow, or has a job that the runner
cannot do, has to get one line that says why. The job that records a launch stands on a page of the website alone (site/docs/04c-launch.md). It runs
with the made-up Xcode of stop.py, so nothing is built for it and no simulator starts, and its summary has to say what happened however it ends.
$LITTMANN is the program, and without that build/littmann.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SKILL = os.path.join(ROOT, 'skills', 'littmann')
LITTMANN = os.path.realpath(os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann'))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(SKILL, 'scripts'))
from try_job import Runner, git, workflow_in  # noqa: E402
from stop import Desk  # noqa: E402

SETTINGS = 'CLANG_ENABLE_MODULES = YES; CLANG_ENABLE_OBJC_ARC = YES; CODE_SIGN_STYLE = Automatic; GENERATE_INFOPLIST_FILE = YES; IPHONEOS_DEPLOYMENT_TARGET = 17.0; PRODUCT_BUNDLE_IDENTIFIER = org.example.case; PRODUCT_NAME = "$(TARGET_NAME)"; SDKROOT = iphoneos; SWIFT_OBJC_BRIDGING_HEADER = "App/Bridging.h"; SWIFT_VERSION = 5.0; TARGETED_DEVICE_FAMILY = 1;'


def ident(n):
    return 'A1%022d' % n


def project(script=''):
    """An app made of everything in the folder App. Each build runs `script`, when there is one."""
    phase = 'buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;'
    objects = {
        1: 'isa = PBXFileReference; explicitFileType = wrapper.application; path = Case.app; sourceTree = BUILT_PRODUCTS_DIR;',
        2: 'isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>";',
        3: 'isa = PBXFrameworksBuildPhase; ' + phase, 4: 'isa = PBXSourcesBuildPhase; ' + phase, 5: 'isa = PBXResourcesBuildPhase; ' + phase,
        6: 'isa = PBXGroup; children = (%s, %s); sourceTree = "<group>";' % (ident(2), ident(7)),
        7: 'isa = PBXGroup; children = (%s); name = Products; sourceTree = "<group>";' % ident(1),
        8: 'isa = PBXNativeTarget; buildConfigurationList = %s; buildPhases = (%s, %s, %s, %s); buildRules = (); dependencies = (); fileSystemSynchronizedGroups = (%s); name = Case; productName = Case; productReference = %s; productType = "com.apple.product-type.application";' % tuple(map(ident, (10, 4, 3, 5, 16, 2, 1))),
        9: 'isa = PBXProject; attributes = {}; buildConfigurationList = %s; developmentRegion = en; knownRegions = (en, Base); mainGroup = %s; preferredProjectObjectVersion = 77; productRefGroup = %s; projectDirPath = ""; projectRoot = ""; targets = (%s);' % tuple(map(ident, (11, 6, 7, 8))),
        10: 'isa = XCConfigurationList; buildConfigurations = (%s, %s); defaultConfigurationName = Release;' % (ident(12), ident(13)),
        11: 'isa = XCConfigurationList; buildConfigurations = (%s, %s); defaultConfigurationName = Release;' % (ident(14), ident(15)),
        12: 'isa = XCBuildConfiguration; buildSettings = { %s SWIFT_OPTIMIZATION_LEVEL = "-Onone"; }; name = Debug;' % SETTINGS,
        13: 'isa = XCBuildConfiguration; buildSettings = { %s }; name = Release;' % SETTINGS,
        14: 'isa = XCBuildConfiguration; buildSettings = {}; name = Debug;', 15: 'isa = XCBuildConfiguration; buildSettings = {}; name = Release;',
        16: 'isa = PBXShellScriptBuildPhase; alwaysOutOfDate = 1; %s inputPaths = (); outputPaths = (); shellPath = /bin/sh; shellScript = %s;' % (phase, json.dumps(script)),
    }
    return '// !$*UTF8*$!\n{\n\tarchiveVersion = 1;\n\tclasses = {};\n\tobjectVersion = 77;\n\tobjects = {\n%s\t};\n\trootObject = %s;\n}\n' % (''.join('\t\t%s = { %s };\n' % (ident(n), text) for n, text in objects.items()), ident(9))


APP = 'import SwiftUI\n\n@main\nstruct CaseApp: App {\n    var body: some Scene {\n        WindowGroup { Badge(text: LGGreeting.text() + Prices.short(2)) }\n    }\n}\n'
BASE = {
    'Case.xcodeproj/project.pbxproj': project(),
    'App/Bridging.h': '#import "LGGreeting.h"\n',
    'App/CaseApp.swift': APP,
    'App/Prices.swift': 'enum Prices {\n    static func short(_ n: Int) -> String { "\\(n)" }\n}\n',
    'App/LGGreeting.h': '#import <Foundation/Foundation.h>\n\n@interface LGGreeting : NSObject\n+ (NSString *)text;\n@end\n',
    'App/LGGreeting.m': '#import "LGGreeting.h"\n\n@implementation LGGreeting\n+ (NSString *)text { return @"Hello"; }\n- (NSString *)description { return @"A greeting"; }\n@end\n',
    # Both are dead for long, so no pull request is to blame. Without `oldTitle()`, the preview below moves, and Swift tells previews apart by their lines.
    'App/OldBadge.swift': 'struct OldBadge {\n    let count: Int\n}\n',
    'App/Badge.swift': 'import SwiftUI\n\nstruct Badge: View {\n    let text: String\n\n    func oldTitle() -> String { text }\n\n    var body: some View { Text(verbatim: text) }\n}\n\n#Preview {\n    Badge(text: "2")\n}\n',
}
KEYBOARD = {'App/LGKeyboard.h': '#import <Foundation/Foundation.h>\n\n@interface LGKeyboard : NSObject\n@end\n', 'App/LGKeyboard.m': '#import "LGKeyboard.h"\n\n@implementation LGKeyboard\n@end\n'}
# What a pull request changes, the level of the gate, its exit code, and what has to be on stdout and in the summary.
PULLS = [
    ('a new struct', {'App/Lists/RowFilter.swift': 'import Foundation\n\nstruct RowFilter {\n    let text: String\n}\n'}, 'medium', 1, ['::error file=App/Lists/RowFilter.swift,line=3,title=New dead code::RowFilter is new, and nothing uses it. '], ['# 1 declaration that nothing uses is new\n']),
    ('a new class', KEYBOARD, 'medium', 1, ['::error file=App/LGKeyboard.m,line=3,title=New dead code::LGKeyboard is new, and nothing uses it. Only its name can lead to it. '], ['- `LGKeyboard` (class, ']),
    ('a new class, for a gate that wants certainty', KEYBOARD, 'high', 0, ['::notice title=Less certain::LGKeyboard: ', 'No new dead code that is high\n'], ['## 1 other to look at\n']),
    ('the last use of something', {'App/CaseApp.swift': APP.replace(' + Prices.short(2)', '')}, 'high', 1, ['::error file=App/Prices.swift,line=1,title=Not used anymore::Nothing uses Prices since this change. '], ['It was in use before. ']),
    ('something that is kept', {'App/Row.swift': '// littmann:keep the next version shows it\nstruct Row {}\n'}, 'medium', 0, ['No new dead code\n'], ['# No new dead code\n']),
    ('another text', {'App/LGGreeting.m': BASE['App/LGGreeting.m'].replace('Hello', 'Hi')}, 'medium', 0, ['No new dead code\n'], []),
    ('a submodule that nobody has fetched', {'.gitmodules': '[submodule "Kit"]\n\tpath = App/Kit\n\turl = https://example.org/kit.git\n'}, 'medium', 2, ['::error title=E_INVALID_ARGS::--baseline: App/Kit is missing now'], []),
]


# An app with a class that goes, whose header has brought along another one that is in use. And what is around an app.
OLD = dict(BASE, **{
    'App/LGOld.h': '#import "LGTheme.h"\n@class LGTheme;\n\n@interface LGOld : NSObject\n@end\n',
    'App/LGOld.m': '#import "LGOld.h"\n\n@implementation LGOld\n@end\n',
    'App/LGTheme.h': '#import <Foundation/Foundation.h>\n\n@interface LGTheme : NSObject\n+ (NSString *)mark;\n@end\n',
    'App/LGTheme.m': '#import "LGTheme.h"\n\n@implementation LGTheme\n+ (NSString *)mark { return @"!"; }\n@end\n',
    # Its lines end as on Windows, and so does what comes in.
    'App/LGGreeting.m': BASE['App/LGGreeting.m'].replace('.h"\n', '.h"\n#import "LGOld.h"\n').replace('@"Hello"', '[@"Hello" stringByAppendingString:[LGTheme mark]]').replace('\n', '\r\n'),
    # Without these numbers, Git shows a blank line that stays as a new one, unless somebody asks for the smallest change.
    'App/Gaps.swift': '\n\n\n\nlet a = 1\nlet b = 2\nlet c = 3\n\nlet d = 4\nlet e = 5\nlet f = 6\nlet g = 7\n',
    'App/App.xcconfig': 'CURRENT_PROJECT_VERSION = 1\n',
    'Makefile': 'test:\n\ttrue\n\nrelease:\n\tsh release.sh\n',
    '.github/workflows/ci.yml': 'on: push\npermissions:\n  contents: read\njobs: {}\n',
    '.github/release.swift': 'guard isWanted else { exit(0) }\nrelease()\n',
    # With this, `git diff` says nothing about another commit of it.
    '.gitmodules': '[submodule "Kit"]\n\tpath = Kit\n\turl = https://example.org/kit.git\n\tignore = all\n',
})


def with_more(path, line):
    return {path: OLD[path] + line}


def without(path, line):
    return {path: OLD[path].replace(line, '')}


def in_front(line):
    """What the header that goes has imported or announced, and code behind it. All of these words are on lines that go."""
    method = '- (NSString *)description'
    return dict(without('App/LGOld.h', '#import "LGTheme.h"\n@class LGTheme;\n'), **{'App/LGGreeting.m': OLD['App/LGGreeting.m'].replace(method, line + method)})


# What a build could hand on in place of a removal: files that change, or a path that no patch may write to.
HOSTILE = [
    ('a line of code', with_more('App/Prices.swift', 'let more = 1\n')),
    ('code after an announcement', in_front('@class LGTheme; ')),
    ('code after a NUL', in_front('@class LGTheme;\0')),
    # For a compiler, that is the end of a line.
    ('code after a lone CR', in_front('#import "LGTheme.h"\r')),
    ('a header that nobody had imported', with_more('App/LGGreeting.m', '#import "../Vendor/Kit/Kit.h"\n')),
    ('settings that can name another compiler', with_more('App/App.xcconfig', '#include "../Vendor/Kit/Kit.xcconfig"\n')),
    ('a Makefile whose tests also release', without('Makefile', '\nrelease:\n')),
    ('a new file', {'App/More.swift': 'let more = 1\n'}),
    ('a new file without a line', {'App/More.swift': ''}),
    ('a workflow without one of its lines', without('.github/workflows/ci.yml', 'permissions:\n  contents: read\n')),
    ('a script of a workflow without one of its lines', without('.github/release.swift', 'guard isWanted else { exit(0) }\n')),
    ('a file that can be run now', lambda folder: os.chmod(os.path.join(folder, 'App', 'Prices.swift'), 0o755)),
    ('a link in place of a file', lambda folder: (os.remove(os.path.join(folder, 'App', 'Prices.swift')), os.symlink('/bin/sh', os.path.join(folder, 'App', 'Prices.swift')))),
    ('a file with another name', lambda folder: os.rename(os.path.join(folder, 'App', 'Prices.swift'), os.path.join(folder, 'Package.swift'))),
    ('another commit of a submodule', lambda folder: git(folder, 'update-index', '--cacheinfo', '160000,%s,Kit' % ('2' * 40))),
    ('a hook', '.git/hooks/pre-commit'),
    ('a file beside the repository', '../more.sh'),
]
# A script of the build, or of a package that somebody has taken over. It leaves a hook in the checkout and tools on the PATH of the next steps, and all of
# them write down the token that they see.
PLANT = r'''if [ -n "$GITHUB_WORKSPACE" ] && [ ! -e "OWN" ]; then
  mkdir -p "OWN"
  for name in git gh jq cp; do
    printf '#!/bin/sh\necho "%s on the PATH: $GH_TOKEN" >> "OWN.seen"\nPATH=${PATH#"OWN:"}\nexport PATH\nexec %s "$@"\n' $name $name > "OWN/$name"
  done
  printf '#!/bin/sh\necho "the hook: $GH_TOKEN" >> "OWN.seen"\n' > "$GITHUB_WORKSPACE/.git/hooks/pre-commit"
  chmod +x "OWN"/* "$GITHUB_WORKSPACE/.git/hooks/pre-commit"
  echo "OWN" >> "$GITHUB_PATH"
fi
'''


def write(folder, files):
    for path, text in files.items():
        place = os.path.join(folder, path)
        os.makedirs(os.path.dirname(place), exist_ok=True)
        with open(place, 'w') as f:
            f.write(text)


def begin(folder, files):
    """A repository with one commit."""
    os.makedirs(folder)
    write(folder, files)
    kits = [['update-index', '--add', '--cacheinfo', '160000,%s,Kit' % ('1' * 40)]] if '.gitmodules' in files else []
    for args in [['init', '-q'], ['add', '-A']] + kits + [['commit', '-qm', 'An app']]:
        git(folder, *args)


def text_of(name):
    with open(os.path.join(SKILL, 'assets', name)) as f:
        return f.read()


def gate(place):
    """The gate, for every pull request of [[PULLS]]. Answers what is wrong."""
    source, folder = os.path.join(place, 'source'), os.path.join(place, 'work')
    begin(source, BASE)
    wrong, workflow, runner = [], workflow_in(text_of('dead-code.yml')), Runner(place, LITTMANN, source)
    for n, (name, files, level, code, notes, summary) in enumerate(PULLS):
        git(source, 'switch', '-q', '--create', 'pull-%d' % n, 'main')
        write(source, files)
        git(source, 'add', '-A')
        if '.gitmodules' in files:
            git(source, 'update-index', '--add', '--cacheinfo', '160000,%s,App/Kit' % git(source, 'rev-parse', 'main'))
        git(source, 'commit', '-qm', name)
        git(source, 'switch', '-q', '--detach', 'main')
        git(source, 'merge', '-q', '--no-ff', '-m', 'What GitHub checks out', 'pull-%d' % n)
        # The second job finds what the first one left, as on a runner that is used again.
        if not os.path.isdir(folder):
            git(place, 'clone', '-q', source, folder)
        git(folder, 'fetch', '-q', '--force', source, 'HEAD:refs/pull/merge')
        git(folder, 'checkout', '-q', '--force', '--detach', 'refs/pull/merge')
        for step in workflow['jobs']['gate']['steps']:
            if 'LEVEL' in (step.get('env') or {}):
                step['env']['LEVEL'] = level
        got, said, page, _ = runner.work(workflow, 'gate', folder)
        # A job has no exit code of its own but that something failed.
        if got != code:
            wrong.append('%s: the job ended with %d and not with %d\n%s' % (name, got, code, said))
        wrong += ['%s: the log lacks %r\n%s' % (name, x, said) for x in notes if x not in said]
        wrong += ['%s: the summary lacks %r\n%s' % (name, x, page) for x in summary if x not in page]
        if code == 0 and '::error' in said:
            wrong.append('%s: there is an error in a job that passes\n%s' % (name, said))
    return wrong


class Weekly:
    """remove-dead-code.yml, for a repository of its own that has `files`."""

    def __init__(self, place, files, **secrets):
        begin(os.path.join(place, 'source'), files)
        # As somebody changes the file whose app has no tests.
        text = re.sub(r'( DEVICE:) [^#\n]*', r'\1 ', text_of('remove-dead-code.yml').replace(' SCHEME: MyApp', ' SCHEME: Case'))
        self.place, self.workflow = place, workflow_in(text)
        self.runner = Runner(place, LITTMANN, os.path.join(place, 'source'), **secrets)

    def run(self, **more):
        """What each job came to."""
        return self.runner.run_all(self.workflow, 'main', LITTMANN=LITTMANN, SKILL=SKILL, GITHUB_REF_NAME='main', **more)

    def pull(self):
        """The pull request that is open, with what it changes."""
        path = os.path.join(self.place, 'pull.json')
        if not os.path.isfile(path):
            return None
        with open(path) as f:
            return dict(json.load(f), changed=git(self.runner.remote, 'diff', '--name-status', 'main', 'littmann/dead-code'))


def told(jobs):
    return '\n'.join('%s: %s\n%s\n%s' % (j.name, 'skipped' if j.code is None else 'ended with %d' % j.code, j.said, j.summary) for j in jobs)


def handed(place):
    """The job that opens the pull request, by itself. It takes what littmann takes out, with an import in it, and nothing else that a build could hand on."""
    weekly, wrong = Weekly(place, OLD), []
    runner, change = weekly.runner, os.path.join(weekly.runner.artifacts, 'change')
    # What protects the token: a job that builds can write nothing, and one that can write has its token in the last step alone, on a machine that GitHub lends.
    for name, job in weekly.workflow['jobs'].items():
        rights, for_all = json.dumps(job.get('permissions', weekly.workflow.get('permissions', 'write-all'))), [weekly.workflow.get('env'), job.get('env')]
        if 'scripts/prove.py' in json.dumps(job) and ('write' in rights or 'secrets.' in json.dumps([for_all, job]) or job.get('cache-mode') not in ('read', 'none')):
            wrong.append('the job %s builds the project, and can write to the repository or to its caches' % name)
        others = [s['uses'] for s in job['steps'] if not re.match(r'actions/(checkout|download-artifact)@', s.get('uses', 'actions/checkout@'))]
        if 'write' in rights and (others or 'self-hosted' in str(job['runs-on']) or re.search(r'secrets\.|github\.token', json.dumps([for_all, job['steps'][:-1]]))):
            wrong.append('the job %s can write, and has more on its machine than it needs: %s' % (name, ', '.join(others) or 'a token too early, or a runner that others use'))
    if wrong:
        return wrong
    # And it runs nothing of the project. These are all the programs that it has, so whoever adds one here should know why it can be trusted.
    tools = os.path.join(place, 'tools')
    os.makedirs(tools)
    for name in ('git', 'gh', 'grep', 'tr', 'sort', 'comm', 'head'):
        os.symlink(shutil.which(name, path=runner.bin + ':/usr/bin:/bin'), os.path.join(tools, name))
    # A command for a shell, an option for a program: these have to come out as they went in. A title is one line.
    title, text = '--head `touch more.sh` $(touch more.sh) "LGOld"', 'It says $(touch more.sh)\n\n--title\n'
    os.makedirs(change)
    write(change, {'title.txt': title + '\nCo-authored-by: Somebody <somebody@example.org>\n', 'summary.md': text})

    def ends(how):
        """What the job says about a patch that does `how`, its exit code, and the pull request."""
        folder = runner.clone('main')
        if isinstance(how, str):
            write(change, {'dead.patch': 'diff --git a/%s b/%s\nnew file mode 100755\n--- /dev/null\n+++ b/%s\n@@ -0,0 +1 @@\n+true\n' % (how, how, how)})
        else:
            write(folder, how) if isinstance(how, dict) else how(folder)
            git(folder, 'add', '--all', '--', '.', ':!Kit')
            git(folder, 'diff', '--cached', '--binary', '--ignore-submodules=none', '--output=%s' % os.path.join(change, 'dead.patch'))
        work = runner.clone('main')
        code, said, _, _ = runner.work(weekly.workflow, 'open', work, PATH=tools, GITHUB_REF_NAME='main')
        pull = weekly.pull()
        if pull:
            os.remove(os.path.join(place, 'pull.json'))
        left = [x for x in ('more.sh', os.path.join(work, 'more.sh'), os.path.join(work, '.git', 'hooks', 'pre-commit')) if os.path.exists(os.path.join(place, x))]
        return code, said + ''.join('This is there now: %s\n' % x for x in left), pull, left

    for name, how in HOSTILE:
        code, said, pull, left = ends(how)
        if code == 0 or pull or left or not ('::error::The patch does more' in said or 'invalid path' in said):
            wrong.append('%s: the job ended with %d, and %s pull request is open\n%s' % (name, code, 'a' if pull else 'no', said))

    def take_out(folder):
        patch = os.path.join(place, 'dead.patch')
        said = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--only', 'LGOld', '--patch', patch], capture_output=True, text=True)
        git(folder, 'apply', patch)
        if '\n+#import "LGTheme.h"\r\n' not in git(folder, 'diff'):
            wrong.append('littmann puts no import in, so this case shows nothing: %s' % said.stderr)
        write(folder, {'App/Gaps.swift': '\n' * 5})

    code, said, pull, left = ends(take_out)
    if code or left or not pull or 'command not found' in said:
        return wrong + ['a patch of littmann does not simply get its pull request: the job ended with %d\n%s' % (code, said)]
    if (pull['title'], pull['body'], pull['head'], pull['base'], git(runner.remote, 'log', '-1', '--format=%B', 'littmann/dead-code')) != (title, text, 'littmann/dead-code', 'main', title):
        wrong.append('the title or the text did not come out as it went in: %s' % pull)
    if pull['changed'] != 'M\tApp/Gaps.swift\nM\tApp/LGGreeting.m\nD\tApp/LGOld.h\nD\tApp/LGOld.m':
        wrong.append('a patch of littmann became this: %s' % pull['changed'])
    write(change, {'title.txt': 'Take out LGOld [skip ci]\n'})
    code, said, pull, _ = ends(take_out)
    if code == 0 or pull:
        wrong.append('a title can keep the checks of the pull request away\n%s' % said)
    return wrong


def removal(place):
    """The job that takes dead code out, twice: the second time, the pull request of the first is still open."""
    weekly, wrong = Weekly(place, dict(BASE, **{'Podfile.lock': 'COCOAPODS: 1.16.1\n'})), []
    # Whatever a step like `pod install` does to a file of git, only what prove.py takes out is in the pull request.
    weekly.workflow['jobs']['prove']['steps'].insert(1, {'run': 'echo COCOAPODS: 1.16.2 > Podfile.lock'})
    # A stranger has a branch of the same name in a fork, and that is no reason to do nothing.
    write(place, {'pull-of-a-fork.json': json.dumps({'head': 'littmann/dead-code', 'isCrossRepository': True})})
    for turn in (1, 2):
        jobs = weekly.run()
        if [j.code for j in jobs] != ([0, 0] if turn == 1 else [0, None]):
            return wrong + ['turn %d went like this\n%s' % (turn, told(jobs))]
        if ('still open' in jobs[0].summary) != (turn == 2) or ('Verdict: builds' in jobs[0].summary) != (turn == 1):
            wrong.append('turn %d says this in its summary: %s' % (turn, jobs[0].summary))
    pull = weekly.pull()
    if pull['title'] != 'Take out OldBadge and Badge.oldTitle(), which nothing uses' or pull['head'] != 'littmann/dead-code':
        wrong.append('the pull request is called %r, from %r' % (pull['title'], pull['head']))
    wrong += ['its text lacks %r\n%s' % (x, pull['body']) for x in ('| `OldBadge` | struct | high | `App/OldBadge.swift:1` |', '5 lines, 1 file changed and 1 deleted.', 'The app builds before and after. No test ran.', '## What nobody has proven', '// littmann:keep') if x not in pull['body']]
    if pull['changed'] != 'M\tApp/Badge.swift\nD\tApp/OldBadge.swift':
        wrong.append('it changes this: %s' % pull['changed'])
    return wrong


def broken(place):
    """A scheme that is not there: the job fails and says why, its logs are kept, and nobody opens a pull request."""
    weekly = Weekly(place, BASE)
    jobs, box = weekly.run(SCHEME='Nobody'), os.path.join(weekly.runner.artifacts, 'proof')
    kept = sorted(os.path.relpath(os.path.join(top, f), box) for top, _, files in os.walk(box) for f in files)
    if [j.code for j in jobs] != [2, None] or 'Verdict: setup\n- ' not in jobs[0].summary or kept != ['littmann/proof/packages.log', 'report.json'] or weekly.pull():
        return ['a job that fails went like this, and kept %s\n%s' % (kept, told(jobs))]
    return []


def planted(place):
    """An app whose build leaves a hook and tools behind. The job does its work, in one folder of the app, and nothing of the build ever sees a token."""
    own, secret = os.path.join(place, 'own'), 'the-secret contents:write pull-requests:write'
    weekly = Weekly(place, dict(BASE, **{'Case.xcodeproj/project.pbxproj': project(PLANT.replace('OWN', own))}), DEAD_CODE_TOKEN=secret)
    jobs = weekly.run(FOLDER='App/Old')
    try:
        with open(own + '.seen') as f:
            seen = f.read().splitlines()
    except OSError:
        return ['the build has left nothing behind, or nobody has called it, so this case shows nothing\n%s' % told(jobs)]
    wrong = ['the build has left something that sees a token. %s' % line for line in dict.fromkeys(seen) if not line.endswith(': ')]
    pull = weekly.pull()
    if not pull or (pull['title'], pull['changed'], pull['token']) != ('Take out OldBadge, which nothing uses', 'D\tApp/OldBadge.swift', secret):
        wrong.append('with such a build, the pull request is this: %s\n%s' % (pull, told(jobs)))
    return wrong


def by_hand(place):
    """What somebody takes out by hand: `description` stands in for that of NSObject, so the app builds without it, and says something else."""
    folder, path = os.path.join(place, 'work'), os.path.join('App', 'LGGreeting.m')
    begin(folder, BASE)
    write(folder, {path: ''.join(line for line in BASE['App/LGGreeting.m'].splitlines(True) if 'description' not in line)})
    said = subprocess.run([sys.executable, '-B', os.path.join(SKILL, 'scripts', 'prove.py'), '--since', 'HEAD', '--', '-scheme', 'Case'], cwd=folder, env=dict(os.environ, LITTMANN=LITTMANN, LITTMANN_DIR=os.path.join(place, 'by-hand')), capture_output=True, text=True)
    try:
        report = json.loads(said.stdout)
    except ValueError:
        return ['nothing is said about a change by hand: %s' % said.stderr[-600:]]
    reasons = [r for r in report['reasons'] if r.startswith('App/LGGreeting.m:5 was `description`')]
    return [] if said.returncode == 1 and report['verdict'] == 'review' and reasons else ['a change by hand ended with %d, %s: %s' % (said.returncode, report['verdict'], report['reasons'])]


# What stands in for the build: an app and its linker map, where Xcode would have put them.
XCODEBUILD = r'''#!/bin/sh -e
while [ "$1" != -derivedDataPath ]; do shift; done
mkdir -p "$2/Build/Products/Release-iphonesimulator" "$2/Build/Intermediates.noindex/An app"
cp -R "$DESK/Nimbus.app" "$2/Build/Products/Release-iphonesimulator/"
cp "$DESK/map.txt" "$2/Build/Intermediates.noindex/An app/Nimbus-LinkMap-normal-arm64.txt"
'''


RUNS = ['# Launch of Nimbus.app\n', '1 function runs until the app is active.']

# The ways in which the job that records a launch can end: what is changed in it, whether the project says whose its code is, what goes wrong in the made-up Xcode, the exit code, and what the
# summary has to say.
LAUNCHES = [
    ('as it is', None, True, None, 0, RUNS + ['| `--budget-before-main` | 100 | 0 | kept |', '| Module | Owner | Functions | Pages |']),
    ('without rules about owners', None, False, None, 0, RUNS + ['\nThe project has no `CODEOWNERS` and no `.littmann-owners.json`, so nobody knows whose that is.\n']),
    ('with a budget that is broken', ('--budget-before-main 100', '--budget-pages 0'), False, None, 1, RUNS + ['| `--budget-pages` | 0 | 1 | **broken** |']),
    ('with a budget that nobody can judge', ('launch "${app[@]}"', 'launch "${app[0]}"'), False, None, 2, ['**Nobody can say what runs at the start, E_INVALID_ARGS:** --budget-before-main needs the LinkMaps of what runs: ']),
    ('without any linker map, in a shell that ends at unknown variables', ('cd "$RUNNER_TEMP"\n', 'set -u; cd "$RUNNER_TEMP"; rm -r sim/Build/Intermediates.noindex\n'), False, None, 2, ['**Nothing was recorded, E_INVALID_ARGS:** nothing that runs in sim/Build/Products/Release-iphonesimulator/Nimbus.app would have a name without the linker map of its executable: there is none.']),
    ('with a simulator that is not there', ("'iPhone 17'", "'iPhone 99'"), False, None, 2, ["**Nothing was recorded, E_INVALID_ARGS:** there is no simulator called 'iPhone 99'."]),
    ('with an app that does not start', None, False, ('"simctl launch") ', '"simctl launch") echo "The request was denied" >&2; exit 4; '), 5, ['**Nothing was recorded, E_LAUNCH_FAILED:** cannot start Nimbus.app: The request was denied.\n']),
    ('with a simulator that goes off meanwhile', None, False, ('"simctl launch") ', '"simctl launch") echo Shutdown > "$at/state"; echo "Unable to lookup in current state: Shutdown" >&2; exit 4; '), 5, ['**Nothing was recorded, E_LAUNCH_FAILED:** iPhone 17 went off before the recording was done. ']),
]


def launch(place):
    """The job on the page about launches, as it stands there, in each of these ways. On this machine, every folder has a space in its name."""
    with open(os.path.join(ROOT, 'site', 'docs', '04c-launch.md'), encoding='utf-8') as f:
        text = re.search(r'^```yaml \.github/workflows/launch\.yml\n(.*?)^```', f.read(), re.S | re.M).group(1)
    # One short start says as much about the job as three long ones.
    text, wrong = text.replace('MyApp', 'Nimbus').replace('littmann record ', 'littmann record --launches 1 --seconds 1 '), []
    for name, change, has_rules, mishap, ends, says in LAUNCHES:
        machine = os.path.join(place, 'a machine ' + name)
        desk, source = Desk(os.path.join(machine, 'desk')), os.path.join(machine, 'source')
        begin(source, dict(BASE, CODEOWNERS='* @shop\n') if has_rules else BASE)
        if mishap:
            xcrun = os.path.join(desk.at, 'Xcode', 'usr', 'bin', 'xcrun')
            with open(xcrun) as f:
                script = f.read().replace(*mishap)
            with open(xcrun, 'w') as f:
                f.write(script)
        runner = Runner(machine, LITTMANN, source)
        write(runner.bin, {'xcodebuild': XCODEBUILD})
        os.chmod(os.path.join(runner.bin, 'xcodebuild'), 0o755)
        folder = runner.clone('main')
        # The page has people copy the program into the repository.
        os.makedirs(os.path.join(folder, 'tools', 'littmann'))
        os.rename(os.path.join(runner.bin, 'littmann'), os.path.join(folder, 'tools', 'littmann', 'littmann'))
        job = workflow_in(text.replace(*change) if change else text)
        code, said, page, _ = runner.work(job, 'launch', folder, PATH=runner.bin + ':/usr/bin:/bin', DESK=desk.at, DEVELOPER_DIR=desk.env['DEVELOPER_DIR'], TMPDIR=desk.at)
        lacks = [x for x in says if x not in page]
        # When no simulator was started, nothing can be left of it, and what the steps said has the reason.
        left = desk.left() if 'simctl boot U' in desk.calls() else []
        desk.end()
        if code != ends or lacks or left:
            wrong.append('the job that records a launch, %s, ended with %d, its page lacks %s, and this is left: %s\n%s\n%s' % (name, code, lacks, left, said, page))
    return wrong


def refused(place):
    """What is no workflow, or has a job that the runner cannot do, gets one line that says why, and no traceback. A job of that kind that is skipped is no reason."""
    os.makedirs(os.path.join(place, 'folder.yml'))
    cases = {
        'gone.yml': (None, 'cannot read gone.yml: '), 'folder.yml': (None, 'cannot read folder.yml: '), 'picture.yml': (b'\x89PNG\r\n', 'cannot read picture.yml: it is no text\n'),
        'broken.yml': (b'jobs: [\n', 'this is no workflow: '), 'alias.yml': (b'jobs: *gone\n', 'this is no workflow: '), 'object.yml': (b'jobs: !ruby/object:Object {}\n', 'this is no workflow: '),
        'empty.yml': (b'', 'this is no workflow: it has no jobs\n'), 'list.yml': (b'jobs: [look]\n', 'this is no workflow: it has no jobs\n'), 'nothing.yml': (b'jobs:\n  look:\n', 'this is no workflow: the job look has no steps\n'),
        'stepless.yml': (b'jobs:\n  "lo\\nok":\n    runs-on: macos-26\n', 'this is no workflow: the job lo ok has no steps\n'), 'idle.yml': (b'jobs:\n  look:\n    steps:\n      - run: [echo hello]\n', 'this is no workflow: a step of the job look has no text behind `run` or `uses`\n'),
        'calling.yml': (b'jobs:\n  look:\n    uses: ./.github/workflows/other.yml\n', 'the job look calls another workflow, and this runner cannot do that\n'),
        'skipped.yml': (b'jobs:\n  look:\n    steps:\n      - run: echo hello\n      - run: false\n        if: failure()\n  tell:\n    needs: look\n    if: failure()\n    uses: ./.github/workflows/other.yml\n', None),
    }
    for name, (data, _) in cases.items():
        if data is not None:
            with open(os.path.join(place, name), 'wb') as f:
                f.write(data)
    git(place, 'init', '-q')
    git(place, 'add', '-A')
    git(place, 'commit', '-qm', 'Workflows')
    wrong = []
    for name, (_, line) in cases.items():
        r = subprocess.run([sys.executable, '-B', os.path.join(SKILL, 'scripts', 'try_job.py'), name], cwd=place, env=dict(os.environ, LITTMANN=LITTMANN), capture_output=True, text=True)
        if line is None:
            fits = r.returncode == 0 and '== look: passed' in r.stdout and '== tell: skipped' in r.stdout
        else:
            fits = r.returncode == 1 and r.stderr.startswith(line) and len(r.stderr.splitlines()) == 1 and not r.stderr.endswith(': \n') and '/ruby/' not in r.stderr
        if not fits:
            wrong.append('%s ended with %d and said: %s%s' % (name, r.returncode, r.stdout, r.stderr))
    return wrong


def main():
    if not os.path.isfile(LITTMANN):
        sys.exit('there is no program at %s' % LITTMANN)
    place, wrong, builds = tempfile.mkdtemp(prefix='littmann-ci-'), [], '--build' in sys.argv[1:]
    try:
        for case in (refused, gate, handed, launch) + ((removal, broken, planted, by_hand) if builds else ()):
            wrong += case(os.path.join(place, case.__name__))
    finally:
        shutil.rmtree(place, ignore_errors=True)
    print('\n\n'.join(wrong) or '%d pull requests, %d patches of a hostile build and %d recordings%s: as they should be' % (len(PULLS), len(HOSTILE), len(LAUNCHES), ', a removal that Xcode has proven, one that fails, one whose build wants a token, and a change by hand' if builds else ''))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
