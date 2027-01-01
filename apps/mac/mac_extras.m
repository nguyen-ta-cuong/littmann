// What the window library of Blood 0.0.23 leaves out on a Mac: files that are dropped on a window or
// opened from the Finder, how the user likes windows to look, what the bar with the buttons of the window
// does, the sidebars in the menu, and dates as people write them. All of it runs on the main thread but
// the dates, which any thread may ask for.
#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

// Paths of dropped files that the app has not taken yet, the oldest first.
static NSMutableArray<NSString *> *g_dropped;
// Whether files are held over a window.
static bool g_held;

// Ends the wait for the next event, so that the app comes and looks.
static void wake(void) {
    NSEvent *e = [NSEvent otherEventWithType:NSEventTypeApplicationDefined location:NSZeroPoint modifierFlags:0
                                   timestamp:0 windowNumber:0 context:nil subtype:0 data1:0 data2:0];
    if (e) [NSApp postEvent:e atStart:NO];
}

// The same for signin.m.
void littmann_mac_wake(void) { wake(); }

static NSArray<NSURL *> *files_in(id<NSDraggingInfo> drag) {
    return [drag.draggingPasteboard readObjectsForClasses:@[ NSURL.class ]
                                                  options:@{ NSPasteboardURLReadingFileURLsOnlyKey : @YES }];
}

static NSDragOperation drag_entered(id self, SEL cmd, id<NSDraggingInfo> drag) {
    (void)self; (void)cmd;
    if (files_in(drag).count == 0) return NSDragOperationNone;
    g_held = true;
    wake();
    return NSDragOperationCopy;
}

static void drag_exited(id self, SEL cmd, id<NSDraggingInfo> drag) {
    (void)self; (void)cmd; (void)drag;
    g_held = false;
    wake();
}

static BOOL drag_prepare(id self, SEL cmd, id<NSDraggingInfo> drag) {
    (void)self; (void)cmd; (void)drag;
    return YES;
}

static BOOL drag_dropped(id self, SEL cmd, id<NSDraggingInfo> drag) {
    (void)self; (void)cmd;
    g_held = false;
    for (NSURL *file in files_in(drag)) {
        if (file.path.length > 0) [g_dropped addObject:file.path];
    }
    wake();
    return YES;
}

// Files that were opened with the app: from the Finder, by a drop on its icon, or with `open -a`.
static void app_opened(id self, SEL cmd, NSApplication *app, NSArray<NSURL *> *urls) {
    (void)self; (void)cmd; (void)app;
    if (!g_dropped) g_dropped = [NSMutableArray array];
    for (NSURL *url in urls) {
        if (url.fileURL && url.path.length > 0) [g_dropped addObject:url.path];
    }
    wake();
}

// Makes the app take files that are opened with it. This has to come before its first window.
void littmann_mac_accept_documents(void) {
    Class delegate = NSClassFromString(@"UiAppDelegate");
    if (delegate) class_addMethod(delegate, @selector(application:openURLs:), (IMP)app_opened, "v@:@@");
}

// The view that covers `window`: the one of a class that this program has, not AppKit.
static NSView *own_view(NSWindow *window) {
    for (NSView *view in window.contentView.subviews) {
        if ([NSBundle bundleForClass:view.class] == NSBundle.mainBundle && !view.hidden) return view;
    }
    return nil;
}

// Makes the windows of this app take files. Answers how many of them do.
uint64_t littmann_mac_accept_files(void) {
    if (!g_dropped) g_dropped = [NSMutableArray array];
    uint64_t count = 0;
    for (NSWindow *window in NSApp.windows) {
        NSView *view = own_view(window);
        if (!view) continue;
        Class cls = view.class;
        // A later version of the library may answer drags itself. Then its answers stay.
        class_addMethod(cls, @selector(draggingEntered:), (IMP)drag_entered, "Q@:@");
        class_addMethod(cls, @selector(draggingExited:), (IMP)drag_exited, "v@:@");
        class_addMethod(cls, @selector(prepareForDragOperation:), (IMP)drag_prepare, "c@:@");
        class_addMethod(cls, @selector(performDragOperation:), (IMP)drag_dropped, "c@:@");
        [view registerForDraggedTypes:@[ NSPasteboardTypeFileURL ]];
        count++;
    }
    return count;
}

uint64_t littmann_mac_is_held(void) { return g_held ? 1 : 0; }

