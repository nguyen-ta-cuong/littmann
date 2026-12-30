#!/usr/bin/env python3
"""swift_header.py [--all] [--only WORD]

Compares what `core/dead/swift_header.blood` says about the header that Xcode writes for Swift code (`Case-Swift.h`) with what the compilers make of it.
Because of a single declaration in there, it imports the whole bridging header or a module, and a source of Objective-C that takes it in has all of that as well. So
something that nobody uses can be why another source compiles.

This puts every form of dead Swift beside a source of Objective-C that says a class, an enum, a color or a method of a category, sends something to an `id`, or gets a class from
Swift that the header only announces, beside other Swift that stays, and beside prefix headers of its own target, of another one and of nobody. swiftc writes the header with the
dead code and without it, and clang compiles the source with both, in a Debug build as well when something stands behind an `#if`. When it only builds with the first one, littmann has to say so
of the entry, and must not take it out. The exit code is 1 when it does. What it holds back although all builds without it is no mistake, and only costs a look. It is
counted, and listed with --all. With --only, it takes only the cases with that word in their names, such as `chain`, `members`, `pch` or `debug`.

It takes the program from $LITTMANN, or from build/littmann, and needs ten minutes.
"""
import concurrent.futures
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
LITTMANN = os.environ.get('LITTMANN') or os.path.join(ROOT, 'build', 'littmann')
LANES = 4
TARGET = 'arm64-apple-ios17.0'

# What the project has in Objective-C. `KIT` is what one of its headers imports: Foundation, or UIKit, which the source gets then anyway.
HEADERS = {
    'LGBase.h': '#import <KIT/KIT.h>\n@protocol LGAsk <NSObject>\n@optional\n- (void)asked;\n@end\n@interface LGBase : NSObject\n- (void)stay;\n@end\n@interface LGList<T> : NSObject\n@end\n',
    'LGKind.h': '#import <Foundation/Foundation.h>\ntypedef NS_ENUM(NSInteger, LGKind) { LGKindOne, LGKindTwo };\ntypedef struct { NSInteger a; } LGPair;\ntypedef void (^LGDone)(NSInteger a);\n',
    'LGRow.h': '#import "LGKind.h"\n@interface LGRow : NSObject\n- (void)stay;\n@end\n@interface NSObject (LGMore)\n- (void)lg_shake;\n@end\n',
    'LGPrice.h': '#import <Foundation/Foundation.h>\n@interface LGPrice : NSObject\n- (NSInteger)price;\n- (NSInteger)length;\n- (NSInteger)cost;\n- (NSInteger)taxOf:(NSInteger)a and:(NSInteger)b;\n@end\n@protocol LGRated <NSObject>\n- (NSInteger)rate;\n@end\n@interface NSString (LGText)\n@property (nonatomic, readonly) NSInteger width;\n- (NSString *)trimmed;\n- (NSInteger)cost;\n@end\n@interface NSObject (LGMark)\n@property (nonatomic) NSInteger mark;\n@end\n',
    'Bridging.h': '#import "LGBase.h"\n#import "LGRow.h"\n#import "LGPrice.h"\n#import "LGMain.h"\n',
    'LGMain.h': '#import <Foundation/Foundation.h>\n@interface LGMain : NSObject\n- (void)start;\n- (NSInteger)cost;\n@end\n#define LGTrim(x) [x trimmed]\n#define LGFirstRow [LGRow new]\n',
}
SOURCES = {
    'LGBase.m': '#import "LGBase.h"\n@implementation LGBase\n- (void)stay {}\n@end\n@implementation LGList\n@end\n',
    'LGRow.m': '#import "LGRow.h"\n@implementation LGRow\n- (void)stay {}\n@end\n@implementation NSObject (LGMore)\n- (void)lg_shake {}\n@end\n',
    'LGPrice.m': '#import "LGPrice.h"\n@implementation LGPrice\n- (NSInteger)price { return 1; }\n- (NSInteger)length { return 1; }\n- (NSInteger)cost { return 1; }\n- (NSInteger)taxOf:(NSInteger)a and:(NSInteger)b { return 1; }\n- (NSInteger)rate { return 1; }\n@end\n@implementation NSString (LGText)\n- (NSInteger)width { return 1; }\n- (NSString *)trimmed { return self; }\n- (NSInteger)cost { return 1; }\n@end\n@implementation NSObject (LGMark)\n- (NSInteger)mark { return 1; }\n- (void)setMark:(NSInteger)a {}\n@end\n',
    'LGStart.m': '#import "LGBase.h"\n#import "LGRow.h"\n#import "LGPrice.h"\n@interface LGStart : NSObject\n@end\n@implementation LGStart\n+ (void)load { [[LGRow new] stay]; [[LGBase new] stay]; [[LGRow new] lg_shake]; LGPair p = {1}; NSLog(@"%ld", (long)(p.a + LGKindTwo)); LGDone d = nil; NSLog(@"%@ %@", d, [LGList new]); id<LGAsk> a = nil; [a asked]; LGPrice *c = [LGPrice new]; id<LGRated> r = nil; NSLog(@"%ld %@", (long)(c.price + c.length + c.cost + [c taxOf:1 and:2] + r.rate + @"a".width + @"a".cost), @"a".trimmed); c.mark = c.mark; }\n@end\n',
}

