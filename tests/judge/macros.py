#!/usr/bin/env python3
"""macros.py [--all]

Compares what the finder of dead code makes of a macro of the project with what swiftc does. Such a macro can write any name, so nothing that
its code can use is ever certain. This builds macros of every kind with the SwiftSyntax that Xcode has, which all use a function whose name they put
together, and asks three things:

- where a macro can stand, and how it can be said: above a getter, as `#Kit::log`, between backticks,
- what it can use of other modules: what its file imports or gets handed on, and whatever is in a type,
- for whom it is written when it is a default argument: for whoever calls that, in their file.

swiftc compiles each piece of code with that function and without it. When only the first one builds, the macro uses it, and littmann must not call it
certain. And code that builds has nothing missing. The exit code is 1 when one of these is wrong. What littmann holds back although nobody there can use it is
no mistake, and only costs something. It is counted, and listed with --all.

It takes the program from $LITTMANN, or from build/littmann, and needs about a minute.
"""
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann')
LANES = 4

# Each writes a call of `consoleWarn()`, which no search finds in here.
WRITTEN = '''import SwiftSyntax
import SwiftSyntaxMacros

func sink() -> String { var name = "console"; name += "Warn"; return name + "()" }

public struct Log: ExpressionMacro {
    public static func expansion(of node: some FreestandingMacroExpansionSyntax, in context: some MacroExpansionContext) throws -> ExprSyntax { "\\(raw: sink())" }
}
public struct Made: DeclarationMacro {
    public static func expansion(of node: some FreestandingMacroExpansionSyntax, in context: some MacroExpansionContext) throws -> [DeclSyntax] { ["func made9() { \\(raw: sink()) }"] }
}
public struct Traced: BodyMacro {
    public static func expansion(of node: AttributeSyntax, providingBodyFor d: some DeclSyntaxProtocol & WithOptionalCodeBlockSyntax, in context: some MacroExpansionContext) throws -> [CodeBlockItemSyntax] { ["\\(raw: sink())"] + (d.body?.statements.map { $0 } ?? []) }
}
public struct Beside: PeerMacro {
    public static func expansion(of node: AttributeSyntax, providingPeersOf d: some DeclSyntaxProtocol, in context: some MacroExpansionContext) throws -> [DeclSyntax] { ["func beside9() { \\(raw: sink()) }"] }
}
public struct Inside: MemberMacro {
    public static func expansion(of node: AttributeSyntax, providingMembersOf d: some DeclGroupSyntax, conformingTo p: [TypeSyntax], in context: some MacroExpansionContext) throws -> [DeclSyntax] { ["func inside9() { \\(raw: sink()) }"] }
}
public struct Read: AccessorMacro {
    public static func expansion(of node: AttributeSyntax, providingAccessorsOf d: some DeclSyntaxProtocol, in context: some MacroExpansionContext) throws -> [AccessorDeclSyntax] { ["get { \\(raw: sink()); return 3 }"] }
}
public struct Extended: ExtensionMacro {
    public static func expansion(of node: AttributeSyntax, attachedTo d: some DeclGroupSyntax, providingExtensionsOf t: some TypeSyntaxProtocol, conformingTo p: [TypeSyntax], in context: some MacroExpansionContext) throws -> [ExtensionDeclSyntax] { [try ExtensionDeclSyntax("extension \\(t.trimmed) { func extended9() { \\(raw: sink()) } }")] }
}
'''


def declared(name, role, kind, more='()'):
    return f'{role} public macro {name}{more} = #externalMacro(module: "KitMacros", type: "{kind}")\n'


KIT = ''.join((
    declared('log', '@freestanding(expression)', 'Log', '(_ a: String = "")'), declared('logOf', '@freestanding(expression)', 'Log', '<T>(_ a: T.Type = T.self)'), declared('made', '@freestanding(declaration, names: named(made9))', 'Made'),
    declared('Traced', '@attached(body)', 'Traced', '(_ a: String = "")'), declared('Beside', '@attached(peer, names: named(beside9))', 'Beside'), declared('Inside', '@attached(member, names: named(inside9))', 'Inside'), declared('Read', '@attached(accessor)', 'Read'),
    declared('Extended', '@attached(extension, names: named(extended9))', 'Extended')))

