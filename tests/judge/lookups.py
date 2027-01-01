#!/usr/bin/env python3
"""lookups.py [--all] SEED COUNT [--only LANGUAGE] [--keep FOLDER] [--lanes N]

Asks whether a picture or a file is called unused with certainty although code can ask for it. Chance writes COUNT projects in each language: `swift`, `objc`, `js` as in React Native, and `kotlin` as
in an app for iPhone and Android. The code in each asks for one picture, atlas, data set or file by a name that it puts together in up to three steps: it adds, formats, chooses, changes and hands on
texts, constants, and what only the running app knows. In every third project, some letters in quotes are escapes, such as `\\u{e9}`, and in a page they are what a page, an address or a script has for
them, such as `&#233;` and `%C3%A9`.

What chance writes can be nonsense. So swiftc and Clang have to take each source as it is in the project, and a program of the same code has to come to that name: swiftc, Clang and JavaScriptCore run
it, with the answers that the running app would get. When one does not, this script is wrong, and ends. Nothing in Xcode runs Kotlin, so nobody but a reader has checked its forms.

- Whatever the code asks for and littmann calls certain is a mistake. The exit code is 1 when there was one.
- Every fifth project writes the name down in full. That is exact when littmann knows that what it asks for is in use, and is certain that nobody uses the rest. The exit code is 1 when less than EXACT
  of 100 are exact in all languages together, since a program that is never certain makes no mistakes either. With --all, those that are not exact are listed.

The same SEED makes the same projects. A number in the output is the seed of that one, so `17 1 --only swift --keep FOLDER` makes it again, and keeps it when it has a mistake. It takes the program from
$LITTMANN, or from build/littmann, and needs a second for three projects.
"""
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from string import Template

from conditions import LITTMANN, project, sdk
from pictures import add_set, write

# Of 100 names that are written down in full, so many have to be exact. It was 85 on 2026-12-30: nobody follows a constant in an object of Kotlin, or a name in a list.
EXACT = 70
# What the code asks for, by kind. The folders of the catalog give their names to what is in them.
THINGS = {
    'picture': ['sun', 'flag_de', 'icon-home', 'cardBack', 'Flags/de', 'Cards/c3', 'level_12', 'ic_a', 'Weather/01d', 'big photo', 'icon.close', 'tab_bar_on', 'TAB_3', '7', 'café', 'Flags/été_2', 'sun 🌞', 'sale_50%'], 'data': ['words', 'prices_de', 'Levels/7', 'mots_élevés'],
    # An atlas, by its own name. What is in it is called like none of them.
    'atlas': ['Ships', 'level_12', 'été_2', 'big sea'], 'photo': ['IMG_1.JPG', 'photo.png', 'back-2.jpg', 'badge@2x.png'], 'file': ['intro_de.json', 'level-3.json', 'Inter-Bold.ttf', 'film7.mp4', 'map_a.svg', 'bill.pdf'],
    'page': ['IMG_1.JPG', 'photo.png', 'back-2.jpg', 'badge@2x.png', 'level-3.json', 'map_a.svg', 'film7.mp4', 'été_2.png', 'plan_élevé.svg'], 'film': ['film7.mp4', 'intro_de.mov'],
    'script': ['photo.png', 'back-2.jpg', 'level-3.json', 'map_a.svg', 'film7.mp4', 'été_2.png', 'plan_élevé.svg'], 'wave': ['wave_1.json', 'intro_de.json', 'sun.lottie'],
}

