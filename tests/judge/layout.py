#!/usr/bin/env python3
"""layout.py SEED COUNT FOLDER [FOLDER...]

Compares how the finder of dead code reads Swift with how Apple's parser does. It takes small files of Swift from the folders,
such as clones of public repositories, and gives each of the COUNT copies another layout: line ends, comments and room of every kind between
the words, and other texts and regular expressions. For each copy that the compiler accepts,

- every declaration has to begin and to end where the compiler says, and
- every name that the compiler sees in the code has to be one that the finder sees.

Otherwise something in use can look dead, or a removal can take too much. A file that the finder says it does not understand counts as used
with all in it, so that is no mistake, and is only counted. The exit code is 1 when there was one: the copy stays in the folder that is printed.

It takes the reader from $JUDGE, or from build/judge: `blood build judge.main -o build/judge`. 700 copies take less than a minute.
"""
import bisect
import collections
import concurrent.futures
import os
import random
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
JUDGE = os.environ.get('JUDGE') or os.path.join(ROOT, 'build', 'judge')
FRONTEND = subprocess.run(['xcrun', '-f', 'swift-frontend'], capture_output=True, text=True).stdout.strip()
# What can stand between two words, and what some of it looks like to somebody who reads too quickly.
ROOM = ['\n', '\n', '\n\n', '\n    ', '\r\n', '\r', ' ', '  ', '\t', '\x0b', '\x0c', '\u00a0', '', '',
        ' /* c */ ', '/**/', ' /* a\n b */ ', '/* a\r b */', ' /* /* x */ y */ ', ' /***/ ', ' /* Docs/**/*.md */ ', ' /*/**/*/ ', ' /* " */ ', ' /* ` */ ',
        ' /* // */ ', ' /* } */ ', ' /* { ( */ ', ' /** a */ ', ' /* /* a */*** */ ', ' /* a **/ ', ' /*\n*/ ', ' /* x */ /* y */ ', ' /* */// b\n',
        ' // c\n', ' // "\n', ' // /*\n', ' // */\n', ' // }\n', ' // `\n', ' //\n', ' /// d\n', ' // \\\n', ' // \'\r', ' // e\r\n', '\n// f\n', '\n/* g */\n', '\n#if DEBUG\n#endif\n']
TEXTS = ['#"""#', '#"a"b"#', '"\\("x")"', '"\\("\\("y")")"', '#"\\("#', '"""\n    "x"\n    """', '#"""\n  "# x\n  """#', '"\\u{22}"', '"/*"', '"//"', '"\\\\"',
         '#"\\#("a")"#', '"\\(1 + (2))"', '"\\([1: "}"])"', '"\\"\\\\"', '##"a"#b"##', '""', '#""#', '"\\(")")"', '"\\("(")"', '"{"', '"}"', '"`"',
         '/^#/', '/#\\w+/', '/[\\/*]/', '/\\/\\//', '/"/', '/[{"]/', '#/a/*b/#', '#/"/#', '##/a/#b/##', '#/\n  a # b "\n/#', '/\\(/', '/a\\/*/',
         '"\\(#"""#)"', '"\\(#/"/#)"', '"\\({ $0 }("a"))"', '"""\n  \\("""\n    }\n    """)\n  """', '"\\(/* ) */ 1)"', "\"'\"", '"\\\n"']
KNOWN = sorted((t.encode() for t in TEXTS if len(t) > 2), key=len, reverse=True)
GAP = re.compile(r'[ \t]*\n[ \t]*|[ \t]+|(?<=[\w)>\]}])(?=[(){}\[\]:,<>?.=;])|(?<=[(){}\[\]:,<>;=])(?=[\w("@#.\[{])')

# The nodes in the dump of the compiler that say what is declared, and the words that can stand in front of one.
NODE = re.compile(r'^( *)\((\w+)(.*)$')
RANGE = re.compile(r'range=\[[^\]]*?:(\d+):(\d+) - line:(\d+):(\d+)\]')
SPOKEN = re.compile(r'(?:name|field|id)="([^"]*)"')
TYPES = {'class_decl', 'struct_decl', 'enum_decl', 'actor_decl', 'protocol', 'extension_decl'}
OTHERS = {'func_decl', 'constructor_decl', 'destructor_decl', 'subscript_decl', 'typealias', 'pattern_binding_decl', 'var_decl'}
# What only holds others: whatever is in one of these is no member of the type around it.
BODIES = {'accessor_decl', 'enum_case_decl', 'associated_type_decl', 'top_level_code_decl', 'macro_decl', 'macro_expansion_decl', 'if_config_decl', 'operator_decl', 'import_decl', 'pattern_named'}
FRONT = re.compile(rb'(?:(?:static|class|public|private|internal|fileprivate|open|package|final|override|lazy|weak|unowned|mutating|nonmutating|indirect|required|convenience|dynamic|optional|prefix|postfix|infix|nonisolated|isolated|distributed|async|borrowing|consuming|sending)(?:\([\w ]+\))?\s+)+$')