ACCESSORS = ['get { 3 }', 'mutating get { 3 }', 'get async throws { 3 }', '_read { yield b }', 'borrow { b }', 'unsafeAddress { fatalError() }']
SETTERS = ['set { }', 'nonmutating set { }', 'set(value) { }', '_modify { yield &b }']
# What a macro can stand above, or as, and how it can be said. swiftc says which of these it takes.
PLACES = [
    *(f'struct Row {{ var b = 1; var a: Int {{ @Traced {x} }} }}' for x in ACCESSORS), *(f'struct Row {{ var b = 1; var a: Int {{ get {{ 1 }} @Traced {x} }} }}' for x in SETTERS), *(f'struct Row {{ var a = 1 {{ @Traced {x} {{ }} }} }}' for x in ('willSet', 'didSet')),
    'struct Row { subscript(a: Int) -> Int { @Traced get { 3 } } }', 'var a: Int { @Traced get { 3 } }', 'struct Row { var b: Int; var a: Int { @Traced @storageRestrictions(initializes: b) init(v) { b = v } get { 3 } } }', 'let a = { @Traced in 3 }',
    *(f'final class Row {{ @{x} {y} }}' for x in ('Traced', 'Beside') for y in ('init() {}', 'deinit {}', 'nonisolated deinit {}', 'func a() {}', 'var a: Int { 1 }', 'let a = 1', 'subscript(a: Int) -> Int { 1 }', 'typealias A = Int', 'struct A {}')),
    *(f'@Beside {x}' for x in ('func a() {}', 'let a = 1', 'import Foundation', 'extension Int {}', 'infix operator +++', 'precedencegroup Low {}', '@freestanding(expression) macro m() = #externalMacro(module: "KitMacros", type: "Log")')), 'enum Row { @Beside case a, b }', 'protocol P { @Beside associatedtype A }',
    'struct Row { func a(@Beside b: Int) {} }', 'struct Row { var a: @Beside Int = 3 }', 'enum Row { case a(@Beside Int) }', 'func b() { @Traced func a() {}\n a() }', 'func b() { var a: Int { @Traced get { 3 } }\n print(a) }',
    *(f'@Inside {x} Row {{}}' for x in ('struct', 'final class', 'actor')), '@Extended struct Row {}', 'struct Row { @Read var a: Int }', '#if true\n@Traced\n#endif\nfunc b() {}', '@Traced @Kit::Beside func b() {}', '@propertyWrapper struct W<A, B> { var wrappedValue: Int }\nstruct Row { @Beside @W<Int, (Int) -> Void> var a = 1 }',
    *(f'{x} func b() {{}}' for x in ('@Traced', '@`Traced`', '@Kit.Traced', '@Kit::Traced', '@`Kit`.`Traced`', '@Kit :: Traced', '@Kit . Traced', '@Kit\n.Traced', '@ Traced', '@\nTraced', '@/* a */Traced', '@Traced ("a")')),
    *(f'func b() {{ {x} }}' for x in ('#log("a")', '#log', '#`log`("a")', '#Kit::log("a")', '#`Kit`::`log`("a")', '#Kit :: log("a")', '#Kit\n ::log("a")', '#Kit.log("a")', '# log("a")', '#logOf<Int>()', '#log ("a")', 'print("\\(#log("a"))")', 'print(#"\\#(#log("a"))"#)', 'print("\\("\\(#log("a"))")")', 'let _ = #logOf<Int>.self', 'if true { #Kit::log("a") }', 'let c = 1 == 1 ? #Kit::log("a") : ()', '[1].forEach { _ in #log("a") }', '#made()')),
    'func b() { print(' + '"\\(' * 7 + '#log("a")' + ')"' * 7 + ') }', '#made()', 'struct Row { #made() }', 'struct Row { #Kit::made() }', '@MainActor #made()', 'let a: Void = #log("a")', '@available(iOS 17, *) @Traced("\\(#log("a"))") func b() {}',
    *(f'@freestanding(expression) {x}(_ a: String) = #externalMacro(module: "KitMacros", type: "Log")\nfunc b() {{ #{y}("a") }}' for x, y in (('macro\nlog9', 'log9'), ('macro\tlog9', 'log9'), ('macro `log9`', 'log9'), ('macro/* a */log9', 'log9'), ('macro `log it`', '`log it`'))),
]