// Copies the path of the oldest dropped file to `into`, forgets it, and answers its length. 0 means
// there is none, and a path that is longer than `room` is left out.
uint64_t littmann_mac_next_file(uint8_t *into, uint64_t room) {
    while (g_dropped.count > 0) {
        NSData *path = [g_dropped.firstObject dataUsingEncoding:NSUTF8StringEncoding];
        [g_dropped removeObjectAtIndex:0];
        if (path.length == 0 || path.length > room) continue;
        memcpy(into, path.bytes, path.length);
        return path.length;
    }
    return 0;
}

// How the user likes windows: 1 for dark, plus 2 for less motion.
uint64_t littmann_mac_wishes(void) {
    @autoreleasepool {
        NSString *dark = [NSUserDefaults.standardUserDefaults stringForKey:@"AppleInterfaceStyle"];
        bool still = NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion;
        return ([dark isEqualToString:@"Dark"] ? 1 : 0) | (still ? 2 : 0);
    }
}

// Whether this app is the one in front, whose windows the user works with.
uint64_t littmann_mac_is_in_front(void) { return NSApp.active ? 1 : 0; }

// The window of the app, once there is one.
static NSWindow *own_window(void) {
    for (NSWindow *window in NSApp.windows) {
        if (own_view(window)) return window;
    }
    return nil;
}

// The same for signin.m, whose sheet belongs to that window.
NSWindow *littmann_mac_window(void) { return own_window(); }

// How far the buttons of the window reach into it from the left, in points. In full screen it has none.
uint64_t littmann_mac_buttons_end(void) {
    NSWindow *window = own_window();
    NSButton *last = [window standardWindowButton:NSWindowZoomButton];
    if (!last || (window.styleMask & NSWindowStyleMaskFullScreen) != 0) return 0;
    return (uint64_t)ceil(NSMaxX([last convertRect:last.bounds toView:nil]));
}

// macOS moves the window with everything in its bar, also with a button of the app that is pressed there.
// So the window holds still while the pointer is on one.
void littmann_mac_hold_still(uint64_t yes) {
    NSWindow *window = own_window();
    if (window && window.movable == (yes != 0)) window.movable = yes == 0;
}

// Does with the window what the user has set for a double-click on its title.
void littmann_mac_enlarge(void) {
    NSString *what = [NSUserDefaults.standardUserDefaults stringForKey:@"AppleActionOnDoubleClick"];
    if ([what isEqualToString:@"None"]) return;
    if ([what isEqualToString:@"Minimize"]) [own_window() performMiniaturize:nil];
    else [own_window() performZoom:nil];
}

// The sidebars: 1 and 2 when the left and the right one are open, and 4 and 8 when there is one to open.
static uint64_t g_sides;
// Those that the user asked for in the menu and that the app has not taken yet: 1 and 2.
static uint64_t g_asked;

@interface LittmannSides : NSObject <NSMenuItemValidation>
@end
@implementation LittmannSides
- (void)flip:(NSMenuItem *)item {
    g_asked |= (uint64_t)item.tag;
    wake();
}
// macOS asks before it shows the menu, and before it takes a key for one of the items.
- (BOOL)validateMenuItem:(NSMenuItem *)item {
    item.title = [NSString stringWithFormat:@"%@ %@ Sidebar", (g_sides & (uint64_t)item.tag) != 0 ? @"Hide" : @"Show", item.tag == 1 ? @"Left" : @"Right"];
    return (g_sides & ((uint64_t)item.tag << 2)) != 0;
}
@end

static NSMenu *view_menu(void) {
    for (NSMenuItem *item in NSApp.mainMenu.itemArray) {
        if ([item.submenu.title isEqualToString:@"View"]) return item.submenu;
    }
    return nil;
}

// Tells the menu View about the sidebars. It gets its two items the first time.
void littmann_mac_tell_sides(uint64_t sides) {
    static LittmannSides *target;
    g_sides = sides;
    NSMenu *view = view_menu();
    if (target || !view) return;
    target = [LittmannSides new];
    for (NSInteger tag = 2; tag > 0; tag--) {
        NSMenuItem *item = [[NSMenuItem alloc] initWithTitle:tag == 1 ? @"Show Left Sidebar" : @"Show Right Sidebar" action:@selector(flip:) keyEquivalent:tag == 1 ? @"s" : @"i"];
        item.keyEquivalentModifierMask = NSEventModifierFlagCommand | NSEventModifierFlagControl;
        item.target = target;
        item.tag = tag;
        // From macOS 26 on, menus have symbols.
        if (@available(macOS 26.0, *)) item.image = [NSImage imageWithSystemSymbolName:tag == 1 ? @"sidebar.left" : @"sidebar.right" accessibilityDescription:nil];
        [view insertItem:item atIndex:0];
    }
    [view insertItem:[NSMenuItem separatorItem] atIndex:2];
}