# What Swift has beside what goes.
APP = 'import SwiftUI\n@main struct CaseApp: App {\n    init() { LGMain().start(); keepAll() }\n    var body: some Scene { WindowGroup { Text(verbatim: "Case") } }\n}\n'
COUNTER = 'import UIKit\nclass Counter: NSObject { @objc func countUp() {} }\n@objcMembers class Shown: NSObject { func shownUp() {} }\n'


# What nobody uses, each in a file of its own.
GONE = {
    'class_base': 'class Old: LGBase {}', 'class_final': 'final class Old: LGBase {}', 'class_ask': 'class Old: NSObject, LGAsk {}', 'class_view': 'class Old: UIView {}', 'class_map': 'class Old: MKMapView {}',
    'private': 'private class Old: LGBase {}', 'nested': 'struct Around { class Old: LGBase {} ; var a = 1 }', 'nested_view': 'enum Around { class Old: UIView {} ; static var a = 1 }', 'generic': 'class Old<T>: LGBase { var t: T? }', 'of_list': 'class Old: LGList<NSString> {}',
    'ext_base': 'extension LGBase {\n    @objc func oldThing() {}\n}', 'ext_view': 'extension UIView {\n    @objc func oldThing() {}\n}', 'ext_objc': '@objc extension LGBase {\n    func oldThing() {}\n}', 'ext_plain': 'extension LGBase {\n    func oldThing() {}\n}',
    'arg_kind': 'extension Counter {\n    @objc func oldThing(_ a: LGKind) {}\n}', 'arg_done': 'extension Counter {\n    @objc func oldThing(_ a: @escaping LGDone) {}\n}', 'arg_pair': 'extension Counter {\n    @objc func oldThing(_ a: LGPair) {}\n}', 'arg_row': 'extension Counter {\n    @objc func oldThing(_ a: LGRow) {}\n}',
    'arg_ask': 'extension Counter {\n    @objc func oldThing(_ a: LGAsk) {}\n}', 'arg_color': 'extension Counter {\n    @objc func oldThing(_ a: UIColor) {}\n}', 'arg_align': 'extension Counter {\n    @objc func oldThing(_ a: NSTextAlignment) {}\n}', 'arg_mode': 'extension Counter {\n    @objc func oldThing(_ a: UIView.ContentMode) {}\n}',
    'arg_list': 'extension Counter {\n    @objc func oldThing(_ a: LGList<NSString>) {}\n}', 'arg_rows': 'extension Counter {\n    @objc func oldThing(_ a: [LGRow]) {}\n}', 'arg_plain': 'extension Counter {\n    func oldThing(_ a: LGKind) {}\n}', 'arg_shown': 'extension Shown {\n    func oldThing(_ a: LGKind) {}\n}', 'arg_nonobjc': 'extension Shown {\n    @nonobjc func oldThing(_ a: LGKind) {}\n}',
    'answer': 'extension Counter {\n    @objc func oldThing() -> LGKind { .one }\n}', 'computed': 'extension Counter {\n    @objc var oldThing: LGKind { .one }\n}', 'default': 'extension Counter {\n    @objc func oldThing(_ b: Int = LGKind.one.rawValue, _ a: LGRow? = nil) {}\n}',
    'alias': 'private typealias Kind = LGKind\nextension Counter {\n    @objc func oldThing(_ a: LGKind) {}\n}', 'block_alias': 'typealias OldDone = (LGKind) -> Void\nextension Counter {\n    @objc func oldThing(_ a: @escaping OldDone) {}\n}', 'proto': '@objc protocol Old: LGAsk {}', 'proto_kind': '@objc protocol Old {\n    func ask(_ a: LGKind)\n}', 'proto_plain': 'protocol Old: AnyObject {\n    func ask(_ a: LGKind)\n}',
    'proto_table': '@objc protocol Old: UITableViewDelegate {}', 'objc_class': '@objc class Old: NSObject {\n    func a(_ k: LGKind) {}\n}', 'stored': 'class Old: NSObject {\n    @objc var kind = LGKind.one\n}', 'stored_typed': 'class Old: NSObject {\n    @objc var kind: LGRow? = LGRow()\n}', 'init': 'class Old: NSObject {\n    @objc init(_ a: LGKind) {}\n}',
    'outlet': 'class Old: NSObject {\n    @IBOutlet var row: LGRow?\n}', 'observable': 'class Old: ObservableObject {\n    @objc func a(_ k: LGKind) {}\n}', 'struct': 'struct Old { var a: LGBase; var k: LGKind }', 'cdecl': '@_cdecl("lg_old") func oldThing(_ k: LGKind) {}', 'ext_class': 'extension UIView {\n    class Old: LGBase {}\n}',
    'throws': 'extension Counter {\n    @objc func oldThing() throws -> LGRow { LGRow() }\n}', 'over': 'class Old: LGBase {\n    override func stay() {}\n}', 'swift_super': 'class Old: Counter {}', 'swift_super_ask': 'class Old: Counter, LGAsk {}',
}