# What is in the module `Deep`, by its name in the scan, and how somebody uses it who has `shelf` and `keep` from the module `Middle`.
DEEP = '''public struct Shelf { public init() {}
 public func opened() {}
 public static func made() -> Shelf { Shelf() }
 func inside() {} }
public func shown() {}
public struct Label9 { public init() {} }
extension String { public func shouted() {}
 public enum Kind9 {} }
package func packed() {}
func inner() {}
private func hidden() {}
'''
USES = {'Shelf.opened()': 'shelf.opened()', 'Shelf.made()': 'keep(.made())', 'Shelf.inside()': 'shelf.inside()', 'shown()': 'shown()', 'Label9': 'print(Label9())', 'String.shouted()': '"a".shouted()', 'String.Kind9': 'print(String.Kind9.self)', 'packed()': 'packed()', 'inner()': 'inner()', 'hidden()': 'hidden()'}
MODULES = [('Deep', DEEP), ('Middle', 'import Deep\npublic let shelf = Shelf()\npublic func keep(_ a: Shelf) {}\n'), ('Handed', '@_exported import Deep\n'), ('Top', '// Generated by a tool. DO NOT EDIT\n@_exported import Handed\n')]
# What the file with the macro imports, and what another one of its module does.
SIGHTS = [('import Middle', ''), ('import Middle\nimport Deep', ''), ('import Middle', 'import Deep'), ('import Middle', '@_exported import Deep'), ('import Middle\nimport Handed', ''), ('import Middle\nimport Top', ''), ('import Middle\n@testable import Deep', ''), ('import Middle\n@testable import Handed', ''), ('import Foundation', 'import Middle')]

# What the module `Offer` has, and how the app calls that.
OFFERS = [
    ('public func track(_ a: Void = #log("a")) {}', 'func a() { track() }'), ('public struct S { public init(_ a: Void = #Kit::log("a")) {} }', 'func a() { print(S()) }'), ('public struct S { public init() {}\n public subscript(a: Int, b: Void = #log("a")) -> Int { 1 } }', 'func a() { print(S()[1]) }'),
    ('public enum S { case a(Int, Void = #log("a")) }', 'func a() { print(S.a(1)) }'), ('public struct S { public init() {}\n public func callAsFunction(_ a: Void = #log("a")) {} }', 'func a() { S()() }'),
    ('@propertyWrapper public struct S { public var wrappedValue: Int\n public init(wrappedValue: Int, _ a: Void = #log("a")) { self.wrappedValue = wrappedValue } }', 'struct T { @S var a = 1 }'),
    ('@resultBuilder public enum S { public static func buildBlock(_ a: Int...) -> Int { 1 }\n public static func buildExpression(_ a: Int, _ b: Void = #log("a")) -> Int { a } }', '@S func a() -> Int { 1 }'),
    ('extension String.StringInterpolation { public mutating func appendInterpolation(shout a: String, _ b: Void = #log("a")) {} }', 'func a() { print("\\(shout: "x")") }'), ('public func track(_ a: String) {}', 'func a() { track("a") }'),
]


def said(*command, cwd=None):
    r = subprocess.run(command, capture_output=True, text=True, errors='replace', cwd=cwd)
    return r.returncode == 0, r.stdout + r.stderr


def wanted(*command, cwd=None):
    ok, text = said(*command, cwd=cwd)
    if not ok:
        sys.exit(f'{" ".join(command[:4])} ... fails: {text[-2000:]}')
    return text.strip()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


