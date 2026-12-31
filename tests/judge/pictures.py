#!/usr/bin/env python3
"""pictures.py [SEED] [--names N]

Asks Apple's tools two questions about the search for images and files, and compares their answers with those of littmann.

1. What stands for a picture? `actool` writes a symbol and the name for each of N pictures that chance has called after letters of many alphabets, digits, signs and emoji, for Swift and for
   Objective-C. Many of them lie in folders that provide a namespace, or in an atlas, and with an even SEED, the catalog provides one itself. An app that says such a symbol, or the name as a text,
   uses the picture, so littmann may not list it. One of which nobody says anything has to be listed, or this proves nothing. swiftc and Clang have to take the code that says them.
2. Which functions of iOS take the name of a picture or of a file as a text? This reads the headers and interfaces of the SDK. Called with a variable, each function whose name speaks of such a thing
   can ask for anything, so nothing may be certain beside it. Those that take something else are in OTHERS, where somebody has looked at each of them.

The exit code is 1 when the two do not agree. With 300 names, as without --names, it takes about 20 seconds. It takes the program from $LITTMANN, or from build/littmann.
"""
import concurrent.futures
import json
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import zlib

from conditions import LITTMANN, project, sdk

# What names are made of: words, letters of other alphabets, digits, signs that Xcode leaves out, and what it takes away at the end.
PARTS = ['hero', 'Icon', 'tab', 'bar', 'close', 'XL', 'big photo', 'naïve', 'Ünter', 'żółty', 'Домой', 'назад', 'Ελλάδα', '日本', 'アイコン', '한국', 'صورة', 'ไทย', 'Straße', 'İzmir', 'ñandu', '1', '2x', '07', '²', '½', '①', '٣',
         '-', '_', ' ', '.', ',', '+', '&', '%', '@', "'", '"', '(', ')', '★', '→', '™', '€', '°', '–', '·', '・', '😀', '👩‍💻', '🇻🇳', '❤️', 'Image', 'Color', 'image']

# Folders of the catalog, each of which provides a namespace. A third of the pictures lies in none.
FOLDERS = ['Icons', 'Icons/Small', 'Tab bar', 'v2.0', 'TabImage', 'Ünter wegs', '2 fast', 'Ships.spriteatlas', 'Icons/v3.1.spriteatlas']

# Functions of the SDK whose labels sound like it, and that take no name of a picture or a file of the app.
OTHERS = {
    # Of a file on the disk, whose path or type is known.
    'canExportFileExtension:extension', 'canImportFileExtension:extension', 'fileNameExtensionForType:typeName', 'filesOfType:fileUTType', 'forFileType:fileType', 'persistentStoreTypeForFileType:fileType',
    'textAttachmentViewProviderClassForFileType:fileType', 'typeWithFilenameExtension:filenameExtension', 'fileDesignator:fileDesignator', 'file:fileName', 'preferredFilename:fileName', 'preferredFilename:filename',
    'suggestedFilename:suggestedFilename', 'fileName:filename', 'filename:filename', 'forLocalizedResourcesOfType:ext',
    # What comes from elsewhere, or goes there.
    'resourceDidFailLoadingWithReason:reason', 'didFinishReceivingResourceWithName:resourceName', 'didStartReceivingResourceWithName:resourceName', 'creationRequestForAssetCollectionWithTitle:title', 'assetTitle:title',
    'addAssetsGroupAlbumWithName:name', 'localizedAssetPacksForLanguage:languageIdentifier', 'canResolveAssetNamed:name', 'resolveAssetNamed:name', 'suggestedResourceName:name',
    # An icon of the app, which is none of these resources, and files that a model learns from.
    'setAlternateIconName:alternateIconName', 'read(_:)',
    # Something within a scene, a model or an intent.
    'imageForParameterNamed:parameterName', 'imageByApplyingFilter:filterName', 'addUnwrappedTextureCoordinatesForAttributeNamed:textureCoordinateAttributeName', 'addOrthTanBasisForTextureCoordinateAttributeNamed:textureCoordinateAttributeName',
    'addTangentBasisForTextureCoordinateAttributeNamed:textureCoordinateAttributeName', 'flipTextureCoordinatesInAttributeNamed:textureCoordinateAttributeName', 'textureCoordinateAttributeNamed:textureCoordinateAttributeName',
    # A color, a pack of files that a server has, and a number that a profiler shows.
    'ColorResource(name:)', 'remove(assetPackWithID:)', 'status(ofAssetPackWithID:)', '__frameProfilerAddCustomStatistic(_:)',
}