def end_of_token(b, i):
    """Where the token at `i` ends, the last one of a declaration."""
    # Of `throws(E)`, the compiler counts the last bracket to nothing.
    thrown = re.match(rb'[\w.]*\s*\)', b[i:]) if re.search(rb'\bthrows\s*\([\w.\s]*$', b[max(0, i - 80):i]) else None
    if thrown:
        return i + thrown.end()
    for t in KNOWN:
        # One over several lines has the line ends of the copy.
        for said in (t, t.replace(b'\n', b'\r\n'), t.replace(b'\n', b'\r')):
            if b.startswith(said, i):
                return i + len(said)
    if b[i:i + 3] == b'"""':
        j = b.find(b'"""', i + 3)
        return j + 3 if j >= 0 else len(b)
    if b[i:i + 1] == b'"':
        j, deep = i + 1, 0
        while j < len(b):
            if b[j:j + 2] == b'\\(':
                deep, j = deep + 1, j + 2
            elif deep:
                deep += {b'(': 1, b')': -1}.get(b[j:j + 1], 0)
                j += 1
            elif b[j:j + 1] == b'\\':
                j += 2
            elif b[j:j + 1] in (b'"', b'\n'):
                return j + (b[j:j + 1] == b'"')
            else:
                j += 1
        return j
    if b[i:i + 1] == b'`':
        return b.index(b'`', i + 1) + 1
    m = re.compile(rb'(#+)"(?!"").*?"\1|(?:0x[\da-fA-F_.]+[pP]|\d[\d_.]*[eE])[+-]\d+|[\w$.@#]+|[^\w\s]', re.S).match(b, i)
    return m.end() if m else i + 1


def another_layout(chance, text):
    """`text` with something else in some of its gaps, and in place of some of its texts."""
    gaps = [m.span() for m in GAP.finditer(text)]
    if not gaps:
        return None
    out, at = [], 0
    for a, z in sorted(chance.sample(gaps, min(chance.choice([1, 1, 2, 3, 5, 8, 13]), len(gaps)))):
        if a >= at:
            out += [text[at:a], chance.choice(ROOM)]
            at = z
    text = ''.join(out) + text[at:]
    if chance.random() < .5:
        texts = [m.span() for m in re.finditer(r'"[^"\\\n]*"', text)]
        for a, z in sorted(chance.sample(texts, min(len(texts), chance.choice([1, 1, 2, 3]))), reverse=True):
            text = text[:a] + chance.choice(TEXTS) + text[z:]
    ends = chance.random()
    return text.replace('\n', '\r\n') if ends < .1 else text.replace('\n', '\r') if ends < .13 else text


def ask_the_compiler(path):
    """What Apple's parser says about the file: its dump and the names in the code, or nothing when it does not accept the file."""
    try:
        p = subprocess.run([FRONTEND, '-frontend', '-dump-parse', '-parse-as-library', '-swift-version', '6', '-enable-bare-slash-regex', path], capture_output=True, timeout=50)
    except subprocess.TimeoutExpired:
        return None
    if p.returncode != 0 or b'error:' in p.stderr:
        return None
    dump = p.stdout.decode('utf8', 'replace')
    names = {w for m in SPOKEN.finditer(dump) for w in re.split(r'\W+', m.group(1)) if re.fullmatch(r'[A-Za-z_]\w{2,}', w)}
    return dump, sorted(names)


def declared(b, dump):
    """Every declaration that is not in the body of a function: its kind, its line, and where it begins and ends, with its attributes."""
    starts = [0] + [m.end() for m in re.finditer(rb'\n', b)]
    top = {'kind': 'file', 'in': [], 'room': -1, 'above': []}
    stack = [top]
    for line in dump.split('\n'):
        m = NODE.match(line)
        if not m:
            continue
        room, kind, rest = len(m.group(1)), m.group(2), m.group(3)
        while stack[-1]['room'] >= room:
            stack.pop()
        r = RANGE.search(rest)
        node = {'kind': kind, 'room': room, 'in': [], 'above': [], 'at': tuple(map(int, r.groups())) if r else None}
        if kind.endswith('_attr'):
            if r and 'implicit' not in rest:
                stack[-1]['above'].append(node)
        elif kind in TYPES | OTHERS | BODIES:
            stack[-1]['in'].append(node)
        else:
            node['in'] = stack[-1]['in']
        stack.append(node)
    out = []

    def walk(nodes):
        for i, n in enumerate(nodes):
            if n['kind'] in TYPES:
                walk(n['in'])
            if n['kind'] not in TYPES | OTHERS or n['kind'] == 'var_decl' or not n['at']:
                continue
            # The attributes of `@State var a` are said of the variable after it.
            more = nodes[i + 1]['above'] if n['kind'] == 'pattern_binding_decl' and i + 1 < len(nodes) and nodes[i + 1]['kind'] == 'var_decl' else []
            begins = starts[n['at'][0] - 1] + n['at'][1] - 1
            for a in n['above'] + more:
                at = starts[a['at'][0] - 1] + a['at'][1] - 1
                begins = min(begins, at - (b[at - 1:at] == b'@'))
            front = FRONT.search(b, b.rfind(b'\n', 0, begins) + 1, begins)
            if front and not b[b.rfind(b'\n', 0, begins) + 1:front.start()].strip():
                begins = front.start()
            out.append((n['kind'], b.count(b'\n', 0, begins) + 1, begins, end_of_token(b, starts[n['at'][2] - 1] + n['at'][3] - 1)))
    walk(top['in'])
    return out