class Swift:
    """The compiler, with the macros and the modules in `folder`."""

    def __init__(self, folder):
        self.folder = folder
        tools = os.path.join(os.path.dirname(os.path.dirname(wanted('xcrun', '--find', 'swiftc'))), 'lib', 'swift', 'host')
        self.flags = ['-sdk', wanted('xcrun', '--sdk', 'iphoneos', '--show-sdk-path'), '-target', 'arm64-apple-ios17.0', '-swift-version', '5', '-parse-as-library', '-module-cache-path', os.path.join(folder, 'cache'), '-I', folder]
        write(os.path.join(folder, 'Written.swift'), WRITTEN)
        wanted('xcrun', 'swiftc', '-emit-library', '-o', 'libKitMacros.dylib', '-module-name', 'KitMacros', '-parse-as-library', '-I', tools, '-L', tools, '-Xlinker', '-rpath', '-Xlinker', tools, '-sdk', wanted('xcrun', '--sdk', 'macosx', '--show-sdk-path'), 'Written.swift', cwd=folder)
        self.flags += ['-load-plugin-library', os.path.join(folder, 'libKitMacros.dylib')]
        self.module('Kit', KIT)

    def module(self, name, source):
        """Compiles a module that the others can import."""
        write(os.path.join(self.folder, name + '.swift'), source)
        wanted('xcrun', 'swiftc', *self.flags, '-package-name', 'kit', '-enable-testing', '-module-name', name, '-emit-module', '-emit-module-path', os.path.join(self.folder, name + '.swiftmodule'), os.path.join(self.folder, name + '.swift'))

    def takes(self, place, *sources):
        """Whether a module of these sources builds."""
        paths = [os.path.join(self.folder, 'asked', place, f'{i}.swift') for i in range(len(sources))]
        for path, text in zip(paths, sources):
            write(path, text)
        return said('xcrun', 'swiftc', '-typecheck', *self.flags, '-package-name', 'kit', '-module-name', 'Case', *paths)[0]


def project(folder, app, modules=()):
    """An app with everything in the folder `App`, and with the package `Kit`, whose modules are the one with the macros and `modules`: a name, and its files."""
    shutil.rmtree(folder, ignore_errors=True)
    for path, text in app.items():
        write(os.path.join(folder, 'App', path), text)
    names = ['Kit', *(name for name, _ in modules)]
    targets = ['.macro(name: "KitMacros")', '.target(name: "Kit", dependencies: ["KitMacros"])'] + [f'.target(name: "{name}", dependencies: [{", ".join(chr(34) + x + chr(34) for x in names[:i])}])' for i, name in enumerate(names) if i]
    listed = ', '.join(f'"{x}"' for x in names)
    write(os.path.join(folder, 'Kit', 'Package.swift'), f'// swift-tools-version:5.9\nimport PackageDescription\nimport CompilerPluginSupport\nlet package = Package(name: "Kit", products: [.library(name: "Kit", targets: [{listed}])], targets: [{", ".join(targets)}])\n')
    write(os.path.join(folder, 'Kit', 'Sources', 'KitMacros', 'Written.swift'), WRITTEN)
    write(os.path.join(folder, 'Kit', 'Sources', 'Kit', 'Kit.swift'), KIT)
    for name, files in modules:
        for i, text in enumerate(files):
            write(os.path.join(folder, 'Kit', 'Sources', name, f'{name}{i or ""}.swift'), text)
    objects = {
        'P': '{isa = PBXProject; buildConfigurationList = L; mainGroup = G; packageReferences = (K); targets = (T);}', 'G': '{isa = PBXGroup; children = (F); sourceTree = "<group>";}', 'F': '{isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>";}',
        'K': '{isa = XCLocalSwiftPackageReference; relativePath = Kit;}', 'D': '{isa = XCSwiftPackageProductDependency; productName = Kit;}', 'R': '{isa = PBXFileReference; path = Case.app; sourceTree = BUILT_PRODUCTS_DIR; explicitFileType = wrapper.application;}',
        'L': '{isa = XCConfigurationList; buildConfigurations = (C); defaultConfigurationName = Release;}', 'C': '{isa = XCBuildConfiguration; name = Release; buildSettings = {SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0; SWIFT_VERSION = 5.0;};}',
        'T': '{isa = PBXNativeTarget; name = Case; productType = "com.apple.product-type.application"; buildConfigurationList = L; buildPhases = (); dependencies = (); fileSystemSynchronizedGroups = (F); packageProductDependencies = (D); productReference = R;}',
    }
    write(os.path.join(folder, 'Case.xcodeproj', 'project.pbxproj'), '// !$*UTF8*$!\n{archiveVersion = 1; classes = {}; objectVersion = 77; objects = {\n' + '\n'.join(f'{k} = {v};' for k, v in objects.items()) + '\n}; rootObject = P;}\n')
    return folder


def certain(folder):
    """The names of what littmann calls certain in the project, and whether that has all that it needs."""
    r = subprocess.run([LITTMANN, 'dead-code', folder, '--quiet', '--limit', '200'], capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'littmann ended with {r.returncode}: {r.stderr[:400]}')
    report = json.loads(r.stdout)
    return {x['name'] for x in report['rows'] if x['confidence'] == 'high'}, report['complete']


