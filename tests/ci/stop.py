#!/usr/bin/env python3
"""stop.py: ends the program in the middle of a download, and looks whether anything goes on without it.

`littmann store` and `littmann mcp` start `ipatool`, in a group of processes of its own. Control-C, `kill`, a terminal that closes and an agent that has
enough all have to end that as well, and half of an app must not stay on the disk. The App Store is the made-up one of tests/store, whose downloads wait
in their middle, so nothing goes online and nobody's account is touched. That takes some seconds.
$LITTMANN is the program, and without that build/littmann.
"""
import glob
import io
import json
import os
import plistlib
import pty
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.path.realpath(os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann'))
HELLO = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'stop', 'version': '1'}}},
         {'jsonrpc': '2.0', 'method': 'notifications/initialized'}]


def an_app():
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('Payload/Nimbus.app/Info.plist', plistlib.dumps({'CFBundleIdentifier': 'com.example.nimbus', 'CFBundleShortVersionString': '7.3.2', 'CFBundleVersion': '4087', 'CFBundleExecutable': 'Nimbus'}))
        z.writestr('Payload/Nimbus.app/Nimbus', b'\0' * 4096)
    return out.getvalue()


def until(done, seconds=20):
    """Whether `done()` becomes true in time."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if done():
            return True
        time.sleep(0.02)
    return False


class Shop:
    """The made-up App Store in the folder `at`, with somebody who is signed in."""

    def __init__(self, at):
        self.at, self.out = at, os.path.join(at, 'out')
        os.makedirs(self.out)
        for name in ('ipatool', 'curl'):
            os.symlink(os.path.join(ROOT, 'tests', 'store', name), os.path.join(at, name))
        for name, text in {'account': b'robin@example.com', 'owned-6400000001': b'', 'slow': b'', 'app.ipa': an_app()}.items():
            with open(os.path.join(at, name), 'wb') as f:
                f.write(text)
        self.env = {'HOME': os.path.join(at, 'home'), 'PATH': '/usr/bin:/bin', 'TMPDIR': at, 'LITTMANN_STORE_PROGRAMS': at}
        self.download = [LITTMANN, 'store', 'download', '6400000001', '--output', self.out, '--quiet']

    def is_half_done(self):
        return until(lambda: glob.glob(os.path.join(self.out, '.littmann-get-*', 'app.ipa.tmp')))

    def is_clean(self):
        """Whether no `ipatool` is left, and nothing on the disk."""
        with open(os.path.join(self.at, 'at-work')) as f:
            pid = int(f.read())
        try:
            os.kill(pid, 0)
            return False
        except ProcessLookupError:
            return os.listdir(self.out) == []

    def talk(self):
        """An agent that has asked for the download."""
        agent = subprocess.Popen([LITTMANN, 'mcp'], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        call = {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'store_download', 'arguments': {'app': '6400000001', 'output': self.out}}}
        agent.stdin.write(''.join(json.dumps(line) + '\n' for line in HELLO + [call]).encode())
        agent.stdin.flush()
        return agent


def ends(p, seconds=5):
    try:
        return p.wait(seconds)
    except subprocess.TimeoutExpired:
        p.kill()
        return 'nothing in %d s' % seconds


def ended_by(number, in_background=False):
    def case(shop):
        # A script has what it starts in the background ignore Control-C, and whatever starts this one here can be such a script as well.
        p = subprocess.Popen(shop.download, env=shop.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             preexec_fn=lambda: signal.signal(number, signal.SIG_IGN if in_background else signal.SIG_DFL))
        assert shop.is_half_done()
        p.send_signal(number)
        code = ends(p)
        # A script that runs this has to see that it was a signal.
        assert code == (128 + number if in_background else -number), 'it ended with %s' % code
        assert p.stdout.read() == b''
    return case


def terminal_closes(shop):
    pid, terminal = pty.fork()
    if pid == 0:
        os.execve(LITTMANN, shop.download, shop.env)
    assert shop.is_half_done()
    os.close(terminal)
    assert until(lambda: os.waitpid(pid, os.WNOHANG)[0] == pid, 5), 'it goes on without its terminal'


def goes_on_under_nohup(shop):
    with open(os.path.join(shop.at, 'said'), 'wb') as said:
        p = subprocess.Popen(shop.download, env=shop.env, stdout=said, stderr=said, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    assert shop.is_half_done()
    p.send_signal(signal.SIGHUP)
    time.sleep(0.5)
    open(os.path.join(shop.at, 'go'), 'w').close()
    assert ends(p, 20) == 0 and os.listdir(shop.out) == ['Nimbus 7.3.2.ipa'], os.listdir(shop.out)
    os.remove(os.path.join(shop.out, 'Nimbus 7.3.2.ipa'))


def agent_is_ended(shop):
    agent = shop.talk()
    assert shop.is_half_done()
    agent.send_signal(signal.SIGTERM)
    code = ends(agent)
    assert code == -signal.SIGTERM, 'it ended with %s' % code


def agent_has_enough(shop):
    """What the libraries for agents do: they close the stream, wait for two seconds, and then use force."""
    agent = shop.talk()
    assert shop.is_half_done()
    agent.stdin.close()
    time.sleep(2)
    if agent.poll() is None:
        agent.send_signal(signal.SIGTERM)
    code = ends(agent, 2)
    assert code in (0, -signal.SIGTERM), 'it ended with %s' % code


def idle_agent(shop):
    open(os.path.join(shop.at, 'go'), 'w').close()
    agent = shop.talk()
    assert until(lambda: os.path.exists(os.path.join(shop.out, 'Nimbus 7.3.2.ipa')))
    os.remove(os.path.join(shop.out, 'Nimbus 7.3.2.ipa'))
    time.sleep(0.3)
    agent.send_signal(signal.SIGTERM)
    assert ends(agent, 2) == -signal.SIGTERM


CASES = [('Control-C', ended_by(signal.SIGINT)), ('Control-C for a script', ended_by(signal.SIGINT, in_background=True)), ('kill', ended_by(signal.SIGTERM)), ('a terminal that closes', terminal_closes), ('nohup', goes_on_under_nohup),
         ('kill for a server at work', agent_is_ended), ('an agent that has enough', agent_has_enough), ('kill for a server with nothing to do', idle_agent)]

if __name__ == '__main__':
    failed = 0
    for name, case in CASES:
        with tempfile.TemporaryDirectory() as at:
            shop, why = Shop(at), ''
            try:
                case(shop)
                if not shop.is_clean():
                    why = 'something is left: %s' % os.listdir(shop.out)
            except AssertionError as e:
                why = str(e) or 'the download never began'
            # Whatever is still at work ends here in any case.
            open(os.path.join(at, 'go'), 'w').close()
            print('%s %s%s' % ('FAIL' if why else 'ok  ', name, ': ' + why if why else ''))
            failed += bool(why)
            time.sleep(0.2 if why else 0)
    print('%d tried, %d failed' % (len(CASES), failed))
    sys.exit(1 if failed else 0)