def ask_the_finder(folder, asked):
    """What the finder says about each of the files `asked`, which come with names: why it does not understand it, names it does not see, and parts."""
    listed = os.path.join(folder, 'list')
    with open(listed, 'w') as f:
        f.write('\n'.join('\t'.join([path] + names) for path, names in asked))
    out, here = {}, None
    for line in subprocess.run([JUDGE, listed], capture_output=True).stdout.decode('utf8', 'replace').split('\n'):
        x = line.split('\t')
        if x[0] == 'file':
            here = out[x[1]] = {'odd': x[2], 'unseen': x[3].split(), 'parts': collections.defaultdict(list)}
        elif x[0] == 'part':
            here['parts'][int(x[1])].append(int(x[2]))
    return out


def compare(b, dump, found, count):
    """What is wrong with what the finder `found` in the file with the bytes `b`."""
    # The compiler has a name for some things that the code does not say, such as `init`.
    wrong = ['does not see the name %s' % n for n in found['unseen'] if n.encode() in b]
    if found['odd']:
        count['not understood'] += 1
        return wrong
    if re.search(rb'\r(?!\n)', b):
        # The compiler counts the lines of such a file in a way of its own.
        count['with CR alone'] += 1
        return wrong
    for kind, line, begins, ends in declared(b, dump):
        count['declarations'] += 1
        mine = found['parts'].get(begins)
        if mine is None:
            wrong.append('no declaration at line %d, where the compiler has one (%s)' % (line, kind))
        elif ends not in mine:
            far = max(mine)
            between = re.sub(rb'/\*.*?\*/|//[^\n\r]*|\s', b'', b[ends:far], flags=re.S)
            if far > ends and between not in (b'', b';'):
                wrong.append('the one at line %d (%s) ends %d bytes too late, after %r' % (line, kind, far - ends, b[ends:far][:60]))
            count['ends elsewhere in room, or sooner'] += far < ends or between in (b'', b';')
    return wrong


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    chance, wanted = random.Random('layout ' + sys.argv[1]), int(sys.argv[2])
    if not os.path.exists(JUDGE):
        sys.exit('there is no %s: blood build judge.main -o build/judge' % JUDGE)
    corpus = []
    for folder in sys.argv[3:]:
        for top, folders, files in os.walk(folder):
            folders[:] = sorted(f for f in folders if f not in ('.git', '.build', 'DerivedData'))
            corpus += [os.path.join(top, f) for f in sorted(files) if f.endswith('.swift') and not os.path.islink(os.path.join(top, f)) and 200 < os.path.getsize(os.path.join(top, f)) < 7000]
    if not corpus:
        sys.exit('there are no small files of Swift in these folders')
    count, bad, made = collections.Counter(), 0, 0
    folder = tempfile.mkdtemp(prefix='littmann-layout-')
    while made < wanted:
        copies = []
        for _ in range(min(240, wanted - made)):
            source = chance.choice(corpus)
            with open(source, 'rb') as f:
                text = another_layout(chance, f.read().decode('utf8', 'replace'))
            made += 1
            if text is not None:
                copies.append((os.path.join(folder, '%d.swift' % made), source))
                with open(copies[-1][0], 'wb') as f:
                    f.write(text.encode())
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            said = list(pool.map(lambda c: ask_the_compiler(c[0]), copies))
        good = [(path, source, s) for (path, source), s in zip(copies, said) if s]
        found = ask_the_finder(folder, [(path, s[1]) for path, _, s in good]) if good else {}
        count['accepted by the compiler'] += len(good)
        for path, source, s in good:
            with open(path, 'rb') as f:
                wrong = compare(f.read(), s[0], found[path], count) if path in found else ['the finder says nothing about it']
            if wrong:
                bad += 1
                print('%s, from %s: %s%s' % (path, source, '; '.join(wrong[:3]), ' and %d more' % (len(wrong) - 3) if len(wrong) > 3 else ''), flush=True)
            else:
                os.remove(path)
        for (path, _), s in zip(copies, said):
            if not s:
                os.remove(path)
    print('%d copies of %d files: %s. %d wrong%s' % (made, len(corpus), ', '.join('%d %s' % (n, what) for what, n in count.items()), bad, ', in ' + folder if bad else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