# What stays, and how somebody uses it.
KEPT = {
    'none': '', 'class_base': 'class Kept: LGBase {}', 'class_view': 'class Kept: UIView {}', 'class_map': 'class Kept: MKMapView {}', 'nested': 'struct Hold { class Kept: LGBase {}\n    class Two: UIView {} }\nlet hold = (Hold.Kept(), Hold.Two())', 'coordinator': 'struct Field: UIViewRepresentable {\n    class Coordinator: NSObject, UITextFieldDelegate, LGAsk {}\n    func makeCoordinator() -> Coordinator { Coordinator() }\n    func makeUIView(context: Context) -> UIView { UIView() }\n    func updateUIView(_ a: UIView, context: Context) {}\n}\nlet field = Field()',
    'swift_proto': 'protocol Themed {}\nextension UIView: Themed {}\nextension LGBase: Themed {}\nlet themed: Themed = LGBase()', 'objc_proto': '@objc protocol Themed {}\nextension LGBase: Themed {}\nlet themed: Themed = LGBase()', 'ext_ask': 'extension Counter: LGAsk {}', 'private': 'private class Kept: LGBase {}\nprivate class Two: UIView {}\nlet kept: [Any] = [Kept(), Two()]',
    'generic': 'class Kept<T>: LGBase { var t: T? }\nlet kept = Kept<Int>()', 'no_objc': '@objc class Kept: NSObject {\n    func a(_ k: LGKind, _ c: NSTextAlignment) {}\n}', 'with_objc': '@objc class Kept: NSObject {\n    @objc func a(_ k: LGKind) {}\n}', 'align': 'class Kept: NSObject {\n    @objc func a(_ c: NSTextAlignment) {}\n}', 'observable': 'class Kept: ObservableObject {\n    @objc func a(_ k: LGKind) {}\n}',
    'dynamic': 'class Kept: NSObject {\n    dynamic func a(_ k: LGKind) {}\n}', 'over': 'class Below: NSObject { func a(_ k: LGKind) {} }\nclass Kept: Below {\n    override func a(_ k: LGKind) {}\n}', 'names_row': 'class Kept: NSObject {\n    @objc func a(_ k: LGRow) {}\n    @objc func b(_ k: UIColor) {}\n}', 'struct': 'struct Kept { var a = LGKind.one\n    var c: UIColor? }\nlet kept = Kept()', 'func': 'func kept(_ k: LGKind, _ c: UIColor?) {}\nlet k: () = kept(.one, nil)',
    'alias_base': 'typealias Base = LGBase\nclass Kept: Base {}', 'alias_kind': 'class Kept: NSObject {\n    typealias Kind = LGKind\n    @objc func a(_ k: Kind) {}\n}', 'value': 'class Kept: NSObject {\n    @objc var n: Int = LGKind.one.rawValue\n}', 'in_ext': 'extension UIView {\n    class Kept: LGBase {}\n}\nlet kept = UIView.Kept()', 'swift_super': 'class Kept: Counter {}', 'proto_plain': 'protocol Kept: AnyObject {\n    func ask(_ a: LGKind)\n}\nlet kept: Kept? = nil',
    # Swift leaves out of the header what Objective-C cannot say, as long as only an `@objcMembers` asks for it, and has no word there of a value.
    'members_plain': '@objcMembers class Kept: NSObject {\n    var kind: LGKind = .one\n}', 'members_optional': '@objcMembers class Kept: NSObject {\n    var kind: LGKind?\n}', 'members_list': '@objcMembers class Kept: NSObject {\n    let kind: [LGKind] = [.one]\n}', 'members_tuple': '@objcMembers class Kept: NSObject {\n    var kind: (LGKind, Int) = (.one, 1)\n}',
    'members_result': '@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind, then: (Result<Int, Error>) -> Void) {}\n}', 'members_struct': 'struct Plain {}\n@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind, _ b: Plain) {}\n}', 'members_throws': '@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind) throws -> Int { 1 }\n}', 'members_answer': '@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind) -> LGKind? { nil }\n}',
    'members_worked_out': '@objcMembers class Kept: NSObject {\n    var kind = LGKind(rawValue: 1)\n}', 'members_func': '@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind, _ b: LGRow?, c: String?, d: Int) -> LGBase? { nil }\n}', 'members_block': '@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind, then: @escaping (Bool) -> Void) {}\n}', 'members_below': '@objcMembers class Up: NSObject {}\nclass Kept: Up {\n    var kind: LGKind?\n}',
    'members_pure': 'class Pure {}\nclass Purer: Pure {}\n@objcMembers class Kept: NSObject {\n    func a(_ k: LGKind, _ b: Purer?) {}\n}', 'default': 'class Kept: NSObject {\n    @objc func a(_ n: Int = LGKind.one.rawValue) {}\n}', 'worked_out': 'class Kept: NSObject {\n    @objc var n = LGKind.one.rawValue\n}', 'below_open': 'class Mid<T>: LGBase {}\nclass Low: Mid<Int> {}\nclass Kept: Low, LGAsk {}', 'debug': '#if DEBUG\nclass Kept: LGBase {}\n#else\nclass Kept: NSObject {}\n#endif',
    'inner_name': 'enum Other {\n    typealias Kind = LGKind\n}\nclass Kept: NSObject {\n    @objc enum Kind: Int { case one }\n    @objc func a(_ k: Kind) {}\n}\nlet other: Other.Kind = .one',
    # The header only announces what these answer with.
    'chain': 'class Kept: NSObject {\n    @objc var row: LGRow? { LGRow() }\n    @objc func makeRow(for a: Int) -> LGRow { LGRow() }\n    @objc func rows() throws -> [LGRow] { [] }\n    @objc var view: UIView? { nil }\n    @objc func take(_ a: LGRow?) {}\n}',
    'proto_objc': '@objc protocol Kept {\n    func ask(_ a: LGKind)\n}\nlet kept: Kept? = nil', 'hidden_member': 'class Kept: NSObject {\n    @objc private func a(_ k: LGKind) {}\n    func b() { a(.one) }\n}', 'outlet': 'class Kept: NSObject {\n    @IBOutlet var v: UIView?\n    @IBInspectable var i: UIEdgeInsets = .zero\n}',
}
CALLS = {'class_base': '_ = Kept()', 'class_view': '_ = Kept()', 'class_map': '_ = Kept()', 'coordinator': '_ = field.makeCoordinator()', 'no_objc': 'Kept().a(.one, .left)', 'with_objc': 'Kept().a(.one)', 'align': 'Kept().a(.left)', 'observable': 'Kept().a(.one)', 'dynamic': 'Kept().a(.one)', 'over': 'Kept().a(.one)', 'names_row': 'Kept().a(LGRow()); Kept().b(.red)', 'struct': '_ = (kept.a, kept.c)',
    'alias_base': '_ = Kept()', 'alias_kind': 'Kept().a(.one)', 'value': '_ = Kept().n', 'swift_super': '_ = Kept()', 'proto_plain': 'kept?.ask(.one)', 'proto_objc': 'kept?.ask(.one)', 'hidden_member': 'Kept().b()', 'outlet': '_ = (Kept().v, Kept().i)', 'nested': '_ = hold', 'swift_proto': '_ = themed', 'objc_proto': '_ = themed', 'private': '_ = kept', 'generic': '_ = kept.t', 'in_ext': '_ = kept', 'func': '_ = k', 'chain': 'let a = Kept(); _ = (a.row, a.makeRow(for: 1), try? a.rows(), a.view); a.take(nil)', 'default': 'Kept().a()', 'worked_out': '_ = Kept().n', 'below_open': '_ = Kept()', 'debug': '_ = Kept()', 'inner_name': 'Kept().a(.one); _ = other',
    'members_plain': '_ = Kept().kind', 'members_optional': '_ = Kept().kind', 'members_list': '_ = Kept().kind', 'members_tuple': '_ = Kept().kind', 'members_result': 'Kept().a(.one) { _ in }', 'members_struct': 'Kept().a(.one, Plain())', 'members_throws': '_ = try? Kept().a(.one)', 'members_answer': '_ = Kept().a(.one)', 'members_worked_out': '_ = Kept().kind', 'members_func': '_ = Kept().a(.one, nil, c: nil, d: 1)', 'members_block': 'Kept().a(.one) { _ in }', 'members_below': '_ = Kept().kind', 'members_pure': 'Kept().a(.one, nil)',
    'ext_ask': 'let a: LGAsk = Counter(); _ = a'}