THING = re.compile(r'image|icon|texture|picture|photo|atlas|sound|audio|movie|video|film|scene|particle|resource|asset|file', re.I)
# A path, an identifier or an address is no name.
NO_NAME = re.compile(r'path|identifier|url|contentsof|tofile|mappedfile|bundleid|format|system', re.I)


def png():
    """The smallest picture there is."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\0\xff\0\0\xff')) + chunk(b'IEND', b'')


def add_set(folder, name, kind='imageset', data=None, file='a.png'):
    there = os.path.join(folder, 'App', 'M.xcassets', f'{name}.{kind}')
    os.makedirs(there)
    with open(os.path.join(there, file), 'wb') as f:
        f.write(data or png())
    with open(os.path.join(there, 'Contents.json'), 'w', encoding='utf-8') as f:
        json.dump({'images' if kind == 'imageset' else 'data': [{'idiom': 'universal', 'filename': file}], 'info': {'author': 'xcode', 'version': 1}}, f)


def write(folder, path, text):
    with open(os.path.join(folder, path), 'w', encoding='utf-8') as f:
        f.write(text)


def listed(folder):
    """How sure littmann is of what it calls unused in there, by the name of the set or the file."""
    r = subprocess.run([LITTMANN, 'summary', '--project', folder, '--quiet', '--save-snapshot', os.path.join(folder, 'snapshot.json')], capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
    with open(os.path.join(folder, 'snapshot.json'), encoding='utf-8') as f:
        found = json.load(f)['findings']
    return {os.path.splitext(os.path.basename(x['source_paths'][0]))[0]: x['confidence'] for x in found if x['rule'] in ('unused_xcasset', 'unused_loose_resource')}


def made_names(chance, count):
    """Where so many pictures lie in the catalog, without an extension. What stands behind the last slash is different for each."""
    out = {}
    while len(out) < count:
        parts = [chance.choice(PARTS) for _ in range(chance.randint(1, 4))]
        # Something of its own, since Xcode makes no symbol when two names have the same.
        parts.insert(chance.randint(0, len(parts)), f'q{len(out)}')
        name = ''.join(parts).strip()
        # A disk of a Mac takes `Hero` and `hero` for one file.
        if name and not name.startswith('.'):
            folder = chance.choice(FOLDERS) + '/' if chance.random() < 2 / 3 else ''
            out.setdefault(name.casefold(), folder + name)
    return sorted(out.values())


def last(name):
    return name.split('/')[-1]


def compiled(*sources):
    """What swiftc or Clang says about these files, of which it writes nothing. The code may take in whatever the first ones declare."""
    target = [sdk('iphoneos'), '-target', 'arm64-apple-ios17.0']
    command = ['swiftc', '-typecheck', '-suppress-warnings', '-sdk', *target, *sources] if sources[-1].endswith('.swift') else ['clang', '-fsyntax-only', '-fobjc-arc', '-w', '-isysroot', *target, *(y for x in ('Foundation/Foundation.h', *sources[:-1]) for y in ('-include', x)), sources[-1]]
    return subprocess.run(['xcrun', *command], capture_output=True, text=True, errors='replace')


def symbols(folder):
    """What `actool` writes for the pictures of the catalog, for Swift and for Objective-C, and the two files. By the last part of each name: its symbol, when it has one, and the whole name as it
    stands between quotes there, where a sign that nobody sees is an escape."""
    # Beside the project, or littmann would read all names in there.
    out = folder + '-symbols'
    os.makedirs(out)
    r = subprocess.run(['xcrun', 'actool', '--compile', out, '--platform', 'iphoneos', '--minimum-deployment-target', '17.0', '--generate-swift-asset-symbols', out + '/all.swift', '--generate-objc-asset-symbols', out + '/s.h',
                        '--bundle-identifier', 'com.nimbus.case', os.path.join(folder, 'App', 'M.xcassets')], capture_output=True)
    if not os.path.exists(out + '/all.swift'):
        sys.exit(f'actool ended with {r.returncode}: {r.stdout.decode(errors="replace")[-600:]}')
    with open(out + '/all.swift', encoding='utf-8') as f:
        # Behind this, the same symbols come once more for each kind of image.
        lines = f.read().split('// MARK: - Color Symbol Extensions -')[0].split('\n')
    write(out, 's.swift', '\n'.join(lines))
    # Of a name like `07²`, Xcode makes a symbol that Swift does not take, so nobody can say it.
    refused = {int(n) for n in re.findall(r's\.swift:(\d+):\d+: error', compiled(out + '/s.swift').stderr)}
    lines = [x for i, x in enumerate(lines, 1) if i not in refused]
    write(out, 's.swift', '\n'.join(lines))
    swift, objc, inside = {}, {}, []
    for line in lines:
        # A folder that provides a namespace is an enum around its pictures: `.Icons.close`.
        begins, is_set = re.match(r'\s+enum (\S+) \{$', line), re.match(r'\s+static let (\S+) = DeveloperToolsSupport\.ImageResource\(name: "(.*)", bundle', line)
        if begins:
            inside.append(begins.group(1))
        elif inside and re.match(r'\s+\}$', line):
            inside.pop()
        elif is_set:
            name = re.sub(r'\\(?:u\{([0-9A-Fa-f]+)\}|(.))', lambda m: chr(int(m.group(1), 16)) if m.group(1) else m.group(2), is_set.group(2))
            swift[last(name)] = '.'.join([*inside, is_set.group(1)]), is_set.group(2)
    with open(out + '/s.h', 'rb') as f:
        for symbol, text in re.findall(rb'ACImageName(\S*) AC_SWIFT_PRIVATE = @"(.*)";', f.read()):
            name = re.sub(rb'\\(?:x([0-9A-Fa-f]{2})|(.))', lambda m: bytes([int(m.group(1), 16)]) if m.group(1) else m.group(2), text)
            objc[last(name.decode())] = symbol.decode(), text.decode()
    return swift, objc, out + '/s.swift', out + '/s.h'


def judge_symbols(own, chance, count, is_named):
    """Those pictures of which code says the symbol or the name, and littmann does not understand it. The catalog `is_named` when its own name is a part of all of them."""
    paths = made_names(chance, count)
    folder = os.path.join(own, 'names')
    project(folder, 'App/Use.swift', '', 'iOS', '')
    for path in paths:
        add_set(folder, path)
    for path in [*FOLDERS, '.'] if is_named else FOLDERS:
        write(folder, f'App/M.xcassets/{path}/Contents.json', '{"properties": {"provides-namespace": true}}')
    swift, objc, swift_file, header = symbols(folder)
    # Swift takes a symbol with and without the quotes that some of them need.
    quoted = lambda i, symbol: re.sub(r'`?([^.`]+)`?$', r'`\1`' if i % 5 == 0 else r'\1', symbol)
    in_swift, in_c = ('App/Use.swift', 'import SwiftUI\nfunc use() {\n%s\n}\n'), ('App/Use.m', '#import <UIKit/UIKit.h>\nvoid use(void) {\n%s\n}\n')
    wrong = []
    for (file, source), known, line in (
            (in_swift, swift, lambda i, symbol, text: f'    _ = Image(.{quoted(i, symbol)})'), (in_swift, swift, lambda i, symbol, text: f'    _ = UIImage(named: "{text}")'),
            (in_c, objc, lambda i, symbol, text: f'    [UIImage imageNamed:ACImageName{symbol}];'), (in_c, objc, lambda i, symbol, text: f'    [UIImage imageNamed:@"{text}"];')):
        used = [path for i, path in enumerate(paths) if last(path) in known and i % 2 == 0]
        said = [line(i, *known[last(path)]) for i, path in enumerate(used)]
        write(folder, file, source % '\n'.join(said))
        use = os.path.join(folder, file)
        r = compiled(swift_file if file.endswith('.swift') else header, use)
        if r.returncode:
            sys.exit(f'this script takes something for a symbol that is none: {re.findall(r".*error: .*", r.stderr)[:3]}')
        found = listed(folder)
        wrong += [f'{file[-5:]} says{code.rstrip(";").removeprefix("    _ =").removeprefix("   ")} for {path!r}, and littmann calls the picture unused' for path, code in zip(used, said) if last(path) in found]
        # A name that is like another one but for signs counts as used with that.
        rest = [path for path in paths if path not in used]
        if sum(last(path) in found for path in rest) < len(rest) * 3 / 4:
            sys.exit(f'only {sum(last(path) in found for path in rest)} of {len(rest)} pictures that nobody uses are listed, so this proves nothing')
        os.remove(use)
    print(f'{len(paths)} pictures, {sum("/" in path for path in paths)} of them in folders, {len(swift)} with a symbol for Swift and {len(objc)} with one for Objective-C: {len(wrong)} mistakes')
    return wrong


def functions(there):
    """The calls of the SDK that take a text and speak of a picture or a file, each with what it is called."""
    out = {}
    for root, _, files in os.walk(there):
        for name in files:
            path = os.path.join(root, name)
            if name.endswith('.h') and '.framework/' in path:
                with open(path, encoding='utf-8', errors='replace') as f:
                    text = f.read()
                for method in re.findall(r'^[-+]\s*\([^)]*\)\s*([^;{]*);', text, re.M):
                    for label, given in re.findall(r'(\w+):\s*\(\s*(?:nullable |_Nonnull |_Nullable |const )*NSString\s*\*\s*(?:_Nullable|_Nonnull)?\s*\)\s*(\w+)', method):
                        if THING.search(label) and not NO_NAME.search(label):
                            out[f'{label}:{given}'] = f'id use(NSString *name) {{ return [Thing {label}:name]; }}'
            elif re.match(r'arm64e?-apple-ios\.swiftinterface$', name):
                kind = ''
                with open(path, encoding='utf-8', errors='replace') as f:
                    for line in f:
                        # Since Xcode 27, a type of another module is `Foundation::URL`, and before that it was `Foundation.URL`.
                        line = line.replace('::', '.')
                        begins = re.search(r'\b(?:extension|struct|class|enum|protocol)\s+([\w.]+)', line)
                        if begins and '{' in line:
                            kind = begins.group(1).split('.')[-1]
                        said = re.search(r'\b(?:func\s+(\w+)|init)\S*?\((.*)', line)
                        if not said:
                            continue
                        # A `file` that is `#fileID` by itself is where the call stands.
                        for label, given in re.findall(r'(\w+)(?: (\w+))?: (?:Swift\.String|S)\b(?=[,)? ])(?! = #file)', said.group(2)):
                            asks = label if label != '_' else given
                            about = f'{said.group(1) or kind} {asks}'
                            # `URL(fileReferenceLiteralResourceName:)` makes an address of a name.
                            if THING.search(about) and not NO_NAME.search(about if said.group(1) else asks) and re.search('name|image|icon|resource|asset|file', f'{label} {given}', re.I):
                                call = said.group(1) or kind
                                out[f'{call}({label}:)'] = f'import SwiftUI\nfunc use(name: String) {{ _ = {call}({"" if label == "_" else label + ": "}name) }}\n'
    return out


def judge_functions(own):
    """Those functions beside which littmann calls everything certain."""
    calls = {k: v for k, v in functions(sdk('iphoneos') + '/').items() if k not in OTHERS}
    def certain(item):
        i, (_, code) = item
        folder = os.path.join(own, f'call{i}')
        project(folder, 'App/Use.m' if code.startswith('id ') else 'App/Use.swift', code, 'iOS', '')
        add_set(folder, 'picture')
        add_set(folder, 'words', 'dataset', b'{}', 'a.json')
        write(folder, 'App/film.mp4', 'film')
        found = listed(folder)
        if set(found) != {'picture', 'words', 'film'}:
            sys.exit(f'{code!r}: littmann lists {found}')
        return all(x == 'high' for x in found.values())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        wrong = [f'{name} is not known as a lookup' for (name, _), is_wrong in zip(calls.items(), pool.map(certain, enumerate(calls.items()))) if is_wrong]
    print(f'{len(calls)} functions of the SDK that take the name of a picture or a file: {len(wrong)} are not known')
    return wrong


def main():
    if {'-h', '--help'} & set(sys.argv):
        sys.exit(__doc__)
    count = int(sys.argv[sys.argv.index('--names') + 1]) if '--names' in sys.argv else 300
    seed = next((int(a) for i, a in enumerate(sys.argv) if i and a.isdigit() and sys.argv[i - 1] != '--names'), 1)
    with tempfile.TemporaryDirectory(prefix='pictures-') as own:
        wrong = judge_symbols(own, random.Random(seed), count, seed % 2 == 0) + judge_functions(own)
    for line in wrong:
        print(line)
    sys.exit(1 if wrong else 0)


if __name__ == '__main__':
    main()
