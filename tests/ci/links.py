#!/usr/bin/env python3
"""Says which links in the Markdown files of this repository lead nowhere: tests/ci/links.py

It looks at files, folders and headings in the repository, and asks no server. The docs in site/docs have addresses of the
website, which site/build.mjs checks."""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
HERE = 'https://github.com/nguyen-ta-cuong/littmann/'


def plain(text):
    """The text without its code, which can have brackets that are no links."""
    text = re.sub(r'^(`{3,}|~{3,}).*?^\1', '', text, flags=re.S | re.M)
    return re.sub(r'`[^`\n]*`', '``', text)


def places(path):
    """The names of the headings, as GitHub makes them."""
    seen, out = {}, set()
    for title in re.findall(r'^#{1,6} +(.+?) *#*$', re.sub(r'^(`{3,}).*?^\1', '', path.read_text(encoding='utf-8'), flags=re.S | re.M), re.M):
        title = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title).replace('`', '')
        name = re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')
        n = seen.get(name, 0)
        seen[name] = n + 1
        out.add(name if n == 0 else f'{name}-{n}')
    return out


def main():
    listed = subprocess.run(['git', '-C', ROOT, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '*.md'], capture_output=True, text=True, check=True).stdout
    wrong, links = [], 0
    for name in filter(None, listed.split('\0')):
        path = ROOT / name
        if name.startswith('site/docs/') or not path.is_file():
            continue
        text = plain(path.read_text(encoding='utf-8'))
        said = re.findall(r'\]\(<?([^)>\s]+)>?(?: "[^"]*")?\)', text) + re.findall(r'^\[[^\]]+\]: *(\S+)', text, re.M) + re.findall(r'(?:href|src|srcset)="([^"]+)"', text)
        for link in said:
            links += 1
            form = re.fullmatch(re.escape(HERE) + r'issues/new\?template=([\w.-]+)', link)
            if form:
                if not (ROOT / '.github/ISSUE_TEMPLATE' / form[1]).is_file():
                    wrong.append(f'{name}: there is no form {form[1]}')
                continue
            if re.match(r'[a-z]+:', link):
                continue
            to, _, at = link.partition('#')
            target = (path.parent / unquote(to)).resolve() if to else path
            if not target.exists() or not target.is_relative_to(ROOT):
                wrong.append(f'{name}: {link} is not there')
            elif at and target.suffix == '.md' and at not in places(target):
                wrong.append(f'{name}: {link} names no heading there')
    print('\n'.join(wrong) or f'{links} links, all of them lead somewhere')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