# What the source of Objective-C says, and which classes are announced to it.
USES = {
    'none': '', 'row': '[[LGRow new] stay];', 'kind': 'NSInteger a = LGKindTwo; NSLog(@"%ld", (long)a);', 'color': 'NSLog(@"%@", [UIColor redColor]);', 'row_only': 'LGRow *a = nil; NSLog(@"%p", a);', 'color_only': 'UIColor *a = nil; NSLog(@"%p", a);', 'category': '[self lg_shake];',
    # What a category adds, whatever it is called, `cost` for a text and for another class as well, what a macro asks for, and what an `id` is asked for.
    'added': 'NSLog(@"%@", [@"a" trimmed]);', 'added_dot': 'NSLog(@"%ld", (long)@"a".width);', 'added_set': 'self.mark = 1;', 'added_twice': 'NSLog(@"%ld", (long)[@"a" cost]);', 'added_macro': 'NSLog(@"%@", LGTrim(@"a"));', 'added_row': 'NSLog(@"%@", LGFirstRow);', 'sent': 'id a = self.description; NSLog(@"%ld", (long)[a price]);', 'sent_parts': 'id a = self.description; NSLog(@"%ld", (long)[a taxOf:1 and:(self ? 1 : 2)]);', 'sent_proto': 'id a = self.description; NSLog(@"%ld", (long)[a rate]);',
    'sent_of_ios': 'id a = self.description; NSLog(@"%ld", (long)[a length]);', 'sent_seen': 'id a = self.description; NSLog(@"%ld", (long)[a cost]);', 'size': 'CGRect a = CGRectZero; NSLog(@"%f", a.size.width);',
    # What Swift answers with, which only builds beside the Swift that does.
    'chain_dot': '[[Kept new].row stay];', 'chain_call': '[[[Kept new] makeRowFor:1] stay];', 'chain_error': '[[[Kept new] rowsAndReturnError:nil].firstObject stay];', 'chain_view': '[[Kept new].view setNeedsLayout];', 'chain_take': '[[Kept new] take:nil];',
}
FORWARD = '@class LGRow, UIColor;\n'
# Imports that some builds have, and all of them.
SOMETIMES, ALWAYS = '#if DEBUG\n#import "LGRow.h"\n#endif\n', '#ifdef __OBJC__\n#import "LGRow.h"\n#endif\n'

