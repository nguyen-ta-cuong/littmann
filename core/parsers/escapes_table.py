"""Writes escapes_table.blood: what HTML calls each character that has a name there.

    python3 core/parsers/escapes_table.py > core/parsers/escapes_table.blood

The names are those of the HTML standard, as Python has them. Those that stand for two characters at once are left out: nearly
all of them are signs of mathematics."""
from html.entities import html5

rows, row = [], ''
for name in sorted(n[:-1] for n in html5 if n.endswith(';') and len(html5[n]) == 1):
    # The oldest names need no semicolon behind them.
    row += '%s%s%x ' % (name, ':' if name in html5 else '=', ord(html5[name + ';']))
    if len(row) > 170: rows, row = rows + [row], ''
rows.append(row)
print('/// Written by escapes_table.py, from the names of characters in HTML. Each row has the first of its names in front of it. Behind each name stands its character in hexadecimal digits, with a')
print('/// `:` in between when that name needs no semicolon at its end, and else with a `=`.')
print('namespace parsers.escapes\n')
print('priv const NAMES: [(str, str); %d] = [' % len(rows))
for r in rows: print('    ("%s", " %s"),' % (r[:r.index('=' if '=' in r.split()[0] else ':')], r))
print(']')
