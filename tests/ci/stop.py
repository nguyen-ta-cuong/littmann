#!/usr/bin/env python3
"""stop.py: ends the program in the middle of a download and of a recording, and looks whether anything goes on without it.

`littmann store` and `littmann mcp` start `ipatool`, in a group of processes of its own. Control-C, `kill`, a terminal that closes and an agent that has
enough all have to end that as well, and half of an app must not stay on the disk. The App Store is the made-up one of tests/store, whose downloads wait
in their middle, so nothing goes online and nobody's account is touched.
`littmann record` starts a simulator and an app in it. After the same signals, neither may go on, and no file may be left. The Xcode is made up as well: a
script that notes what it is asked for and whether the simulator is on, and an app that only sleeps. So no simulator starts. Somebody can also turn that one off in
the middle, and then the program has to say so. All of this takes some seconds.
$LITTMANN is the program, and without that build/littmann.
"""
import glob
import io
import json
import os
import plistlib
import pty
import signal
import struct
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


class Place:
    """Where a command of the program works in the folder `at`: `command` does it alone, and `call` is the same for an agent."""

    def talk(self):
        """An agent that has asked for it."""
        agent = subprocess.Popen([LITTMANN, 'mcp'], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        call = {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': self.call[0], 'arguments': self.call[1]}}
        agent.stdin.write(''.join(json.dumps(line) + '\n' for line in HELLO + [call]).encode())
        agent.stdin.flush()
        return agent


class Shop(Place):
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
        self.command = [LITTMANN, 'store', 'download', '6400000001', '--output', self.out, '--quiet']
        self.call = ('store_download', {'app': '6400000001', 'output': self.out})

    def is_half_done(self):
        return until(lambda: glob.glob(os.path.join(self.out, '.littmann-get-*', 'app.ipa.tmp')))

    def left(self):
        """What goes on without the program, and what is on the disk."""
        with open(os.path.join(self.at, 'at-work')) as f:
            return ([] if is_gone(int(f.read())) else ['ipatool']) + os.listdir(self.out)

    def end(self):
        """Whatever is still at work ends here in any case."""
        open(os.path.join(self.at, 'go'), 'w').close()


XCRUN = r'''#!/bin/sh
at=$(dirname "$0")/../../..
echo "$*" >> "$at/calls"
case "$1 $2" in
  "--sdk iphonesimulator") while [ $# -gt 1 ]; do [ "$1" = -o ] && : > "$2"; shift; done ;;
  "simctl list") sed "s/STATE/$(cat "$at/state")/" "$at/list.json" ;;
  "simctl boot") echo Booted > "$at/state" ;;
  "simctl bootstatus") [ ! -e "$at/slow-start" ] || sleep 60 ;;
  "simctl shutdown") echo Shutdown > "$at/state" ;;
  "simctl launch") cp "$at/hits" "$SIMCTL_CHILD_LITTMANN_HITS"; sleep 1000 > /dev/null 2>&1 & echo $! > "$at/app"; echo "com.example.nimbus: $!" ;;
  "simctl terminate") kill -9 "$(cat "$at/app")" ;;
esac
'''


def a_program(text_bytes):
    """The headers of a program for the simulator, with this much code in it."""
    size = 0x4000 + text_bytes
    code = struct.pack('<16s16sQQIIIIIIII', b'__text', b'__TEXT', 0x100004000, text_bytes, 0x4000, 2, 0, 0, 0, 0, 0, 0)
    commands = [struct.pack('<II16sQQQQIIII', 0x19, 152, b'__TEXT', 0x100000000, size, 0, size, 5, 5, 1, 0) + code, struct.pack('<IIIIII', 0x32, 24, 7, 0x110000, 0x1a0000, 0)]
    head = struct.pack('<IIIIIIII', 0xfeedfacf, 0x0100000c, 0, 2, len(commands), sum(map(len, commands)), 0x200085, 0)
    return (head + b''.join(commands)).ljust(size, b'\0')


class Desk(Place):
    """A made-up Xcode with one simulator, which is off, and a build of Nimbus with one function."""

    def __init__(self, at):
        self.at, self.out = at, os.path.join(at, 'out')
        app = os.path.join(at, 'Nimbus.app')
        for folder in (self.out, app, os.path.join(at, 'Xcode', 'usr', 'bin')):
            os.makedirs(folder)
        path = b'/x/Nimbus.app/Nimbus'
        image = struct.pack('<QQQIIII', 0x100000000, 0x100004000, 4096, 1, 0, len(path), 0) + path
        head = b'lmhits\0\1' + struct.pack('<QQIIQQQQ', 1, 4, 1, 1, 2, 2, 0, 1)
        runtime = 'com.apple.CoreSimulator.SimRuntime.iOS-26-5'
        for name, text in {
            'Xcode/usr/bin/xcrun': XCRUN.encode(), 'hits': head + image.ljust(1088, b'\0') + struct.pack('<IIQ', 0, 1, 0).ljust(64, b'\0'),
            'list.json': json.dumps({'runtimes': [{'identifier': runtime, 'version': '26.5'}], 'devices': {runtime: [{'udid': 'U', 'name': 'iPhone 17', 'state': 'STATE', 'isAvailable': True}]}}).encode(), 'state': b'Shutdown',
            'Nimbus.app/Info.plist': plistlib.dumps({'CFBundleIdentifier': 'com.example.nimbus', 'CFBundleExecutable': 'Nimbus'}), 'Nimbus.app/Nimbus': a_program(4096),
            'map.txt': b'# Path: /b/Nimbus.app/Nimbus\n# Arch: arm64\n# Object files:\n[  0] linker synthesized\n[  1] /b/Home.o\n# Sections:\n# Address\tSize    \tSegment\tSection\n'
                       b'0x100004000\t0x00001000\t__TEXT\t__text\n# Symbols:\n# Address\tSize    \tFile  Name\n0x100004000\t0x00001000\t[  1] _main\n'}.items():
            with open(os.path.join(at, name), 'wb') as f:
                f.write(text)
        os.chmod(os.path.join(at, 'Xcode/usr/bin/xcrun'), 0o755)
        self.env = {'HOME': os.path.join(at, 'home'), 'PATH': '/usr/bin:/bin', 'TMPDIR': at, 'DEVELOPER_DIR': os.path.join(at, 'Xcode')}
        output = os.path.join(self.out, 'now.json')
        self.command = [LITTMANN, 'record', app, '--linkmap', os.path.join(at, 'map.txt'), '--simulator', 'U', '--seconds', '60', '--output', output, '--quiet']
        self.call = ('record', {'app': app, 'linkmap': [os.path.join(at, 'map.txt')], 'simulator': 'U', 'seconds': 60, 'output': output})

    def calls(self):
        try:
            with open(os.path.join(self.at, 'calls')) as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def is_half_done(self):
        """The app runs, or with `slow-start` the simulator is about to."""
        return until(lambda: os.path.exists(os.path.join(self.at, 'app')) or os.path.exists(os.path.join(self.at, 'slow-start')) and any('bootstatus' in c for c in self.calls()))

    def app(self):
        """The number of the process of the app, once that has started."""
        try:
            with open(os.path.join(self.at, 'app')) as f:
                return int(f.read())
        except FileNotFoundError:
            return None

    def left(self):
        app = self.app()
        return ([] if app is None or is_gone(app) else ['the app']) + ([] if self.calls()[-1] == 'simctl shutdown U' else ['the simulator']) + os.listdir(os.path.join(self.at, 'dev.littmann.launches')) + os.listdir(self.out)

    def end(self):
        if self.app() is not None and not is_gone(self.app()):
            os.kill(self.app(), signal.SIGKILL)


def is_gone(pid):
    try:
        os.kill(pid, 0)
        return False
    except ProcessLookupError:
        return True


def ends(p, seconds=5):
    try:
        return p.wait(seconds)
    except subprocess.TimeoutExpired:
        p.kill()
        return 'nothing in %d s' % seconds


def ended_by(number, in_background=False):
    def case(shop):
        # A script has what it starts in the background ignore Control-C, and whatever starts this one here can be such a script as well.
        p = subprocess.Popen(shop.command, env=shop.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             preexec_fn=lambda: signal.signal(number, signal.SIG_IGN if in_background else signal.SIG_DFL))
        assert shop.is_half_done()
        p.send_signal(number)
        code = ends(p)
        # A script that runs this has to see that it was a signal.
        assert code == (128 + number if in_background else -number), 'it ended with %s' % code
        assert p.stdout.read() == b''
    return case


def reader_goes_first(desk):
    """`littmann record ... 2>&1 | tee log`: Control-C ends both, and what the first of them says on its way out reaches nobody."""
    p = subprocess.Popen([word for word in desk.command if word != '--quiet'], env=desk.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    assert desk.is_half_done()
    p.stdout.close()
    p.send_signal(signal.SIGINT)
    code = ends(p)
    assert code == -signal.SIGINT, 'it ended with %s' % code


def terminal_closes(shop, into_a_file=()):
    """`into_a_file` are the streams that do not go to the terminal."""
    pid, terminal = pty.fork()
    if pid == 0:
        for stream in into_a_file:
            os.dup2(os.open(os.path.join(shop.at, 'said'), os.O_WRONLY | os.O_CREAT), stream)
        os.execve(LITTMANN, shop.command, shop.env)
    assert shop.is_half_done()
    os.close(terminal)
    assert until(lambda: os.waitpid(pid, os.WNOHANG)[0] == pid, 5), 'it goes on without its terminal'


def goes_on_under_nohup(shop):
    with open(os.path.join(shop.at, 'said'), 'wb') as said:
        p = subprocess.Popen(shop.command, env=shop.env, stdout=said, stderr=said, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    assert shop.is_half_done()
    p.send_signal(signal.SIGHUP)
    time.sleep(0.5)
    open(os.path.join(shop.at, 'go'), 'w').close()
    assert ends(p, 20) == 0 and os.listdir(shop.out) == ['Nimbus 7.3.2.ipa'], os.listdir(shop.out)
    os.remove(os.path.join(shop.out, 'Nimbus 7.3.2.ipa'))


def agent_is_ended(shop, number=signal.SIGTERM):
    agent = shop.talk()
    assert shop.is_half_done()
    agent.send_signal(number)
    code = ends(agent)
    assert code == -number, 'it ended with %s' % code


def agent_loses_its_terminal(shop):
    """An agent in a terminal hands its own pipes to the server. When somebody closes the window, both get the signal for that."""
    agent_is_ended(shop, signal.SIGHUP)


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


def ends_while_it_runs(desk, turns_off):
    """What the program says when the app ends by itself, or because somebody `turns_off` the simulator."""
    p = subprocess.Popen(desk.command, env=desk.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert desk.is_half_done() and until(lambda: any(name.endswith('.hits') for _, _, names in os.walk(os.path.join(desk.at, 'dev.littmann.launches')) for name in names))
    if turns_off:
        with open(os.path.join(desk.at, 'state'), 'w') as f:
            f.write('Shutting Down')
    desk.end()
    code, said = ends(p), json.loads(p.stdout.read())['error']
    assert (code, said['code']) == (5, 'E_LAUNCH_FAILED'), 'it ended with %s: %s' % (code, said)
    return said['message']


def simulator_goes_off(desk):
    said = ends_while_it_runs(desk, turns_off=True)
    assert said.startswith('iPhone 17 went off before the recording was done.'), said


def app_ends(desk):
    said = ends_while_it_runs(desk, turns_off=False)
    assert said.startswith('Nimbus.app was active and ended within the next 60 seconds, after 1 function.'), said


def while_it_starts(desk):
    open(os.path.join(desk.at, 'slow-start'), 'w').close()
    ended_by(signal.SIGINT)(desk)


CASES = [(Shop, 'Control-C', ended_by(signal.SIGINT)), (Shop, 'Control-C for a script', ended_by(signal.SIGINT, in_background=True)), (Shop, 'kill', ended_by(signal.SIGTERM)), (Shop, 'a terminal that closes', terminal_closes), (Shop, 'nohup', goes_on_under_nohup),
         (Shop, 'kill for a server at work', agent_is_ended), (Shop, 'a terminal that closes on an agent', agent_loses_its_terminal), (Shop, 'an agent that has enough', agent_has_enough), (Shop, 'kill for a server with nothing to do', idle_agent),
         (Desk, 'Control-C for a recording', ended_by(signal.SIGINT)), (Desk, 'Control-C while the simulator starts', while_it_starts), (Desk, 'Control-C with tee behind it', reader_goes_first), (Desk, 'kill for a recording', ended_by(signal.SIGTERM)), (Desk, 'a terminal that closes on a recording', terminal_closes),
         (Desk, 'a terminal that closes on one whose report goes to a file', lambda desk: terminal_closes(desk, into_a_file=[1])), (Desk, 'a terminal that closes on one that says all into files', lambda desk: terminal_closes(desk, into_a_file=[1, 2])),
         (Desk, 'kill for a server that records', agent_is_ended), (Desk, 'an agent that has enough of a recording', agent_has_enough), (Desk, 'a terminal that closes on an agent that records', agent_loses_its_terminal),
         (Desk, 'a simulator that goes off', simulator_goes_off), (Desk, 'an app that ends in a simulator that goes on', app_ends)]

if __name__ == '__main__':
    failed = 0
    for kind, name, case in CASES:
        with tempfile.TemporaryDirectory() as at:
            place, why = kind(at), ''
            try:
                case(place)
                if not until(lambda: not place.left(), 2):
                    why = 'this is left: %s' % ', '.join(place.left())
            except AssertionError as e:
                why = str(e) or 'it never began'
            place.end()
            print('%s %s%s' % ('FAIL' if why else 'ok  ', name, ': ' + why if why else ''))
            failed += bool(why)
            time.sleep(0.2 if why else 0)
    print('%d tried, %d failed' % (len(CASES), failed))
    sys.exit(1 if failed else 0)
