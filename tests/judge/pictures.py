#!/usr/bin/env python3
"""pictures.py [SEED] [--names N]

Asks Apple's tools two questions about the search for images and files, and compares their answers with those of littmann.

1. Which symbol stands for a picture? `actool` writes one for each of N names that chance has made from letters of many alphabets, digits, signs and emoji, for Swift and for Objective-C. An app
   that says such a symbol uses the picture, so littmann may not list it. One whose symbol nobody says has to be listed, or this proves nothing.
2. Which functions of iOS take the name of a picture or of a file as a text, or several of them in a list, and which of Core Foundation give a folder of the app? This reads the headers and
   interfaces of the SDK. Called with a variable, each function whose name speaks of such a thing can ask for anything, so nothing may be certain beside it. Those that take something else are in OTHERS,
   where somebody has looked at each of them.

The exit code is 1 when the two do not agree. With 300 names, as without --names, it takes about 15 seconds. It takes the program from $LITTMANN, or from build/littmann.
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
         '-', '_', ' ', '.', ',', '+', '&', '@', "'", '(', ')', '★', '→', '™', '€', '°', '–', '·', '・', '😀', '👩‍💻', '🇻🇳', '❤️', 'Image', 'Color', 'image']

# Functions of the SDK whose labels sound like it, and that take no name of a picture or a file of the app.
OTHERS = {
    # Of a file on the disk, whose path or type is known.
    'canExportFileExtension:extension', 'canImportFileExtension:extension', 'fileNameExtensionForType:typeName', 'filesOfType:fileUTType', 'forFileType:fileType', 'persistentStoreTypeForFileType:fileType',
    'textAttachmentViewProviderClassForFileType:fileType', 'typeWithFilenameExtension:filenameExtension', 'fileDesignator:fileDesignator', 'file:fileName', 'preferredFilename:fileName', 'preferredFilename:filename',
    'suggestedFilename:suggestedFilename', 'fileName:filename', 'filename:filename', 'forLocalizedResourcesOfType:ext', 'UTType(filenameExtension:)', 'newLibraryWithFile:filepath', 'unarchiveObjectWithFile:path',
    # What comes from elsewhere, or goes there.
    'resourceDidFailLoadingWithReason:reason', 'didFinishReceivingResourceWithName:resourceName', 'didStartReceivingResourceWithName:resourceName', 'creationRequestForAssetCollectionWithTitle:title', 'assetTitle:title',
    'addAssetsGroupAlbumWithName:name', 'localizedAssetPacksForLanguage:languageIdentifier', 'canResolveAssetNamed:name', 'resolveAssetNamed:name', 'suggestedResourceName:name',
    'withAlternateFilename:alternateFilename', 'withAlternateFilename:filename', 'fileExporter(defaultFilename:)', 'suggestedFileName(_:)', 'MMSPartContent(fileName:)', 'IntentFile(filename:)',
    # An icon of the app and pictures that a camera looks for, which are none of these resources, and files that a model learns from.
    'setAlternateIconName:alternateIconName', 'referenceImagesInGroupNamed:name', 'ImageAnchoringSource(name:)', 'read(_:)',
    # What a resource is called from now on.
    'TextureResource(withName:)', 'texture2DArray(named:)', 'texture3D(named:)', 'EnvironmentResource(withName:)', 'AudioFileResource(withName:)',
    # Something within a scene, a film, a model, a shader or an intent.
    'scene(_:)', 'makeScene(named:)', 'assetRef(named:)', 'AudioMixGroup(name:)', 'AudioGeneratorConfiguration(mixGroupName:)', 'PlayAudioAction(audioResourceName:)', 'textureLocation(named:)',
    'ImmersiveImageMask(name:)', 'ImmersiveCameraCalibration(environmentFilename:)', 'MLModelImageFeatureExtractor(inputName:)', 'MLModelImageFeatureExtractor(outputName:)',
    'imageForParameterNamed:parameterName', 'imageByApplyingFilter:filterName', 'addUnwrappedTextureCoordinatesForAttributeNamed:textureCoordinateAttributeName', 'addOrthTanBasisForTextureCoordinateAttributeNamed:textureCoordinateAttributeName',
    'addTangentBasisForTextureCoordinateAttributeNamed:textureCoordinateAttributeName', 'flipTextureCoordinatesInAttributeNamed:textureCoordinateAttributeName', 'textureCoordinateAttributeNamed:textureCoordinateAttributeName',
    # What a film knows about itself, titles for people, kinds of files, and where a call stands in the sources.
    'automaticallyLoadedAssetKeys:automaticallyLoadedAssetKeys', 'imageTitles:imageTitles', 'initForOpeningFilesWithContentTypes:allowedContentTypes', 'localizableTextProviderWithStringsFileTextKey:textKey',
    'SymbolicatedFrame(sourceFile:)', 'withValueNonisolatedNonsending(file:)', '_checkIllegalTaskLocalBindingWithinWithTaskGroup(file:)',
    # Folders in an app that hold programs, and one that no app for iOS has.
    'CFBundleCopyPrivateFrameworksURL()', 'CFBundleCopySharedFrameworksURL()', 'CFBundleCopyBuiltInPlugInsURL()', 'CFBundleCopySharedSupportURL()',
    # A color.
    'ColorResource(name:)',
}

THING = re.compile(r'image|icon|texture|picture|photo|atlas|sound|audio|movie|video|film|scene|particle|resource|asset|(?<!pro)file', re.I)
# What a parameter of a method can say in front of its type.
MARKS = r'(?:nullable |_Nonnull |_Nullable |const )*'
# A path, an identifier or an address is no name.
NO_NAME = re.compile(r'path|identifier|withid|url|contentsof|tofile|mappedfile|bundleid|format|system', re.I)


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
        report = json.load(f)
    if report['capabilities']['project_scan'] != 'ok':
        sys.exit(f'littmann misses a part of {folder}, so nothing is certain in it, and it proves nothing: {report["warnings"]}')
    return {os.path.splitext(os.path.basename(x['source_paths'][0]))[0]: x['confidence'] for x in report['findings'] if x['rule'] in ('unused_xcasset', 'unused_loose_resource')}


def made_names(chance, count):
    out = {}
    while len(out) < count:
        parts = [chance.choice(PARTS) for _ in range(chance.randint(1, 4))]
        # Something of its own, since Xcode makes no symbol when two names have the same.
        parts.insert(chance.randint(0, len(parts)), f'q{len(out)}')
        name = ''.join(parts).strip()
        # A disk of a Mac takes `Hero` and `hero` for one file.
        if name and not name.startswith('.'):
            out.setdefault(name.casefold(), name)
    return sorted(out.values())


def symbols(folder, names):
    """What `actool` calls each of `names`, for Swift and for Objective-C, when it has a name there."""
    # Beside the project, or littmann would read all names in there.
    out = folder + '-symbols'
    os.makedirs(out)
    r = subprocess.run(['xcrun', 'actool', '--compile', out, '--platform', 'iphoneos', '--minimum-deployment-target', '17.0', '--generate-swift-asset-symbols', out + '/s.swift', '--generate-objc-asset-symbols', out + '/s.h',
                        '--bundle-identifier', 'com.nimbus.case', os.path.join(folder, 'App', 'M.xcassets')], capture_output=True)
    if not os.path.exists(out + '/s.swift'):
        sys.exit(f'actool ended with {r.returncode}: {r.stdout.decode(errors="replace")[-600:]}')
    with open(out + '/s.swift', encoding='utf-8') as f:
        swift = re.findall(r'static let (\S+) = DeveloperToolsSupport\.ImageResource\(name: "(.*)", bundle', f.read())
    with open(out + '/s.h', 'rb') as f:
        objc = re.findall(rb'ACImageName(\S*) AC_SWIFT_PRIVATE = @"(.*)";', f.read())
    plain = {re.sub(r'\\u\{([0-9A-Fa-f]+)\}', lambda m: chr(int(m.group(1), 16)), name).replace('\\"', '"').replace('\\\\', '\\'): symbol.strip('`') for symbol, name in swift}
    old = {re.sub(rb'\\x([0-9A-Fa-f]{2})', lambda m: bytes([int(m.group(1), 16)]), name).replace(b'\\"', b'"').decode(errors='replace'): symbol.decode(errors='replace') for symbol, name in objc}
    return {n: plain[n] for n in names if n in plain}, {n: old[n] for n in names if n in old}


def judge_symbols(own, chance, count):
    """Those names whose symbol littmann does not understand."""
    names = made_names(chance, count)
    folder = os.path.join(own, 'names')
    project(folder, 'App/Use.swift', '', 'iOS', '')
    for name in names:
        add_set(folder, name)
    swift, objc = symbols(folder, names)
    wrong = []
    for said, path, line, words in ((swift, 'App/Use.swift', '    _ = Image(.{})', ('import SwiftUI\nfunc use() {\n', '\n}\n')), (objc, 'App/Use.m', '    [UIImage imageNamed:ACImageName{}];', ('#import <UIKit/UIKit.h>\nvoid use(void) {\n', '\n}\n'))):
        used = [n for i, n in enumerate(names) if n in said and i % 2 == 0]
        # Swift takes a name with and without these quotes.
        write(folder, path, words[0] + '\n'.join(line.format(f'`{said[n]}`' if path.endswith('.swift') and i % 5 == 0 else said[n]) for i, n in enumerate(used)) + words[1])
        found = listed(folder)
        wrong += [f'{path[-5:]} says {said[n]} for {n!r}, and littmann calls the picture unused' for n in used if n in found]
        # A name that is like another one but for signs counts as used with that.
        rest = [n for n in names if n not in used]
        if sum(n in found for n in rest) < len(rest) * 3 / 4:
            sys.exit(f'only {sum(n in found for n in rest)} of {len(rest)} pictures that nobody uses are listed, so this proves nothing')
        os.remove(os.path.join(folder, path))
    print(f'{len(names)} names, {len(swift)} with a symbol for Swift and {len(objc)} with one for Objective-C: {len(wrong)} mistakes')
    return wrong


def functions(there):
    """The calls of the SDK that take a text and speak of a picture or a file, each with code for one that littmann finds whole: it misses a type that is nowhere, and is certain of nothing then."""
    out, modules, interfaces = {}, set(), []
    for root, _, files in os.walk(there):
        module = os.path.basename(root).removesuffix('.swiftmodule') if root.endswith('.swiftmodule') else ''
        modules.add(module)
        for name in files:
            path = os.path.join(root, name)
            if re.match(r'arm64e?-apple-ios\.swiftinterface$', name):
                interfaces.append((module, path))
            if not name.endswith('.h') or '.framework/' not in path:
                continue
            with open(path, encoding='utf-8', errors='replace') as f:
                text = f.read()
            for method in re.findall(r'^[-+]\s*\([^)]*\)\s*([^;{]*);', text, re.M):
                for label, several, given in re.findall(rf'(\w+):\s*\(\s*{MARKS}(NSArray\s*<\s*)?NSString\s*\*\s*>?\s*\*?\s*(?:_Nullable|_Nonnull)?\s*\)\s*(\w+)', method):
                    if THING.search(label) and not NO_NAME.search(label):
                        out[f'{label}:{given}'] = f'id use(id thing, {"NSArray" if several else "NSString"} *name) {{ return [thing {label}:name]; }}'
            # Core Foundation and Core Text. In an app for iOS, any file lies beside its program.
            for call, takes in re.findall(r'\b(?:CF|CT)_EXPORT\s+[\w\s*]*?\b(C[FT]\w+)\s*\(([^;{}]*)\)[^;{}()]*;', text):
                for given in re.findall(r'\b(?:CFStringRef|CFArrayRef)\s+(?:_Nullable\s+|_Nonnull\s+)?(\w+Names?)\b', takes):
                    if THING.search(given.replace('executable', 'file')) and not NO_NAME.search(given):
                        places = ['name' if re.search(rf'\b{given}$', x.strip()) else 'NULL' for x in takes.split(',')]
                        out[f'{call}({given})'] = f'void use(CFTypeRef name) {{ {call}({", ".join(places)}); }}'
            for call in re.findall(r'\bCFURLRef\s+(CFBundleCopy\w+URL)\(CFBundleRef bundle\)', text):
                out[f'{call}()'] = f'void use(void) {{ enter({call}(CFBundleGetMainBundle())); }}'
    for module, path in interfaces:
        # The types around a line, by how far it is indented.
        around = []
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                # Since Xcode 27, a type of another module is `Foundation::URL`, and before that it was `Foundation.URL`.
                line = line.replace('::', '.')
                level = (len(line) - len(line.lstrip())) // 2
                begins = re.search(r'\b(?:extension|struct|class|enum|protocol|actor)\s+([\w.]+)', line)
                if begins and '{' in line:
                    around = around[:level] + ['.'.join(x for x in begins.group(1).split('.') if x not in modules)]
                said = re.search(r'\b(?:func\s+(\w+)|init)\S*?\((.*)', line)
                if not said:
                    continue
                kind = '.'.join(around[:level])
                call = said.group(1) or kind.split('.')[-1]
                # A `file` that is `#fileID` by itself is where the call stands.
                for label, given in re.findall(r'(\w+)(?: (\w+))?: (?:Swift\.String|S)\b(?=[,)? ])(?! = #file)', said.group(2)):
                    asks = label if label != '_' else given
                    # `URL(fileReferenceLiteralResourceName:)` makes an address of a name.
                    if THING.search(f'{call} {asks}') and not NO_NAME.search(f'{call} {asks}' if said.group(1) else asks) and re.search('name|image|icon|resource|asset|file', f'{label} {given}', re.I):
                        thing, maker = (f'thing: {kind}, ', f'thing.{call}') if said.group(1) and kind else ('', said.group(1) or kind)
                        out[f'{call}({label}:)'] = f'import {module}\nfunc use({thing}name: String) {{ _ = {maker}({"" if label == "_" else label + ": "}name) }}\n'
    return out


def judge_functions(own):
    """Those functions beside which littmann calls everything certain."""
    calls = {k: v for k, v in functions(sdk('iphoneos') + '/').items() if k not in OTHERS}
    def certain(item):
        i, (_, code) = item
        folder = os.path.join(own, f'call{i}')
        project(folder, 'App/Use.swift' if code.startswith('import ') else 'App/Use.m', code, 'iOS', '')
        add_set(folder, 'picture')
        add_set(folder, 'words', 'dataset', b'{}', 'a.json')
        write(folder, 'App/film.mp4', 'film')
        found = listed(folder)
        if set(found) != {'picture', 'words', 'film'}:
            sys.exit(f'{code!r}: littmann lists {found}')
        return all(x == 'high' for x in found.values())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        wrong = [f'{name} is not known as a lookup' for (name, _), is_wrong in zip(calls.items(), pool.map(certain, enumerate(calls.items()))) if is_wrong]
    print(f'{len(calls)} functions of the SDK that take the name of a picture or a file, or give the folder of the app: {len(wrong)} are not known')
    return wrong


def main():
    if {'-h', '--help'} & set(sys.argv):
        sys.exit(__doc__)
    count = int(sys.argv[sys.argv.index('--names') + 1]) if '--names' in sys.argv else 300
    seed = next((int(a) for i, a in enumerate(sys.argv) if i and a.isdigit() and sys.argv[i - 1] != '--names'), 1)
    with tempfile.TemporaryDirectory(prefix='pictures-') as own:
        wrong = judge_symbols(own, random.Random(seed), count) + judge_functions(own)
    for line in wrong:
        print(line)
    sys.exit(1 if wrong else 0)


if __name__ == '__main__':
    main()