# A header with LGRow in it that lies beside the app: nobody has it, another target begins with it, or the app does, and with `sometimes` only its Debug build gets something from that.
PREFIX = '#ifdef __OBJC__\n#import "LGRow.h"\n#endif\n'
BESIDE = {'': None, 'pch_old': ('Old/Old-Prefix.pch', '', PREFIX), 'pch_other': ('Widget/Widget-Prefix.pch', 'Widget', PREFIX), 'pch_own': ('App/Case-Prefix.pch', 'Case', PREFIX), 'pch_sometimes': ('App/Case-Prefix.pch', 'Case', SOMETIMES)}


PROJECT = {
    'P': '{isa = PBXProject; buildConfigurationList = L; mainGroup = G; targets = (T);}', 'G': '{isa = PBXGroup; children = (F); sourceTree = "<group>";}', 'F': '{isa = PBXFileSystemSynchronizedRootGroup; path = App; sourceTree = "<group>";}',
    'R': '{isa = PBXFileReference; path = Case.app; sourceTree = BUILT_PRODUCTS_DIR; explicitFileType = wrapper.application;}', 'L': '{isa = XCConfigurationList; buildConfigurations = (C); defaultConfigurationName = Release;}',
    'C': '{isa = XCBuildConfiguration; name = Release; buildSettings = {SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0; SWIFT_VERSION = 5.0; SWIFT_OBJC_BRIDGING_HEADER = "App/Bridging.h";};}',
    'WF': '{isa = PBXFileSystemSynchronizedRootGroup; path = Widget; sourceTree = "<group>";}', 'WR': '{isa = PBXFileReference; path = Widget.appex; sourceTree = BUILT_PRODUCTS_DIR; explicitFileType = "wrapper.app-extension";}', 'WL': '{isa = XCConfigurationList; buildConfigurations = (WC); defaultConfigurationName = Release;}',
    'WC': '{isa = XCBuildConfiguration; name = Release; buildSettings = {SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 17.0;};}', 'W': '{isa = PBXNativeTarget; name = Widget; productType = "com.apple.product-type.app-extension"; buildConfigurationList = WL; buildPhases = (); dependencies = (); fileSystemSynchronizedGroups = (WF); productReference = WR;}',
    'T': '{isa = PBXNativeTarget; name = Case; productType = "com.apple.product-type.application"; buildConfigurationList = L; buildPhases = (); dependencies = (); fileSystemSynchronizedGroups = (F); productReference = R;}',
}