# How each language writes it, with three spaces between two forms. `<x>` is code for all of a text, `<a>` and `<b>` for its halves, and so on (`Case.parts`), and a capital, `<A>`, is that part as it
# is, within quotes. No tag of a page can have a single letter, then. `<a.>` gets brackets when it needs some, since the code goes on behind it. `<0>` is a number that nothing else has, and the running app answers `known(<0>)` with the text itself.
# What stands before a `==>` comes first, on lines of its own. `on` is true, `off` is false, and nobody has chosen anything (`chosen`).
LANGUAGES = {
    'swift': {
        'paths': ('App/Use.swift', 'App/Known.swift'),
        'source': 'import ModelIO\nimport SpriteKit\nimport SwiftUI\n\n$constants\nstruct Screen$number {\n    let on = known(0) == "yes", off = known(1) == "yes", chosen = perhaps(2)\n    $fields\n    func ask() -> Any? {\n        $lines\n        return $call\n    }\n}\n',
        'known': 'import Foundation\nstruct Row { let name: String }\nfunc perhaps(_ i: Int) -> String? { UserDefaults.standard.string(forKey: String(i)) }\nfunc known(_ i: Int) -> String { perhaps(i) ?? "" }\nfunc clean(_ text: String) -> String { text.trimmingCharacters(in: .newlines) }\n',
        'texts': '"<X>"',
        'constants': r'''let kName<0> = "<X>" ==> kName<0>   let kName<0> = """\n<X>\n""" ==> kName<0>   enum Names<0> { static let first = "<X>" } ==> Names<0>.first   enum Names<0> { static var first: String { "<X>" } } ==> Names<0>.first   enum Icon<0>: String { case first = "<X>" } ==> Icon<0>.first.rawValue   enum Icon<0>: String { case <J> } ==> Icon<0>.<J>.rawValue''',
        'fields': r'''let word<0> = known(<0>) ==> word<0>   let word<0> = known(<0>) ==> self.word<0>   let word<0> = perhaps(<0>) ==> word<0>!   let words<0> = ["", known(<0>)] ==> words<0>[1]   let row<0> = Row(name: known(<0>)) ==> row<0>.name   let word<0> = { known(<0>) } ==> word<0>()   known(<0>)''',
        'numbers': 'let count<0> = Int(known(<0>)) ?? 0 ==> count<0>   <X>',
        'forms': r'''<a.> + <b.>   <h.> + <m.> + <t.>   "\(<a>)<B>"   "<A>\(<b>)"   "\(<a>)\(<b>)"   "<H>\(<m>)<T>"   "<H>\(<m>)<G>\(<v>)"   "<C>\(<d>).\(<y>)"   "<H>" + <m.> + "<G>" + <v.>   <a.>.appending(<b>)   <a.>.appendingFormat("%@", <b>)   [<a>, <b>].joined()   [<l>, <r>].joined(separator: "_")   var name<0> = <a>\nname<0> += <b> ==> name<0>   var name<0> = <a>\nname<0>.append(<b>) ==> name<0>
            func named<0>(_ code: String) -> String { "<A>" + code } ==> named<0>(<b>)   let code<0>: String? = <b> ==> code<0>.map { "<A>" + $0 } ?? <o.>   String(format: "<A>%@", <b>)   String(format: "%@<B>", <a>)   String(format: "%@%@", <a>, <b>)   String(format: "%2$@%1$@", <b>, <a>)   String(format: "<H>%@<T>", <m>)   String(format: "<H>%@<G>%@", <m>, <v>)   String(format: "<C>%@.%@", <d>, <y>)
            String(format: "<K>%d", <n>)   String(format: "<K>%0*d", 1, <n>)   let width<0> = 1 ==> String(format: "<K>%0\(width<0>)d", <n>)   let format<0> = String(format: "<K>%%0%dd", 1) ==> String(format: format<0>, <n>)   "<I>\(<b>)".removingPercentEncoding!   "<K>\(<n>)"   <k.> + String(<n>)   on ? <x> : <o>   off ? <o> : <x>   chosen ?? <x.>   chosen ?? <a.> + <b.>   perhaps(<0>) ?? <o.>   ["a": <x>, "b": <o>][on ? "a" : "b"]!   [<o>, <x>][on ? 1 : 0]   let info<0>: [String: Any] = ["icon": <x>] ==> info<0>["icon"] as! String
            let name<0> = if on { <x> } else { <o> } ==> name<0>   let name<0>: String\nswitch on {\ncase true: name<0> = <x>\ncase false: name<0> = <o>\n} ==> name<0>   <u.>.lowercased()   <s.>.replacingOccurrences(of: " ", with: "_")   <p.>.trimmingCharacters(in: .whitespaces)   String(<q.>.dropFirst())
            (<e.> as NSString).deletingPathExtension   <e.>.components(separatedBy: ".")[0]   (<x>)   String(<x>)   clean(<x>)   let name<0> = <x> ==> name<0>   { <x> }()   NSLocalizedString(<x>, comment: "")   enum Kind<0> { case <J> } ==> String(describing: Kind<0>.<J>)''',
        'picture': r'''Image(<x>)   Image("""\n<X>\n""")   Image(<x>, bundle: .main)   Image(decorative: <x>)   Label("a", image: <x>)   Button(action: {}) { Image(<x>) }   UIImage(named: <x>)   UIImage(named: <x>)!   UIImage(named: .init(<x>))   UIImage(named: <z>)   UIImage(named: <x>, in: .main, with: nil)   UIImage(imageLiteralResourceName: <x>)
            Image(ImageResource(name: <x>, bundle: .main))   SKTexture(imageNamed: <x>)   UIApplicationShortcutIcon(templateImageName: <x>)   [<x>].compactMap(UIImage.init(named:))   [<x>].map { Image($0) }   UIImageView(image: UIImage(named: <x>))   MDLTexture(cubeWithImagesNamed: ["sky", <x>])''',
        'atlas': 'SKTextureAtlas(named: <x>)   SKTextureAtlas(named: <x>).textureNamed("ferry")',
        'data': 'NSDataAsset(name: <x>)   NSDataAsset(name: <x>, bundle: .main)?.data',
        'photo': 'UIImage(named: <f>)   UIImage(contentsOfFile: Bundle.main.bundlePath + "/" + <f.>)',
        'file': r'''Bundle.main.url(forResource: <x>, withExtension: "<Y>")   Bundle.main.path(forResource: <x>, ofType: "<Y>")   Bundle.main.url(forResource: <x>, withExtension: <y>)   Bundle.main.url(forResource: <f>, withExtension: nil)   Bundle.main.path(forResource: <f>, ofType: nil)
            Bundle.main.bundleURL.appendingPathComponent(<f>)   Bundle.main.resourceURL?.appendingPathComponent(<x>).appendingPathExtension("<Y>")   Bundle.main.bundlePath + "/" + <f.>''',
        # What a web view gets. The name has its extension there, or three of its letters stand there (`script`), since nothing is known of a name that comes in as a whole.
        'page': r'''"<img src=\"<C>\(<d>).<Y>\">"   "show('<C>\(<d>).<Y>')"   "p { background: url(<C>\(<d>).<Y>) }"   String(format: "<img src='<C>%@.<Y>' width=24>", <d>)   "<img src='<C>" + <d.> + ".<Y>'>"   "fetch('<C>" + <d.> + ".<Y>')"   "img.src = '<C>' + '\(<d>)' + '.<Y>'"
            "show(\"\(on)'s map\", '<C>\(<d>).<Y>')"   "show('" + String(on) + "', '<C>\(<d>).<Y>')"   "say('Let\\'s go!'); show('<C>\(<d>).<Y>')"   "function f(){return'<C>\(<d>).<Y>'}"   "fetch('<C>\(<d>).<Y>?v=1.2')"   "show('<C>\(<d>).<Y>' + '?v=' + Date.now())"   "<svg><use href='<C>\(<d>).<Y>#pin'/></svg>"   "<a onclick=\"show(&quot;<C>\(<d>).<Y>&quot;)\">"
            "<img src=<C>\(<d>).<Y> width=24>"   "<video poster=" + <c.> + "<D>.<Y> controls>"   "<img srcset='sky.png 1x, " + <c.> + "<D>.<Y> 2x'>"   "![A map](" + <c.> + "<D>.<Y> \"A map\")"   "<div>Hi</div><img src='" + <c.> + """\n<D>.<Y>'>\n<div>Bye</div>\n"""''',
        'script': r'''"map.src = '<C>\(<r>)'"   "<img src = <C>\(<r>)>"   "<video poster='<C>\(<r>)'>"   "{\"icon\": \"<C>\(<r>)\"}"   "show('<C>\(<d>).\(<y>)')"   "show('<C>" + <r.> + "')"   "<img srcset='<C>\(<r>) 1x, other.png 2x'>"   """\n<img src="<C>\(<r>)">\n"""''',
    },
    'objc': {
        'paths': ('App/Use.m', 'App/Known.h'),
        'source': '#import <ModelIO/ModelIO.h>\n#import <SpriteKit/SpriteKit.h>\n#import <UIKit/UIKit.h>\n#import "Known.h"\n\n$constants\n@interface LGScreen$number : NSObject\n@end\n@implementation LGScreen$number\n+ (void)load { [[self new] ask]; }\n$fields\n- (id)ask {\n    BOOL on = [known(0) isEqual:@"yes"], off = [known(1) isEqual:@"yes"];\n    NSString *chosen = perhaps(2);\n    $lines\n    return $call;\n}\n@end\n',
        'known': '#import <Foundation/Foundation.h>\n#import <inttypes.h>\nstatic inline NSString *perhaps(int i) { return [NSUserDefaults.standardUserDefaults stringForKey:@(i).stringValue]; }\nstatic inline NSString *known(int i) { return perhaps(i) ?: @""; }\nstatic inline NSString *clean(NSString *text) { return [text stringByTrimmingCharactersInSet:NSCharacterSet.newlineCharacterSet]; }\n',
        'texts': '@"<X>"',
        'constants': 'static NSString *const kName<0> = @"<X>"; ==> kName<0>   NSString *const LGName<0> = @"<X>"; ==> LGName<0>   #define kName<0> @"<X>" ==> kName<0>',
        'fields': r'''- (NSString *)word<0> { return known(<0>); } ==> self.word<0>   - (NSString *)word<0> { return known(<0>); } ==> [self word<0>]   - (NSArray<NSString *> *)words<0> { return @[@"", known(<0>)]; } ==> self.words<0>[1]
            - (NSDictionary<NSString *, NSString *> *)row<0> { return @{@"name": known(<0>)}; } ==> [[self row<0>] objectForKey:@"name"]   known(<0>)''',
        'numbers': '- (long)count<0> { return known(<0>).integerValue; } ==> self.count<0>   (long)<X>',
        'forms': r'''[NSString stringWithFormat:@"<A>%@", <b>]   [NSString stringWithFormat:@"%@<B>", <a>]   [NSString stringWithFormat:@"%@%@", <a>, <b>]   [NSString stringWithFormat:@"%2$@%1$@", <b>, <a>]   [NSString stringWithFormat:@"<H>%@<T>", <m>]   [NSString stringWithFormat:@"<H>%@<G>%@", <m>, <v>]   [NSString stringWithFormat:@"<C>%@.%@", <d>, <y>]   [NSString stringWithFormat:@"<K>%ld", <n>]
            [NSString stringWithFormat:@"<K>%0*ld", 1, <n>]   [NSString stringWithFormat:@"<K>%" PRId64, (int64_t)<n>]   NSString *format<0> = [NSString stringWithFormat:@"<K>%%0%dld", 1]; ==> [NSString stringWithFormat:format<0>, <n>]   [[@"<I>" stringByAppendingString:<b>] stringByRemovingPercentEncoding]
            [[NSString alloc] initWithFormat:@"%@%ld", <k>, <n>]   [<a.> stringByAppendingString:<b>]   [<a.> stringByAppendingFormat:@"%@", <b>]   [@[<a>, <b>] componentsJoinedByString:@""]   [@[<l>, <r>] componentsJoinedByString:@"_"]   NSMutableString *name<0> = [<a.> mutableCopy];\n[name<0> appendString:<b>]; ==> name<0>
            NSString *name<0> = <a>;\nname<0> = [name<0> stringByAppendingString:<b>]; ==> name<0>   NSString *(^named<0>)(NSString *) = ^(NSString *code) { return [@"<A>" stringByAppendingString:code]; }; ==> named<0>(<b>)   @"<A>" @"<B>"   #define kPart<0> @"<A>"\n ==> kPart<0> @"<B>"
            #define LGNamed<0>(x) @"<A>" @#x\n ==> LGNamed<0>(<W>)   on ? <x> : <o>   off ? <o> : <x>   chosen ?: <x.>   perhaps(<0>) ?: <o.>   NSDictionary *info<0> = @{@"icon": <x.>}; ==> (NSString *)info<0>[@"icon"]   NSArray<NSString *> *names<0> = @[<o.>, <x.>]; ==> names<0>[on ? 1 : 0]
            NSString *name<0> = <o>;\nif (on) { name<0> = <x>; } ==> name<0>   [<u.> lowercaseString]   NSString *name<0> = <u>; ==> name<0>.lowercaseString   @"<U>".lowercaseString   [<s.> stringByReplacingOccurrencesOfString:@" " withString:@"_"]   [<p.> stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet]
            [<q.> substringFromIndex:1]   [<e.> stringByDeletingPathExtension]   [<e.> componentsSeparatedByString:@"."].firstObject   (<x>)   [NSString stringWithString:<x>]   [<x.> copy]   clean(<x>)   NSString *name<0> = <x>; ==> name<0>   NSString *key<0> = <x>; ==> NSLocalizedString(key<0>, nil)
            NSLocalizedString(@"<X>", nil)   NSStringFromSelector(@selector(<J>))''',
        'picture': r'''[UIImage imageNamed:<x>]   [UIImage imageNamed:<z>]   [UIImage imageNamed:<x> inBundle:nil compatibleWithTraitCollection:nil]   [UIImage imageNamed:<x> inBundle:nil withConfiguration:nil]   [SKTexture textureWithImageNamed:<x>]   [UIApplicationShortcutIcon iconWithTemplateImageName:<x>]
            [[UIImageView alloc] initWithImage:[UIImage imageNamed:<x>]]   [MDLTexture textureCubeWithImagesNamed:@[@"sky", <x>]]''',
        'atlas': '[SKTextureAtlas atlasNamed:<x>]   [[SKTextureAtlas atlasNamed:<x>] textureNamed:@"ferry"]',
        'data': '[[NSDataAsset alloc] initWithName:<x>]   [[NSDataAsset alloc] initWithName:<x> bundle:NSBundle.mainBundle].data',
        'photo': '[UIImage imageNamed:<f>]   [UIImage imageWithContentsOfFile:[NSBundle.mainBundle.bundlePath stringByAppendingPathComponent:<f>]]',
        'file': r'''[[NSBundle mainBundle] URLForResource:<x> withExtension:@"<Y>"]   [NSBundle.mainBundle pathForResource:<x> ofType:@"<Y>"]   [[NSBundle mainBundle] pathForResource:<x> ofType:<y>]   [[NSBundle mainBundle] pathForResource:<f> ofType:nil]
            [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:<f>]   [NSBundle.mainBundle.bundleURL URLByAppendingPathComponent:<f>]   [CFBridgingRelease(CFBundleCopyResourcesDirectoryURL(CFBundleGetMainBundle())) URLByAppendingPathComponent:<f>]''',
        'page': r'''[NSString stringWithFormat:@"<img src=\"<C>%@.<Y>\">", <d>]   [NSString stringWithFormat:@"show('<C>%@.<Y>')", <d>]   [@"<img src='<C>" stringByAppendingFormat:@"%@.<Y>'>", <d>]
            [NSString stringWithFormat:@"show(\"%@'s map\", '<C>%@.<Y>')", @"a", <d>]   [@"show('" stringByAppendingFormat:@"%@', '<C>%@.<Y>')", @"a", <d>]   [NSString stringWithFormat:@"<p style='width:100%%'></p><img src='<C>%@.<Y>?v=%d'>", <d>, 2]
            [[@"<img src=" stringByAppendingString:<c>] stringByAppendingString:@"<D>.<Y> width=24>"]   [[@"![A map](" stringByAppendingString:<c>] stringByAppendingString:@"<D>.<Y>?v=2)"]''',
        'script': r'''[NSString stringWithFormat:@"map.src = '<C>%@'", <r>]   [NSString stringWithFormat:@"show('<C>%@.%@')", <d>, <y>]   [@"show('<C>" stringByAppendingFormat:@"%@')", <r>]   [NSString stringWithFormat:@"{\"icon\": \"<C>%@\"}", <r>]''',
    },
    'js': {
        'paths': ('src/Use.tsx', 'src/known.ts'),
        'source': "import { Image } from 'react-native'\nimport { known, perhaps, clean } from './known'\n\n$constants\nexport const Screen$number = () => {\n  const on = known(0) === 'yes', off = known(1) === 'yes', chosen = perhaps(2)\n  $fields\n  $lines\n  return $call\n}\n",
        'known': "export const perhaps = i => globalThis.answers[i]\nexport const known = i => perhaps(i) || ''\nexport const clean = text => text.replace(/\\n/g, '')\n",
        'texts': """'<X>'   "<X>"   `<X>`""",
        'constants': "const NAME_<0> = '<X>' ==> NAME_<0>   const Names<0> = { first: '<X>' } ==> Names<0>.first",
        'fields': "const word<0> = known(<0>) ==> word<0>   const words<0> = ['', known(<0>)] ==> words<0>[1]   const row<0> = { name: known(<0>) } ==> row<0>.name   known(<0>)",
        'numbers': 'const count<0> = Number(known(<0>)) ==> count<0>   <X>',
        'forms': r'''<a.> + <b.>   <h.> + <m.> + <t.>   `<A>${<b>}`   `${<a>}<B>`   `${<a>}${<b>}`   `<H>${<m>}<T>`   `<H>${<m>}<G>${<v>}`   `<K>${<n>}`   decodeURIComponent(`<I>${<b>}`)   <k.> + <n>   <a.>.concat(<b>)   [<a>, <b>].join('')   [<l>, <r>].join('_')   let name<0> = <a>\nname<0> += <b> ==> name<0>   const named<0> = code => '<A>' + code ==> named<0>(<b>)   on ? <x> : <o>
            off ? <o> : <x>   chosen || <x.>   chosen ?? <x.>   perhaps(<0>) || <o.>   ({ a: <x>, b: <o> })[on ? 'a' : 'b']   [<o>, <x>][on ? 1 : 0]   <u.>.toLowerCase()   <s.>.replace(/ /g, '_')   <p.>.trim()   <q.>.slice(1)   <e.>.split('.')[0]   (<x>)   String(<x>)   clean(<x>)   const name<0> = <x> ==> name<0>
            const { icon: name<0> } = { icon: <x> } ==> name<0>   (() => <x>)()   Object.keys({ <J>: 1 })[0]''',
        'picture': r'''<Image source={{uri: <x>}} />   <Image source={{ uri: <x>, width: 24, height: 24 }} />   <Image source={{width: 24, uri: <x>}} />   <Image source={on ? {uri: <x>} : null} />   [{uri: <x>}].map(one => <Image source={one} />)
            <Image source={{uri: <z>}} />   [<x>].map(uri => <Image source={{width: 24, uri, height: 24}} />)   [<x>].map(uri => <Image source={useState({ uri, width: 24 })[0]} />)   <Image source={{ width: 24, // It's in points (\n  uri: <x> }} />   <Photo src={<x>} />   Skia.useImage(<x>)''',
        'film': '<Video source={{uri: <x>}} />   <Video source={{ uri: <x>, type: "<Y>" }} muted />   <Video muted source={on ? {uri: <x>} : null} />',
        'wave': '<LottieView source={<x>} />   <LottieView autoPlay source={<x>} style={{width: 3}} />   <LottieView source={{uri: <f>}} />',
        'file': "RNFS.readFile(RNFS.MainBundlePath + '/' + <f.>)   `${RNFS.MainBundlePath}/${<f>}`   new File(Paths.bundle, <f>)   new File(Paths['bundle'], <f>)   FileSystem.bundleDirectory + <f.>   fs.readFile(fs.asset(<f>))   FileSystem.cpAsset(<f>, 'x')",
    },
    'kotlin': {
        'paths': ('shared/Use.kt', 'shared/Known.kt'),
        'source': 'import platform.Foundation.NSBundle\nimport platform.UIKit.UIImage\n\n$constants\nclass Screen$number {\n    private val on = known(0) == "yes"\n    private val off = known(1) == "yes"\n    private val chosen = perhaps(2)\n    $fields\n    fun ask(): Any? {\n        $lines\n        return $call\n    }\n}\n',
        'known': 'import platform.Foundation.NSUserDefaults\ndata class Row(val name: String)\nfun perhaps(i: Int): String? = NSUserDefaults.standardUserDefaults.stringForKey("$i")\nfun known(i: Int): String = perhaps(i) ?: ""\nfun clean(text: String): String = text.replace("\\n", "")\n',
        'texts': '"<X>"',
        'constants': 'const val NAME_<0> = "<X>" ==> NAME_<0>   object Names<0> { const val FIRST = "<X>" } ==> Names<0>.FIRST',
        'fields': 'private val word<0> = known(<0>) ==> word<0>   private val words<0> = listOf("", known(<0>)) ==> words<0>[1]   private val row<0> = Row(known(<0>)) ==> row<0>.name   enum class Kind<0> { <J> } ==> Kind<0>.<J>.name   known(<0>)',
        'numbers': 'private val count<0> = known(<0>).toInt() ==> count<0>   <X>',
        'forms': r'''<a.> + <b.>   <h.> + <m.> + <t.>   "<A>${<b>}"   "${<a>}<B>"   "${<a>}${<b>}"   "<H>${<m>}<T>"   "<H>${<m>}<G>${<v>}"   "<C>${<d>}.${<y>}"   "<K>${<n>}"   val name<0> = <b> ==> "<A>$name<0>"   <a.>.plus(<b>)   listOf(<a>, <b>).joinToString("")   listOf(<l>, <r>).joinToString("_")   buildString { append(<a>); append(<b>) }
            var name<0> = <a>\nname<0> += <b> ==> name<0>   fun named<0>(code: String) = "<A>" + code ==> named<0>(<b>)   if (on) <x> else <o>   if (off) <o> else <x>   chosen ?: <x.>   perhaps(<0>) ?: <o.>   listOf(<o>, <x>)[if (on) 1 else 0]   <u.>.lowercase()   <s.>.replace(" ", "_")   <p.>.trim()   <q.>.drop(1)
            <e.>.removeSuffix(".png")   <e.>.substringBeforeLast(".")   (<x>)   clean(<x>)   val name<0> = <x> ==> name<0>''',
        'picture': 'UIImage.imageNamed(<x>)   UIImage.imageNamed(name = <x>)   UIImage.imageNamed(<x>, inBundle = null, compatibleWithTraitCollection = null)   UIImage.imageNamed(<z>)',
        'file': 'NSBundle.mainBundle.pathForResource(<x>, "<Y>")   NSBundle.mainBundle.pathForResource(name = <x>, ofType = "<Y>")   NSBundle.mainBundle.URLForResource(<x>, withExtension = "<Y>")   NSBundle.mainBundle.pathForResource(<f>, null)   NSBundle.mainBundle.resourcePath + "/" + <f.>   "${NSBundle.mainBundle.bundlePath}/${<f>}"   with(NSBundle.mainBundle) { pathForResource(<x>, "<Y>") }   NSBundle.mainBundle.pathForResource(ofType = "<Y>", name = <x>)',
    },
}
PLACE = re.compile(r'<(\w)(\.?)>')
# What a script takes from a library. One that takes it and never says what it is for could use it for anything.
TAKEN = {'LottieView': "import LottieView from 'lottie-react-native'\n", 'Paths': "import { File, Paths } from 'expo-file-system'\n", 'Photo': "import { Image as Photo } from 'react-native'\n", 'Skia': "import * as Skia from '@shopify/react-native-skia'\n"}
# How each language writes a character as something else. In C, one of ASCII has no `\u`, and so has its bytes.
units = lambda c: [int.from_bytes(c.encode('utf-16-be')[i:i + 2], 'big') for i in range(0, len(c.encode('utf-16-be')), 2)]
ESCAPES = {
    'swift': [lambda c: f'\\u{{{ord(c):x}}}', lambda c: f'\\u{{{ord(c):06X}}}'], 'objc': [lambda c: ''.join(f'\\{b:03o}' for b in c.encode()), lambda c: f'\\U{ord(c):08x}' if ord(c) > 0xa0 else c],
    'js': [lambda c: ''.join(f'\\u{x:04x}' for x in units(c)), lambda c: f'\\u{{{ord(c):X}}}', lambda c: f'\\x{ord(c):02x}' if ord(c) < 0x100 else c], 'kotlin': [lambda c: ''.join(f'\\u{x:04X}' for x in units(c))],
}