// Answers which sidebar the user asked for in the menu, and forgets it: 1 for the left one, 2 for the
// right one, 0 for none.
uint64_t littmann_mac_next_side(void) {
    uint64_t side = (g_asked & 1) != 0 ? 1 : g_asked & 2;
    g_asked &= ~side;
    return side;
}

// What the user chose in the menu File and the app has not taken yet: 1 to open an app, 2 for the App Store.
static uint64_t g_choice;

@interface LittmannFile : NSObject <NSMenuItemValidation>
@end
@implementation LittmannFile
- (void)choose:(NSMenuItem *)item {
    g_choice = (uint64_t)item.tag;
    wake();
}
// While somebody signs in, the window waits for them.
- (BOOL)validateMenuItem:(NSMenuItem *)item {
    (void)item;
    return own_window().attachedSheet == nil;
}
@end

static NSMenu *file_menu(void) {
    for (NSMenuItem *item in NSApp.mainMenu.itemArray) {
        if ([item.submenu.title isEqualToString:@"File"]) return item.submenu;
    }
    return nil;
}

// Puts the menu File where every Mac app has it, with the two ways to get an app into the window. Once there, it stays.
static void add_file_menu(void) {
    static LittmannFile *target;
    if (target || NSApp.mainMenu.itemArray.count == 0) return;
    target = [LittmannFile new];
    NSMenu *file = [[NSMenu alloc] initWithTitle:@"File"];
    for (NSInteger tag = 1; tag <= 2; tag++) {
        // With Shift, the letter has to be a capital one.
        NSMenuItem *item = [file addItemWithTitle:tag == 1 ? @"Open App…" : @"App Store" action:@selector(choose:) keyEquivalent:tag == 1 ? @"o" : @"O"];
        item.keyEquivalentModifierMask = NSEventModifierFlagCommand | (tag == 2 ? NSEventModifierFlagShift : 0);
        item.target = target;
        item.tag = tag;
        if (@available(macOS 26.0, *)) item.image = [NSImage imageWithSystemSymbolName:tag == 1 ? @"folder" : @"arrow.down.app" accessibilityDescription:nil];
    }
    NSMenuItem *top = [NSMenuItem new];
    top.submenu = file;
    [NSApp.mainMenu insertItem:top atIndex:1];
}

// Answers what the user chose in the menu File, and forgets it: 1 to open an app, 2 for the App Store, 0 for nothing.
uint64_t littmann_mac_next_choice(void) {
    uint64_t choice = g_choice;
    g_choice = 0;
    return choice;
}

// Whether the user asked in the menu for a newer version of the app, and the app has not taken that yet.
static bool g_looks;

@interface LittmannAbout : NSObject
@end
@implementation LittmannAbout
- (void)about:(NSMenuItem *)item {
    (void)item;
    // The number of the build is the version once more.
    [NSApp orderFrontStandardAboutPanelWithOptions:@{ NSAboutPanelOptionVersion : @"" }];
}
- (void)look:(NSMenuItem *)item {
    (void)item;
    g_looks = true;
    wake();
}
@end

// Gives the menu of the app what every Mac app has at its top. Once there, it stays.
void littmann_mac_complete_menu(void) {
    add_file_menu();
    static LittmannAbout *target;
    NSMenu *own = NSApp.mainMenu.itemArray.firstObject.submenu;
    if (target || !own) return;
    target = [LittmannAbout new];
    NSString *name = NSBundle.mainBundle.infoDictionary[@"CFBundleName"] ?: NSProcessInfo.processInfo.processName;
    NSMenuItem *about = [[NSMenuItem alloc] initWithTitle:[@"About " stringByAppendingString:name] action:@selector(about:) keyEquivalent:@""];
    NSMenuItem *look = [[NSMenuItem alloc] initWithTitle:@"Check for Updates…" action:@selector(look:) keyEquivalent:@""];
    if (@available(macOS 26.0, *)) {
        about.image = [NSImage imageWithSystemSymbolName:@"info.circle" accessibilityDescription:nil];
        look.image = [NSImage imageWithSystemSymbolName:@"arrow.down.circle" accessibilityDescription:nil];
    }
    about.target = target;
    look.target = target;
    [own insertItem:about atIndex:0];
    [own insertItem:look atIndex:1];
    [own insertItem:NSMenuItem.separatorItem atIndex:2];
}