def tool(name):
    return subprocess.run(['xcrun', '-f', name], capture_output=True, text=True).stdout.strip()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def lay(folder, gone, kept, use, kit, more, beside=''):
    """The project in `folder`. Without `gone`, nothing in it is dead."""
    for name, text in {**HEADERS, **SOURCES}.items():
        write(f'{folder}/App/{name}', text.replace('KIT', kit))
    write(f'{folder}/App/LGMain.m', '#import "LGMain.h"\n#import "Case-Swift.h"\n' + more + '@implementation LGMain\n- (void)start { [[Counter new] countUp]; [[Shown new] shownUp]; ' + USES[use] + ' }\n@end\n')
    write(f'{folder}/App/CaseApp.swift', APP)
    write(f'{folder}/App/Counter.swift', COUNTER)
    write(f'{folder}/App/Kept.swift', 'import SwiftUI\nimport UIKit\nimport MapKit\n' + KEPT[kept] + '\nfunc keepAll() { ' + CALLS.get(kept, '') + ' }\n')
    if gone:
        write(f'{folder}/App/Old.swift', 'import UIKit\nimport MapKit\n' + GONE[gone] + '\n')
    project = dict(PROJECT)
    if BESIDE[beside]:
        path, target, text = BESIDE[beside]
        write(f'{folder}/{path}', text)
        key = {'Case': 'C', 'Widget': 'WC'}.get(target)
        if key:
            project[key] = project[key].replace('SDKROOT = iphoneos;', f'SDKROOT = iphoneos; GCC_PREFIX_HEADER = "{path}";')
        if target == 'Widget':
            write(f'{folder}/Widget/LGWidget.m', '#import <Foundation/Foundation.h>\nint main(int argc, char *argv[]) { return (int)[NSProcessInfo processInfo].processorCount; }\n')
            project['P'] = project['P'].replace('(T)', '(T, W)')
    write(f'{folder}/Case.xcodeproj/project.pbxproj', '// !$*UTF8*$!\n{archiveVersion = 1; classes = {}; objectVersion = 77; objects = {\n' + '\n'.join(f'{k} = {v};' for k, v in project.items()) + '\n}; rootObject = P;}\n')