def is_one(form):
    """Whether something can follow this form without brackets around it: nothing in it stands apart, outside of quotes and brackets."""
    form, before = re.sub(r'"[^"]*"|\'[^\']*\'|`[^`]*`', '', form), ''
    while form != before:
        form, before = re.sub(r'\([^()]*\)|\[[^][]*\]|\{[^{}]*\}', '', form), form
    return ' ' not in form


class Case:
    """The project that chance writes for a seed."""

    def __init__(self, language, seed):
        self.language, self.seed, self.chance = language, seed, random.Random(f'{language} {seed}')
        self.count, self.answers, self.lines = 100 * seed + 10, {0: 'yes', 1: 'no'}, {'constants': [], 'fields': [], 'lines': []}
        # Some people begin a new line at each operator.
        self.is_plain, self.is_long, self.is_escaped = seed % 5 == 0, self.chance.random() < 0.2, self.chance.random() < 1 / 3
        kinds = ('picture', 'picture', 'picture', 'file', 'file', 'photo', 'data', 'atlas', 'film', 'wave', *(() if self.is_plain else ('page', 'script')))
        kind = self.chance.choice([x for x in kinds if x in LANGUAGES[language]])
        thing = self.chance.choice(THINGS[kind])
        stem, ending = (thing, '') if kind in ('picture', 'data') else os.path.splitext(thing)
        # What it asks for, what else it names now and then, and what nobody asks for.
        self.things, self.kind = [stem + ending, 'other' + ending, 'zebra' + ending], {'picture': 'imageset', 'data': 'dataset', 'atlas': 'imageset'}.get(kind)
        # What lies in each of them in the catalog. Some atlases provide a namespace.
        self.sets = [f'{x}.spriteatlas/{sprite}' for x, sprite in zip(self.things, ('boat', 'raft', 'canoe'))] if kind == 'atlas' else self.things
        self.named = {os.path.dirname(x) for x in self.sets if '/' in x} if kind != 'atlas' or self.chance.random() < 0.5 else set()
        self.paths = [f'App/M.xcassets/{x}.{self.kind}' if self.kind else 'App/' + x for x in self.sets]
        # `UIImage(named: "sun.png")` finds the image `sun` of a catalog, and the file `sun@2x.png`.
        parts, steps = {'x': stem, 'f': thing.replace('@2x', ''), 'y': ending[1:] or 'png', 'z': stem + '.png'}, 0 if self.is_plain else self.chance.randint(1, 3)
        if kind in ('page', 'script'):
            at = self.chance.randint(3 if kind == 'script' else 0, len(stem))
            parts.update(c=stem[:at], d=stem[at:], r=stem[at:] + ending)
        call = self.pick(kind)
        # The code for each name in the call, and the text that it has to come to.
        self.asked = [(self.say(parts[what], steps, dot), parts[what]) for what, dot in PLACE.findall(call) if what.islower()]
        codes = iter([code for code, _ in self.asked])
        self.call = PLACE.sub(lambda place: next(codes) if place.group(1).islower() else self.shown(parts[place.group(1).lower()], PLACE.sub('', place.string[:place.start()]), kind), call)

    def shown(self, text, front, kind):
        """`text` as it stands in a page or a script of `kind` behind `front`, where some of its letters can be what that has for them."""
        if kind not in ('page', 'script') or not self.is_escaped:
            return text
        # A format has two `%` for one, and code two backslashes. Only an address has bytes, and only a page has references.
        sign, ways = '%%' if 'ormat:' in front else '%', []
        if re.search(r'(src|srcset|href|poster) ?=[^>]*$|url\($|\]\($|fetch\([^)]*$', front) and "src = '" not in front:
            ways.append(lambda c: ''.join(f'{sign}{b:02X}' for b in c.encode()))
        if '<' in front or '](' in front:
            ways += [lambda c: f'&#{ord(c)};', lambda c: f'&#x{ord(c):x};']
        if re.search(r"(show|fetch|say)\(|src = '|return'|icon", front):
            ways.append(lambda c: f'\\\\u{ord(c):04x}')
        return ''.join(self.chance.choice(ways)(c) if ways and self.chance.random() < 0.3 else c for c in text)

    def pick(self, kind, parts=None):
        """One of the forms, of those whose places are all in `parts`."""
        some = re.split(r'\s{3,}', LANGUAGES[self.language][kind])
        return self.chance.choice([x for x in some if parts is None or all(p.lower() in parts for p, _ in PLACE.findall(x))]).replace('\\n', '\n')

    def parts(self, text):
        """What a form can have in its places: pieces of `text`, or what it was before the form changes it back."""
        chance = self.chance
        ending = re.search(r'\.(\w{3,4})$', text)
        stem = text[:ending.start()] if ending else text
        # Nobody cuts an extension in two, or takes the dot away from it.
        i, j, k = sorted(chance.choice([*range(len(stem) + 1), len(text)]) for _ in 'ijk')
        parts = {'0': '', 'x': text, 'a': text[:j], 'b': text[j:], 'h': text[:i], 'm': text[i:j], 't': text[j:], 'g': text[j:k], 'v': text[k:], 'o': chance.choice(['other', 'other', '']), 'q': '#' + text}
        if ending:
            at = chance.randint(0, len(stem))
            parts.update(c=stem[:at], d=stem[at:], y=ending.group(1))
        # What is in front of the number at its end, and on both sides of a `_`.
        number, joint = re.search(r'(?<!\d)(0|[1-9]\d*)$', text), re.search(chance.choice(['_', '_(?!.*_)']), text)
        if number:
            parts.update(k=text[:number.start()], n=number.group())
        if joint:
            parts.update(l=text[:joint.start()], r=text[joint.end():])
        # `w` can be a word in C, `j` a name in code, and `i` the beginning of an address.
        for place, fits, before in (
                ('u', text.title().lower() == text, text.title()), ('s', '_' in text and ' ' not in text, text.replace('_', ' ')), ('p', text == text.strip(), f' {text} '),
                ('e', re.search(r'[^/]$', text) and '.' not in text, text + '.png'), ('w', re.fullmatch(r'\w+', parts['b']), parts['b']), ('j', text.isidentifier() and len(text) > 2, text), ('i', '%' not in text, parts['a'])):
            if fits:
                parts[place] = before
        return parts

    def say(self, text, steps, is_held=False):
        """Code that comes to `text` in up to so many steps, in brackets when it `is_held` by something else and needs them."""
        if self.is_plain:
            kinds = ['texts'] * 3 + ['constants']
        elif steps and text and self.chance.random() < 0.9:
            kinds = ['forms']
        else:
            # Nobody has a constant for no text at all.
            kinds = ['texts'] * 4 + ['fields'] * 5 + ['constants'] * 2 if text else ['texts', 'fields']
        kind, parts = self.chance.choice(kinds), self.parts(text)
        form = self.pick(kind, parts)
        code = self.fill(form, parts, steps, 'lines' if kind == 'forms' else kind)
        return f'({code})' if is_held and not is_one(form.split(' ==> ')[-1]) else code

    def fill(self, form, parts, steps, where):
        self.count += 1
        number = self.count

        def place(m):
            what = m.group(1)
            if what == '0':
                self.answers[number] = parts['x']
                return str(number)
            if what == 'n':
                return self.fill(self.pick('numbers'), {'x': parts['n']}, 0, 'fields')
            if what.isupper():
                # An escape is one in quotes alone, and a format has two `%` for one.
                is_quoted = len(re.findall('["\'`]', m.string[:m.start()])) % 2
                text = parts[what.lower()].replace('%', '%%') if re.search('format:|WithFormat:|appendingFormat', m.string[:m.start()]) else parts[what.lower()]
                if what == 'I':
                    # An address has `%c3%A9` for an `é`.
                    text = ''.join(c if c.isascii() and c != ' ' else ''.join(self.chance.choice(['%{:02x}', '%{:02X}']).format(b) for b in c.encode()) for c in text)
                return ''.join(self.chance.choice(ESCAPES[self.language])(c) if self.is_escaped and is_quoted and self.chance.random() < 0.3 else c for c in text)
            return self.say(parts[what], steps - 1, m.group(2))
        *lines, code = form.split(' ==> ')
        # What is in its places can need lines as well, and these come first.
        for x in [PLACE.sub(place, x) for x in lines]:
            self.lines[where].append(x)
        return PLACE.sub(place, code)

    def source(self, call):
        text = ''.join(taken for word, taken in TAKEN.items() if self.language == 'js' and word in call) + Template(LANGUAGES[self.language]['source']).substitute(number=self.seed, call=call, **{k: '\n'.join(v) for k, v in self.lines.items()})
        # In Kotlin, a line that begins with a `+` is a new statement, and in Swift, no text in quotes goes on in the next line.
        broken = lambda line: line if re.search(r'\\\(|\$\{', line) else re.sub(r' (\?\?|\|\||\?:|\?|:) ', r'\n            \1 ', line.replace(' + ', ' +\n            '))
        return '\n'.join(map(broken, text.split('\n'))) if self.is_long else text

    def write(self, folder):
        path, known = LANGUAGES[self.language]['paths']
        os.makedirs(os.path.join(folder, os.path.dirname(path)))
        project(folder, path, self.source(self.call), 'iOS', '')
        write(folder, known, LANGUAGES[self.language]['known'])
        if self.language == 'swift':
            write(folder, 'App/App.swift', f'import SwiftUI\n@main struct Main: App {{\n    init() {{ _ = Screen{self.seed}().ask() }}\n    var body: some Scene {{ WindowGroup {{ Text(verbatim: "a") }} }}\n}}\n')
        for path, name in zip(self.paths, self.sets):
            if self.kind:
                add_set(folder, name, self.kind)
            else:
                write(folder, path, name)
        for name in self.named:
            write(folder, f'App/M.xcassets/{name}/Contents.json', '{"properties": {"provides-namespace": true}}')