// Answers whether the user asked for a newer version, and forgets it.
uint64_t littmann_mac_next_look(void) {
    bool asked = g_looks;
    g_looks = false;
    return asked ? 1 : 0;
}

// The time now, in seconds since 1970.
uint64_t littmann_mac_now(void) { return (uint64_t)NSDate.date.timeIntervalSince1970; }

// Writes when `seconds` after 1970 was to `into`, as the user's language has it: "Today, 21:04",
// "Dec 18, 16:40", or "Dec 18, 2025" in another year. Answers its length.
uint64_t littmann_mac_date(uint64_t seconds, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        NSDate *date = [NSDate dateWithTimeIntervalSince1970:(double)seconds];
        NSCalendar *calendar = NSCalendar.currentCalendar;
        NSDateFormatter *format = [NSDateFormatter new];
        if ([calendar isDateInToday:date] || [calendar isDateInYesterday:date]) {
            format.dateStyle = NSDateFormatterMediumStyle;
            format.timeStyle = NSDateFormatterShortStyle;
            format.doesRelativeDateFormatting = YES;
        } else if ([calendar isDate:date equalToDate:NSDate.date toUnitGranularity:NSCalendarUnitYear]) {
            [format setLocalizedDateFormatFromTemplate:@"MMMdjmm"];
        } else {
            [format setLocalizedDateFormatFromTemplate:@"yMMMd"];
        }
        NSData *text = [[format stringFromDate:date] dataUsingEncoding:NSUTF8StringEncoding];
        if (text.length > room) return 0;
        memcpy(into, text.bytes, text.length);
        return text.length;
    }
}

// Writes which day `seconds` after 1970 was to `into`: "Dec 18, 2026". Answers its length.
uint64_t littmann_mac_day(uint64_t seconds, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        NSDateFormatter *format = [NSDateFormatter new];
        [format setLocalizedDateFormatFromTemplate:@"yMMMd"];
        NSData *text = [[format stringFromDate:[NSDate dateWithTimeIntervalSince1970:(double)seconds]] dataUsingEncoding:NSUTF8StringEncoding];
        if (text.length > room) return 0;
        memcpy(into, text.bytes, text.length);
        return text.length;
    }
}

// Writes when `seconds` after 1970 was to `into`, for the name of a file: "2026-12-31 21.04.05". That is the time of this Mac, with the same digits and the
// same calendar in every country. Answers its length.
uint64_t littmann_mac_stamp(uint64_t seconds, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        NSDateFormatter *format = [NSDateFormatter new];
        format.locale = [NSLocale localeWithLocaleIdentifier:@"en_US_POSIX"];
        format.dateFormat = @"yyyy-MM-dd HH.mm.ss";
        NSData *text = [[format stringFromDate:[NSDate dateWithTimeIntervalSince1970:(double)seconds]] dataUsingEncoding:NSUTF8StringEncoding];
        if (text.length > room) return 0;
        memcpy(into, text.bytes, text.length);
        return text.length;
    }
}

// What keeps the Mac awake, and this app at its full speed, while somebody waits for work that takes minutes.
static id<NSObject> g_work;

// Begins with that, or ends it. macOS slows down an app whose window nobody sees, and sends a Mac to sleep that nobody touches.
void littmann_mac_stay_awake(uint64_t yes) {
    if (yes != 0 && g_work == nil) g_work = [NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiated reason:@"Recording how an app starts"];
    if (yes == 0 && g_work != nil) {
        [NSProcessInfo.processInfo endActivity:g_work];
        g_work = nil;
    }
}

uint64_t littmann_mac_test_awake(void) { return g_work != nil ? 1 : 0; }

// Moves the file or folder at `path` to the Trash, and writes to `into` where it is then. Answers the length of that, or 0
// when it is still where it was.
uint64_t littmann_mac_throw_away(const uint8_t *path, uint64_t len, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        NSString *name = [[NSString alloc] initWithBytes:path length:len encoding:NSUTF8StringEncoding];
        NSURL *there = nil;
        if (name.length == 0 || ![NSFileManager.defaultManager trashItemAtURL:[NSURL fileURLWithPath:name] resultingItemURL:&there error:nil]) return 0;
        NSData *now = [there.path dataUsingEncoding:NSUTF8StringEncoding];
        if (now.length == 0 || now.length > room) return 0;
        memcpy(into, now.bytes, now.length);
        return now.length;
    }
}