class Compilers:
    """What swiftc and clang say. The header depends on the Swift code alone, and equal headers get equal answers, so each is asked once."""

    def __init__(self, folder):
        self.folder, self.sdk = folder, subprocess.run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], capture_output=True, text=True).stdout.strip()
        self.swiftc, self.clang, self.known, self.locks, self.guard = tool('swiftc'), tool('clang'), {}, {}, threading.Lock()

    def once(self, key, make):
        with self.guard:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:
            if key not in self.known:
                with tempfile.TemporaryDirectory(dir=self.folder) as folder:
                    self.known[key] = make(folder)
            return self.known[key]

    def header(self, gone, kept, kit, flags):
        """The header of a build with these `flags`, and the first error."""
        def make(folder):
            lay(folder, gone, kept, 'none', kit, '')
            files = [f'{folder}/App/{x}' for x in sorted(os.listdir(folder + '/App')) if x.endswith('.swift')]
            r = subprocess.run([self.swiftc, '-typecheck', '-suppress-warnings', '-parse-as-library', '-sdk', self.sdk, '-target', TARGET, '-swift-version', '5', *flags, '-module-name', 'Case', '-module-cache-path', self.folder + '/cache', '-import-objc-header', folder + '/App/Bridging.h', '-emit-objc-header-path', folder + '/Case-Swift.h', *files], capture_output=True, text=True, errors='replace')
            if r.returncode:
                return '', next((x for x in r.stderr.splitlines() if 'error:' in x), 'swiftc failed')[-170:]
            with open(folder + '/Case-Swift.h', encoding='utf-8') as f:
                return f.read().replace(folder + '/App/', ''), ''
        return self.once(('header', gone, kept, kit, flags), make)

    def error(self, text, use, kit, more, beside, flags):
        """The first error of the source with this header, or nothing."""
        def make(folder):
            lay(folder, '', 'none', use, kit, more, beside)
            first = ['-include', folder + '/' + BESIDE[beside][0]] if BESIDE[beside] and BESIDE[beside][1] == 'Case' else []
            write(folder + '/App/Case-Swift.h', text)
            r = subprocess.run([self.clang, '-fsyntax-only', '-fmodules', '-fobjc-arc', '-w', '-isysroot', self.sdk, '-target', TARGET, '-fmodules-cache-path=' + self.folder + '/cache', '-I', folder + '/App', *flags, *first, folder + '/App/LGMain.m'], capture_output=True, text=True, errors='replace')
            return next((x[-140:] for x in r.stderr.splitlines() if 'error:' in x), '')
        return self.once((hashlib.sha256(text.encode()).hexdigest(), use, kit, more, beside, flags), make)