def run(*command, given=None):
    r = subprocess.run(command, input=given, capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'{" ".join(command[:3])} ended with {r.returncode}: {(re.findall(r".*error: .*", r.stderr) or [r.stderr[-600:]])[:3]}')
    return r.stdout


def prove(language, folder, cases):
    """Has the compilers take all sources as they are in the projects, and run a program that says what the code comes to."""
    known, path = LANGUAGES[language]['known'], lambda name: os.path.join(folder, name)
    asks = ''.join(case.source(case.call) for case in cases)
    says = ''.join(case.source({'swift': '[%s] as [String]', 'objc': '@[%s]', 'js': '[%s]'}[language] % ', '.join(f'({code})' for code, _ in case.asked)) for case in cases)
    answers = json.dumps({k: v for case in cases for k, v in case.answers.items()})
    if language == 'swift':
        write(folder, 'asks.swift', known + asks)
        write(folder, 'says.swift', 'import Foundation\nlet answers = try! JSONDecoder().decode([String: String].self, from: FileHandle.standardInput.readDataToEndOfFile())\n' + known.replace('UserDefaults.standard.string(forKey: String(i))', 'answers[String(i)]') + says)
        write(folder, 'main.swift', ''.join(f'for x in Screen{case.seed}().ask() as! [String] {{ print(x) }}\n' for case in cases))
        run('xcrun', 'swiftc', '-typecheck', '-suppress-warnings', '-sdk', sdk('iphoneos'), '-target', 'arm64-apple-ios17.0', path('asks.swift'))
        run('xcrun', 'swiftc', '-suppress-warnings', '-module-name', 'Says', '-o', path('says'), path('says.swift'), path('main.swift'))
    elif language == 'objc':
        write(folder, 'Known.h', '#pragma once\n' + known)
        write(folder, 'asks.m', asks)
        write(folder, 'says.m', '#import <Foundation/Foundation.h>\nstatic NSDictionary *answers;\n' + known.replace('[NSUserDefaults.standardUserDefaults stringForKey:@(i).stringValue]', 'answers[@(i).stringValue]') + re.sub(r'(?m)^(#import|\+ \(void\)load).*$', '', says)
              + 'int main(void) {\n    answers = [NSJSONSerialization JSONObjectWithData:NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile options:0 error:nil];\n' + ''.join(f'    for (NSString *x in [[LGScreen{case.seed} new] ask]) puts(x.UTF8String);\n' for case in cases) + '}\n')
        run('xcrun', 'clang', '-fsyntax-only', '-fobjc-arc', '-fmodules', '-Wno-everything', '-isysroot', sdk('iphoneos'), '-target', 'arm64-apple-ios17.0', path('asks.m'))
        run('xcrun', 'clang', '-fobjc-arc', '-fmodules', '-Wno-everything', '-isysroot', sdk('macosx'), '-o', path('says'), path('says.m'))
    else:
        write(folder, 'says.js', f'globalThis.answers = {answers}\n' + re.sub(r'(?m)^(import .*|export )', '', known + says) + '[' + ', '.join(f'Screen{case.seed}()' for case in cases) + "].flat().join('\\n')\n")
    said = run(*(['osascript', '-l', 'JavaScript', path('says.js')] if language == 'js' else [path('says')]), given=answers).split('\n')[:-1]
    meant = [(case, code, text) for case in cases for code, text in case.asked]
    wrong = [f'{language} {case.seed}: {code} comes to {x!r}, and not to {text!r}' for x, (case, code, text) in zip(said, meant) if x != text]
    if wrong or len(said) != len(meant):
        sys.exit('\n'.join(wrong) or f'only {len(said)} of {len(meant)} names came out')