// Presses the keys of the item for a sidebar, 1 or 2, as macOS would tell the menu. Answers what its title
// says then: 1 when it offers to hide the sidebar, 2 when it offers to show it, and 0 when it is off or
// not there.
uint64_t littmann_mac_test_side(uint64_t side) {
    @autoreleasepool {
        NSMenu *view = view_menu();
        NSMenuItem *item = [view itemWithTag:(NSInteger)side];
        NSString *key = side == 1 ? @"s" : @"i";
        NSEvent *press = [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:NSEventModifierFlagCommand | NSEventModifierFlagControl
                                         timestamp:0 windowNumber:0 context:nil characters:key charactersIgnoringModifiers:key isARepeat:NO keyCode:side == 1 ? 1 : 34];
        if (!item || ![item.target respondsToSelector:item.action]) return 0;
        [view update];
        if (!item.enabled) return 0;
        uint64_t offers = [item.title hasPrefix:@"Hide"] ? 1 : 2;
        return [view performKeyEquivalent:press] ? offers : 0;
    }
}

// Presses the keys of the item 1 or 2 in the menu File, as macOS would tell the menu. Answers 1 when it took them.
uint64_t littmann_mac_test_choice(uint64_t choice) {
    @autoreleasepool {
        NSMenu *file = file_menu();
        NSString *key = @"o";
        NSEventModifierFlags held = NSEventModifierFlagCommand | (choice == 2 ? NSEventModifierFlagShift : 0);
        NSEvent *press = [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:held timestamp:0 windowNumber:0 context:nil
                                        characters:choice == 2 ? @"O" : key charactersIgnoringModifiers:choice == 2 ? @"O" : key isARepeat:NO keyCode:31];
        [file update];
        return [file performKeyEquivalent:press] ? 1 : 0;
    }
}

// Chooses "Check for Updates…" in the menu. Answers 1 when it is there and can be chosen.
uint64_t littmann_mac_test_look(void) {
    @autoreleasepool {
        NSMenu *own = NSApp.mainMenu.itemArray.firstObject.submenu;
        [own update];
        for (NSMenuItem *item in own.itemArray) {
            if (item.action != @selector(look:) || !item.enabled) continue;
            [own performActionForItemAtIndex:[own indexOfItem:item]];
            return 1;
        }
        return 0;
    }
}

// Whether the bar of the window moves it now.
uint64_t littmann_mac_test_moves(void) { return own_window().movable ? 1 : 0; }

// A drag that only has the pasteboard, for the test below.
@interface LittmannTestDrag : NSObject
@property(strong) NSPasteboard *draggingPasteboard;
@end
@implementation LittmannTestDrag
@end

// Drops the file at `path` on the first window as AppKit would. Answers 1 when the window took it.
uint64_t littmann_mac_test_drop(const uint8_t *path, uint64_t len) {
    @autoreleasepool {
        NSString *name = [[NSString alloc] initWithBytes:path length:len encoding:NSUTF8StringEncoding];
        LittmannTestDrag *drag = [LittmannTestDrag new];
        NSView *view = nil;
        for (NSWindow *window in NSApp.windows) {
            NSView *own = own_view(window);
            if ([own.registeredDraggedTypes containsObject:NSPasteboardTypeFileURL]) { view = own; break; }
        }
        if (view == nil) return 0;
        // On a busy Mac the pasteboard server turns a request down now and then, whether that is to
        // write the file or to read it back.
        id<NSDraggingInfo> info = (id<NSDraggingInfo>)drag;
        for (int tries = 0; tries < 100; tries++) {
            drag.draggingPasteboard = [NSPasteboard pasteboardWithUniqueName];
            BOOL took = [drag.draggingPasteboard writeObjects:@[ [NSURL fileURLWithPath:name] ]] && [view draggingEntered:info] == NSDragOperationCopy && [view prepareForDragOperation:info] && [view performDragOperation:info];
            [drag.draggingPasteboard releaseGlobally];
            if (took) return 1;
            usleep(50000);
        }
        return 0;
    }
}