def judge(compilers, folder, case):
    """What one case comes to, and why."""
    gone, kept, use, kit, more, beside = case
    wrong = ''
    for flags in ((), ('-DDEBUG',)) if '#if DEBUG' in KEPT[kept] + more + str(BESIDE[beside]) else ((),):
        full, error = compilers.header(gone, kept, kit, flags)
        if error or compilers.error(full, use, kit, more, beside, flags):
            return 'does not build', error
        rest, error = compilers.header('', kept, kit, flags)
        if error:
            return 'does not build', error
        wrong = wrong or compilers.error(rest, use, kit, more, beside, flags)
    error = wrong
    with tempfile.TemporaryDirectory(dir=folder) as place:
        lay(place, gone, kept, use, kit, more, beside)
        r = subprocess.run([LITTMANN, 'dead-code', place, '--quiet', '--limit', '200'], capture_output=True, text=True, errors='replace', env={**os.environ, 'BLOOD_THREADS': '1'})
    try:
        rows = [x for x in json.loads(r.stdout)['rows'] if re.search(r'\b([Oo]ld|oldThing|OldDone|Around)\b', x['name'])]
    except ValueError:
        return 'wrong', 'littmann ended with %d: %s' % (r.returncode, r.stderr[-200:])
    held = [x for x in rows if not x['removable']]
    if not rows:
        return 'not dead', ''
    if error and not held:
        return 'wrong', error
    if held and not error:
        return 'a cost', held[0]['check'] or ''
    return 'held' if error else 'free', ''


def cases():
    """Each form alone, beside each form that stays, and for a source to which the classes are announced. And two forms for all that a source can ask for, and for what lies beside the app."""
    plain, asks = [u for u in USES if not re.match('added|sent|chain|size', u)], [u for u in USES if re.match('added|sent|size', u)]
    for g, u, kit in itertools.product(GONE, plain, ('Foundation', 'UIKit')):
        if kit == 'Foundation' or u in ('row', 'color', 'color_only'):
            yield g, 'none', u, kit, '', ''
    for g, k, u in itertools.product(('class_base', 'class_view', 'arg_kind', 'arg_row', 'arg_color'), KEPT, ('row', 'color')):
        yield g, k, u, 'Foundation', '', ''
        if u == 'color':
            yield g, k, u, 'UIKit', '', ''
    for g, u in itertools.product(GONE, ('row', 'color')):
        yield g, 'none', u, 'Foundation', FORWARD, ''
    for g, k, u in itertools.product(('class_base', 'arg_kind'), ('none', 'class_base', 'members_optional'), asks):
        yield g, k, u, 'Foundation', '', ''
    for g, u, kit in itertools.product(('class_base', 'class_view', 'arg_kind'), [u for u in USES if u.startswith('chain')], ('Foundation', 'UIKit')):
        yield g, 'chain', u, kit, '', ''
    for g, u in itertools.product(('class_base', 'arg_kind'), ('row', 'category', 'none')):
        for more, beside in ((SOMETIMES, ''), (ALWAYS, ''), ('', 'pch_old'), ('', 'pch_other'), ('', 'pch_own'), ('', 'pch_sometimes')):
            yield g, 'none', u, 'Foundation', more, beside


def called(case):
    """The name of a case."""
    return ' '.join(x for x in (*case[:4], {FORWARD: 'announced', SOMETIMES: 'debug_import', ALWAYS: 'objc_import'}.get(case[4], ''), case[5]) if x)


def main():
    said = [a for a in sys.argv[1:] if a != '--all']
    if said and (len(said) != 2 or said[0] != '--only'):
        sys.exit(__doc__)
    count, all_ = {}, [c for c in cases() if not said or said[1] in called(c)]
    with tempfile.TemporaryDirectory(prefix='swift-header-') as folder:
        compilers = Compilers(folder)
        with concurrent.futures.ThreadPoolExecutor(LANES) as pool:
            for case, (verdict, why) in zip(all_, pool.map(lambda c: judge(compilers, folder, c), all_)):
                count[verdict] = count.get(verdict, 0) + 1
                if verdict == 'wrong' or verdict == 'a cost' and '--all' in sys.argv:
                    print(f'  {verdict}: {called(case)}: {why}'[:260], flush=True)
    builds = len(all_) - count.get('does not build', 0)
    print(f'{len(all_)} cases, of which the compilers take {builds}: {count.get("wrong", 0)} mistakes. {count.get("held", 0)} have to stay and do, {count.get("free", 0)} can go, and {count.get("a cost", 0)} are held back for nothing')
    sys.exit(1 if count.get('wrong') or not said and not (count.get('held') and count.get('free')) else 0)


if __name__ == '__main__':
    main()
