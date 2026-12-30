"""Writes forms_table.blood: what each character with a mark on it is made of, as Unicode says it.

    python3 core/parsers/forms_table.py > core/parsers/forms_table.blood

macOS takes the names of files apart in the same way, but for a few old symbols, which it leaves alone. Hangul is worked out
in forms.blood."""
import unicodedata

rows = []
for c in range(0x80, 0x30000):
    parts = unicodedata.decomposition(chr(c)).split()
    # `<compat>` and others are characters that only look alike.
    if not parts or parts[0].startswith('<') or 0xAC00 <= c <= 0xD7A3 or 0x2000 <= c <= 0x2FFF or 0xF900 <= c <= 0xFAFF or c >= 0x2F800: continue
    first, second = int(parts[0], 16), int(parts[1], 16) if len(parts) > 1 else 0
    rows.append('(%#x, %#x, %#x)' % (c, first, second))
print('/// Written by forms_table.py, from Unicode %s. Each character in it, the one that it begins with, and the mark on that, or 0' % unicodedata.unidata_version)
print('/// when it is only another way to write the first one. Both can be in the table themselves.')
print('namespace parsers.forms\n')
print('priv const PARTS: [(u32, u32, u32); %d] = [' % len(rows))
for i in range(0, len(rows), 8): print('    ' + ', '.join(rows[i:i + 8]) + ',')
print(']')