START = 'import SwiftUI\n%s@main struct CaseApp: App { init() { %s }\n var body: some Scene { WindowGroup { Text(verbatim: "a") } } }\n'
WARN = 'func consoleWarn() {}\n'


def judge_places(swift, folder, i):
    """One of [[PLACES]]: what is wrong about it, what is held back for nothing, and whether swiftc takes it."""
    source = 'import Kit\n' + PLACES[i] + '\n'
    if not swift.takes(f'place{i}', source, WARN):
        return [], [], False
    sure, whole = certain(project(os.path.join(folder, f'place{i}'), {'App.swift': START % ('', ''), 'Place.swift': source, 'Warn.swift': WARN}))
    uses = not swift.takes(f'place{i}', source)
    return ([f'consoleWarn() is certain, and this uses it: {PLACES[i]}'] if uses and 'consoleWarn()' in sure else []) + ([] if whole else [f'something is called missing: {PLACES[i]}']), [] if uses or 'consoleWarn()' in sure else [PLACES[i]], True


def judge_sights(swift, folder, i):
    """One of [[SIGHTS]], for all that is in `Deep`."""
    mine, others = SIGHTS[i]
    shop = [f'import Kit\n{mine}\npublic func work() {{ #log("a") }}\n', others + '\n']
    sure, whole = certain(project(os.path.join(folder, f'sight{i}'), {'App.swift': START % ('import Shop\nimport Middle\n', 'work(); keep(shelf)')}, [*((name, [text]) for name, text in MODULES), ('Shop', shop)]))
    wrong, more = [] if whole else [f'something is called missing: {mine} | {others}'], []
    for k, (name, use) in enumerate(USES.items()):
        sees = swift.takes(f'sight{i}-{k}', f'{mine}\nfunc a() {{ {use} }}\n', others + '\n')
        if sees and name in sure:
            wrong.append(f'{name} is certain, and a macro can use it with {mine!r}, and {others!r} beside it')
        elif not sees and name not in sure:
            more.append(f'{name} with {mine!r}, and {others!r} beside it')
    return wrong, more, True


def judge_offers(swift, folder, i):
    """One of [[OFFERS]], as a module of its own."""
    offer, call = OFFERS[i]
    name = f'Offer{i}'
    swift.module(name, f'import Kit\n{offer}\n')
    source = f'import Kit\nimport {name}\n{call}\n'
    if not swift.takes(f'offer{i}', source, WARN):
        sys.exit(f'swiftc does not take {call} with {offer}')
    uses = not swift.takes(f'offer{i}', source)
    sure, whole = certain(project(os.path.join(folder, f'offer{i}'), {'App.swift': START % ('', ''), 'Call.swift': source, 'Warn.swift': WARN}, [(name, [f'import Kit\n{offer}\n'])]))
    return ([f'consoleWarn() is certain, and {call} uses it with {offer}'] if uses and 'consoleWarn()' in sure else []) + ([] if whole else [f'something is called missing: {offer}']), [] if uses or 'consoleWarn()' in sure else [offer], True


def main():
    if [a for a in sys.argv[1:] if a != '--all']:
        sys.exit(__doc__)
    failed = False
    with tempfile.TemporaryDirectory(prefix='macros-') as folder:
        swift = Swift(os.path.join(folder, 'swift'))
        for name, text in MODULES:
            swift.module(name, text)
        for title, judge, some in (('places and forms of a macro', judge_places, PLACES), ('files with a macro, for each thing in another module', judge_sights, SIGHTS), ('default arguments', judge_offers, OFFERS)):
            with concurrent.futures.ThreadPoolExecutor(LANES) as pool:
                found = list(pool.map(lambda i: judge(swift, folder, i), range(len(some))))
            wrong, more = [x for f in found for x in f[0]], [x for f in found for x in f[1]]
            print(f'{len(some)} {title}, of which swiftc takes {sum(f[2] for f in found)}: {len(wrong)} mistakes, and {len(more)} times something is held back that nobody there can use')
            for x in wrong + (['only a cost: ' + x for x in more] if '--all' in sys.argv else []):
                print('  ' + x.replace('\n', ' / ')[:220])
            failed = failed or bool(wrong)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