def judge(case, keep):
    """How sure littmann is that nobody uses what the code asks for, or `used`, and whether it is certain about the rest."""
    with tempfile.TemporaryDirectory(prefix='lookups-') as folder:
        case.write(folder)
        report = json.loads(run(LITTMANN, 'summary', '--project', folder, '--quiet'))
        if report['capabilities']['project_scan'] != 'ok':
            sys.exit(f'{case.language} {case.seed}: littmann misses a part of this project, so nothing is certain in it, and it proves nothing: {report["warnings"]}')
        found = {x['source_paths'][0]: x['confidence'] for x in report['findings']}
        mine, _, zebra = (found.get(path, 'used') for path in case.paths)
        if keep and mine == 'high':
            shutil.copytree(folder, os.path.join(keep, f'{case.language}-{case.seed}'), dirs_exist_ok=True)
        return mine, zebra == 'high'


def main():
    keep, only, lanes = (sys.argv[sys.argv.index(x) + 1] if x in sys.argv[:-1] else '' for x in ('--keep', '--only', '--lanes'))
    numbers = [int(a) for i, a in enumerate(sys.argv) if i > 0 and a.isdigit() and sys.argv[i - 1] not in ('--keep', '--only', '--lanes')]
    if len(numbers) != 2 or only and only not in LANGUAGES:
        sys.exit(__doc__)
    mistakes, plain, exact = 0, 0, 0
    for language in [only] if only else LANGUAGES:
        cases = [Case(language, seed) for seed in range(numbers[0], sum(numbers))]
        if language != 'kotlin':
            with tempfile.TemporaryDirectory(prefix='lookups-') as folder:
                prove(language, folder, cases)
        with concurrent.futures.ThreadPoolExecutor(int(lanes or 4)) as pool:
            said = list(zip(cases, pool.map(lambda case: judge(case, keep), cases)))
        wrong = [case for case, (mine, _) in said if mine == 'high']
        built, full = [x for x in said if not x[0].is_plain], [x for x in said if x[0].is_plain]
        vague = [case for case, (mine, rest) in full if mine != 'used' or not rest]
        print(f'{language}: {len(built)} projects put a name together, and {len(full)} write it down. {len(wrong)} of them ask for something that is certain. {len(full) - len(vague)} that write it down are exact, '
              f'and in {sum(rest for _, (_, rest) in built)} of the others, it is certain that nobody uses the rest.', flush=True)
        for title, some in (('a mistake', wrong), ('not exact', vague if '--all' in sys.argv else [])):
            for case in some:
                print(f'  {title}: {language} {case.seed}: {case.things[0]} by ' + ' / '.join([*(x for lines in case.lines.values() for x in lines), case.call]).replace('\n', ' / '), flush=True)
        mistakes, plain, exact = mistakes + len(wrong), plain + len(full), exact + len(full) - len(vague)
    # In a short run, three more can be lost by chance.
    is_vague = 100 * (exact + 3) < EXACT * plain
    if is_vague:
        print(f'only {exact} of {plain} names that are written down in full are exact')
    sys.exit(1 if mistakes or is_vague else 0)


if __name__ == '__main__':
    main()
