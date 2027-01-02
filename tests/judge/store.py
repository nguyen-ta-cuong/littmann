#!/usr/bin/env python3
"""store.py [VERSION] [--source FOLDER]

Asks whether tests/store/ipatool, which stands in for ipatool in all tests, still says what the real one says. It takes the sources of ipatool in this VERSION, v2.8.3 unless you name another, puts a
made-up App Store in the place of Apple's (made_up_store.go), and builds that. So the commands, their questions and their words are the real ones, and nobody needs an account. Then both get the same
command lines in the same state, and somebody types the same into both to sign in. The exit code is 1 when they differ in a byte that littmann reads: the JSON, the questions, and how they end.

Getting an app for an account is the real code all the way down to what Apple answers (made_up_purchase.go), and so is accepting new terms of the App Store, which the real one does then since v2.8.2. So this
builds no version before that one. What goes out to Apple is checked as well: only a yes to the latest terms, from whoever is signed in, counts.

Run it when a new ipatool is out: what differs then is what `core/parsers/store.blood` and `apps/mac/signin.m` have to learn. What Apple itself answers is not tried here, nor what macOS says when it
keeps the keychain shut or there is no network.

It needs Go, and fetches the sources from GitHub unless FOLDER has them. That takes a minute the first time. Everything is in build/ipatool-VERSION.
"""
import os
import pathlib
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STAND_IN = ROOT / 'tests/store/ipatool'
NIMBUS, FERRY = '6400000001', '6400000002'
SIGNED_IN = {'account': 'robin@example.com'}
OWNER = {**SIGNED_IN, f'owned-{NIMBUS}': '', 'app.ipa': 'an app'}

# What is in the folder before, and what is asked. OUT is where a download goes.
QUESTIONS = [
    ({}, 'auth info'), (SIGNED_IN, 'auth info'), (SIGNED_IN, 'auth revoke'), ({}, 'auth login'),
    ({}, f'list-versions --app-id {NIMBUS}'), (SIGNED_IN, f'list-versions --app-id {NIMBUS}'), (OWNER, f'list-versions --app-id {NIMBUS}'), (OWNER, 'list-versions --bundle-identifier com.example.nimbus'),
    (OWNER, 'list-versions --bundle-identifier com.example.gone'), ({**OWNER, 'expired': ''}, f'list-versions --app-id {NIMBUS}'),
    ({**OWNER, 'expired': 'Your Apple Account or password was incorrect.'}, f'download --app-id {NIMBUS} --output OUT'),
    (OWNER, f'get-version-metadata --app-id {NIMBUS} --external-version-id 870022000'), (OWNER, f'get-version-metadata --app-id {NIMBUS} --external-version-id 870000000'),
    (OWNER, 'list-purchases --page 1 --max-results 50'), ({}, 'list-purchases --page 1 --max-results 50'),
    (OWNER, f'download --app-id {NIMBUS} --output OUT'), ({**OWNER, 'cut': ''}, f'download --app-id {NIMBUS} --output OUT'), ({**OWNER, 'app.ipa': 'an app that is as large as two pieces are' * 400}, f'download --app-id {NIMBUS} --output OUT'), (OWNER, f'download --app-id {NIMBUS} --output OUT --external-version-id 870001000'), ({**SIGNED_IN, 'app.ipa': 'an app'}, f'download --app-id {NIMBUS} --output OUT'),
    ({**SIGNED_IN, 'app.ipa': 'an app'}, f'download --app-id {NIMBUS} --output OUT --purchase'), ({**SIGNED_IN, 'app.ipa': 'an app'}, 'download --bundle-identifier com.example.ferry --output OUT --purchase'),
    ({**SIGNED_IN, 'app.ipa': 'an app'}, f'download --app-id {FERRY} --output OUT --purchase'),
    # New terms: without a yes to the app, nobody accepts them, and whoever has the app already needs not. Then once as it should be, and each way in which it can go wrong.
    ({**SIGNED_IN, 'app.ipa': 'an app', 'terms': ''}, f'download --app-id {NIMBUS} --output OUT'), ({**OWNER, 'terms': ''}, f'download --app-id {NIMBUS} --output OUT --purchase'),
    *(({**SIGNED_IN, 'app.ipa': 'an app', 'terms': wrong}, f'download --app-id {NIMBUS} --output OUT --purchase') for wrong in ('', 'unconfirmed', 'again', 'offline', 'expired')),
    ({**SIGNED_IN, 'app.ipa': 'an app', 'terms': ''}, 'download --bundle-identifier com.example.nimbus --output OUT --purchase'),
    ({**SIGNED_IN, 'app.ipa': 'an app', 'withheld': ''}, f'download --app-id {NIMBUS} --output OUT --purchase'),
    ({**SIGNED_IN, f'owned-{NIMBUS}': ''}, f'download --app-id {NIMBUS} --output OUT'), ({}, f'download --app-id {NIMBUS} --output OUT'),
]
# What somebody types to sign in, one answer after the other.
SIGN_INS = [['robin@example.com', 'wrong'], ['robin@example.com', 'right', '123456'], ['robin@example.com', 'right', '123 456', '123456'], ['robin@example.com', 'right', '1', '2', '3']]


