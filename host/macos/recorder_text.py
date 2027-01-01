"""Writes recorder_text.blood: the source of the recorder as a constant, so that the program can hand it to the compiler on the Mac of the user.

    python3 host/macos/recorder_text.py > host/macos/recorder_text.blood

Run it after each change to recorder.c. A test compares the two."""
import os

with open(os.path.join(os.path.dirname(os.path.realpath(__file__)), 'recorder.c'), encoding='utf-8') as f:
    source = f.read()
# A raw text ends at the first quote with as many of these behind it.
marks = '#'
while '"' + marks in source:
    marks += '#'
print('/// Written by recorder_text.py, from recorder.c.')
print('namespace host.macos\n')
print('/// The recorder, in C. It is compiled where it is used, so no program for iOS has to be a part of Littmann.')
print('pub const RECORDER: str = r%s"%s"%s' % (marks, source, marks))