def built(version, source):
    """The real commands with the made-up store behind them."""
    folder = ROOT / 'build' / f'ipatool-{version}'
    program = folder / 'made-up'
    if program.exists() and program.stat().st_mtime > max(p.stat().st_mtime for p in (HERE / 'made_up_store.go', HERE / 'made_up_purchase.go', pathlib.Path(__file__))):
        return program
    if not shutil.which('go'):
        sys.exit('store.py: there is no Go here, which builds the real ipatool: brew install go')
    shutil.rmtree(folder, ignore_errors=True)
    folder.parent.mkdir(parents=True, exist_ok=True)
    if source:
        shutil.copytree(source, folder, ignore=shutil.ignore_patterns('.git'))
    else:
        subprocess.run(['git', '-c', 'advice.detachedHead=false', 'clone', '--quiet', '--depth', '1', '--branch', version, 'https://github.com/majd/ipatool.git', str(folder)], check=True)
    common = folder / 'cmd/common.go'
    text, count = re.subn(r'dependencies\.AppStore = appstore\.NewAppStore\(appstore\.Args\{.*?\n\t\}\)', 'dependencies.AppStore = newMadeUpStore()\n\t_ = appstore.ErrAppNotFound', common.read_text(), flags=re.S)
    if count != 1:
        sys.exit('store.py: this ipatool makes its App Store in another place than cmd/common.go. Look where, and correct this script')
    common.write_text(text)
    shutil.copy(HERE / 'made_up_store.go', folder / 'cmd/made_up_store.go')
    shutil.copy(HERE / 'made_up_purchase.go', folder / 'pkg/appstore/made_up_purchase.go')
    subprocess.run(['go', 'build', '-o', str(program), '.'], cwd=folder, check=True)
    return program


def same(text, room):
    """`text` without what differs from run to run: the time, where the files are, how fast they came, and how much room that leaves for the bar."""
    text = re.sub(r'"time":"[^"]*"', '"time":""', text.replace(str(room), 'ROOM'))
    return re.sub(r'\|[█ ]*\| (\([^,)]*)(, *[0-9.]+ [kMGT]?B/s)?\)', r'|| \1)', text)


def asked(program, state, line):
    with tempfile.TemporaryDirectory() as folder:
        room = pathlib.Path(folder).resolve()
        for name, text in state.items():
            (room / name).write_text(text)
        # A home of its own, where the real one may keep what it likes.
        env = dict(os.environ, MADE_UP_STORE=str(room), HOME=str(room))
        # A download says how far it is only when it may ask something as well.
        rest = ['--format', 'json'] + ([] if line.startswith('download') else ['--non-interactive'])
        run = subprocess.run([str(program), *line.replace('OUT', str(room / 'got.ipa')).split(), *rest], env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        # As bytes, because the returns in them would become new lines.
        run.stdout, run.stderr = run.stdout.decode(), run.stderr.decode()
        accepted = room / 'accepted'
        return {'out': same(run.stdout, room), 'err': same(run.stderr, room), 'code': run.returncode, 'got': (room / 'got.ipa').exists(), 'account': (room / 'account').exists(), 'owned': (room / f'owned-{NIMBUS}').exists(),
                'terms': (room / 'terms').exists(), 'accepted': accepted.read_text() if accepted.exists() else ''}


def signed_in(program, answers):
    """Types `answers` as the app does: into a terminal that is there for stdin alone."""
    with tempfile.TemporaryDirectory() as folder:
        room = pathlib.Path(folder).resolve()
        end_here, end_there = pty.openpty()
        run = subprocess.Popen([str(program), 'auth', 'login', '--format', 'json'], stdin=end_there, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, MADE_UP_STORE=str(room), HOME=str(room)), start_new_session=True)
        os.close(end_there)
        said = {run.stdout.fileno(): b'', run.stderr.fileno(): b''}
        left, answered, until = list(answers), 0, time.time() + 10
        streams = set(said)
        while streams and time.time() < until:
            for stream in select.select(list(streams), [], [], 0.1)[0]:
                data = os.read(stream, 4096)
                if not data:
                    streams.discard(stream)
                said[stream] += data
            asks = said[run.stderr.fileno()]
            if left and asks[answered:].rstrip(b' ').endswith(b':'):
                answered = len(asks)
                os.write(end_here, left.pop(0).encode() + b'\n')
        if streams:
            run.kill()
        run.wait()
        os.close(end_here)
        return {'out': same(said[run.stdout.fileno()].decode(), room), 'err': said[run.stderr.fileno()].decode(), 'code': run.returncode, 'unused answers': left, 'account': (room / 'account').exists()}


def main():
    words = [w for w in sys.argv[1:] if not w.startswith('--source')]
    source = sys.argv[sys.argv.index('--source') + 1] if '--source' in sys.argv else None
    version = next((w for w in words if w != source), 'v2.8.3')
    real = built(version, source)
    tried, wrong = 0, 0
    cases = [(f'{line}   with {", ".join(state) or "nothing"}', lambda p, s=state, l=line: asked(p, s, l)) for state, line in QUESTIONS]
    cases += [(f'auth login, and {len(answers)} answers: {" ".join(answers[1:])}', lambda p, a=answers: signed_in(p, a)) for answers in SIGN_INS]
    for name, ask in cases:
        theirs, ours = ask(real), ask(STAND_IN)
        tried += 1
        if theirs == ours:
            continue
        wrong += 1
        print(f'{name}')
        for key in theirs:
            if theirs[key] != ours[key]:
                print(f'  {key}\n    ipatool  {theirs[key]!r}\n    ours     {ours[key]!r}')
    print(f'{tried} tried, {wrong} differ from ipatool {version}')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
