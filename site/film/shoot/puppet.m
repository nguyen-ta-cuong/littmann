// Loaded into a private copy of the app that is filmed. It hands the app pointer and key events that it is
// told over a socket, so the pointer and the keyboard of whoever sits at the Mac stay theirs, and it keeps
// the app from ever coming to the front. What the app copies stays with it, and does not reach their clipboard.
//
//   PUPPET=/path/to.sock DYLD_INSERT_LIBRARIES=puppet.dylib Littmann.app/Contents/MacOS/Littmann
#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include <sys/socket.h>
#include <sys/un.h>

static NSWindow *stage(void) {
    NSWindow *best = nil;
    for (NSWindow *w in NSApp.windows) if (w.styleMask & NSWindowStyleMaskTitled && (!best || w.frame.size.width > best.frame.size.width)) best = w;
    return best;
}

static BOOL yes(id self, SEL cmd) { (void)self; (void)cmd; return YES; }
static BOOL yes1(id self, SEL cmd, id x) { (void)self; (void)cmd; (void)x; return YES; }
static void nothing(id self, SEL cmd) { (void)self; (void)cmd; }
static void nothing1(id self, SEL cmd, BOOL x) { (void)self; (void)cmd; (void)x; }
static NSInteger visible(id self, SEL cmd) { (void)self; (void)cmd; return NSWindowOcclusionStateVisible; }
static void to_back(id self, SEL cmd, id sender) { (void)cmd; [(NSWindow *)self orderBack:sender]; }
static BOOL accessory(id self, SEL cmd, NSInteger p) {
    (void)cmd; (void)p;
    static IMP real;
    if (!real) real = [NSApplication instanceMethodForSelector:@selector(puppet_setActivationPolicy:)];
    return ((BOOL (*)(id, SEL, NSInteger))real)(self, @selector(setActivationPolicy:), NSApplicationActivationPolicyAccessory);
}
static NSPasteboard *own_pasteboard(id self, SEL cmd) {
    (void)self; (void)cmd;
    static NSPasteboard *own;
    if (!own) own = [NSPasteboard pasteboardWithUniqueName];
    return own;
}
static NSModalResponse cancelled(id self, SEL cmd) { (void)self; (void)cmd; NSLog(@"puppet: a click opened a file dialog, which stays closed"); return NSModalResponseCancel; }
static void put(Class c, SEL s, IMP f) { Method m = class_getInstanceMethod(c, s); if (m) class_addMethod(c, s, f, method_getTypeEncoding(m)) ?: method_setImplementation(m, f); }

static NSTimeInterval now(void) { return NSProcessInfo.processInfo.systemUptime; }

static void mouse(NSEventType type, double x, double y, NSInteger clicks) {
    NSWindow *w = stage();
    if (!w) return;
    static NSInteger number;
    NSPoint at = NSMakePoint(x, w.frame.size.height - y);
    NSEvent *e = [NSEvent mouseEventWithType:type location:at modifierFlags:0 timestamp:now() windowNumber:w.windowNumber context:nil eventNumber:++number clickCount:clicks pressure:type == NSEventTypeLeftMouseDown ? 1 : 0];
    [NSApp postEvent:e atStart:NO];
}

// AppKit has no way to make a wheel event for a window, so this is one that answers what the app asks.
@interface PuppetWheel : NSEvent
@property double dy, x, y;
@property(weak) NSWindow *on;
@end
@implementation PuppetWheel
- (NSEventType)type { return NSEventTypeScrollWheel; }
- (NSWindow *)window { return self.on; }
- (NSInteger)windowNumber { return self.on.windowNumber; }
- (NSPoint)locationInWindow { return NSMakePoint(self.x, self.on.frame.size.height - self.y); }
- (NSEventModifierFlags)modifierFlags { return 0; }
- (NSTimeInterval)timestamp { return now(); }
- (CGFloat)scrollingDeltaX { return 0; }
- (CGFloat)scrollingDeltaY { return self.dy; }
- (CGFloat)deltaY { return self.dy / 10; }
- (CGFloat)deltaX { return 0; }
- (BOOL)hasPreciseScrollingDeltas { return YES; }
- (NSEventPhase)phase { return NSEventPhaseChanged; }
- (NSEventPhase)momentumPhase { return NSEventPhaseNone; }
@end

static void key(int code, unsigned long flags, NSString *text, BOOL down) {
    NSWindow *w = stage();
    if (!w) return;
    NSEvent *e = [NSEvent keyEventWithType:down ? NSEventTypeKeyDown : NSEventTypeKeyUp location:NSZeroPoint modifierFlags:flags timestamp:now() windowNumber:w.windowNumber context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:(unsigned short)code];
    [NSApp postEvent:e atStart:NO];
}

static NSMutableArray *wheels;

static void obey(NSString *line) {
    NSArray<NSString *> *p = [line componentsSeparatedByString:@" "];
    NSString *c = p[0];
    double a = p.count > 1 ? p[1].doubleValue : 0, b = p.count > 2 ? p[2].doubleValue : 0, d = p.count > 3 ? p[3].doubleValue : 0;
    if ([c isEqual:@"m"]) mouse(NSEventTypeMouseMoved, a, b, 0);
    else if ([c isEqual:@"g"]) mouse(NSEventTypeLeftMouseDragged, a, b, 1);
    else if ([c isEqual:@"d"]) mouse(NSEventTypeLeftMouseDown, a, b, d > 1 ? (NSInteger)d : 1);
    else if ([c isEqual:@"u"]) mouse(NSEventTypeLeftMouseUp, a, b, 1);
    else if ([c isEqual:@"s"]) {
        PuppetWheel *e = [PuppetWheel new];
        e.on = stage(); e.x = a; e.y = b; e.dy = -d;
        @synchronized (wheels) { [wheels addObject:e]; }
        NSEvent *wake = [NSEvent otherEventWithType:NSEventTypeApplicationDefined location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0 context:nil subtype:0x5711 data1:0 data2:0];
        [NSApp postEvent:wake atStart:NO];
    } else if ([c isEqual:@"k"]) {
        NSString *text = p.count > 3 ? [[p subarrayWithRange:NSMakeRange(3, p.count - 3)] componentsJoinedByString:@" "] : @"";
        if ([text isEqual:@"SPACE"]) text = @" ";
        key((int)a, (unsigned long)b, text, YES); key((int)a, (unsigned long)b, text, NO);
    } else if ([c isEqual:@"size"]) dispatch_async(dispatch_get_main_queue(), ^{
        NSWindow *w = stage(); NSRect f = w.frame; f.origin.y += f.size.height - b; f.size = NSMakeSize(a, b); [w setFrame:f display:YES];
    });
    else if ([c isEqual:@"at"]) dispatch_async(dispatch_get_main_queue(), ^{ [stage() setFrameOrigin:NSMakePoint(a, b)]; });
    else if ([c isEqual:@"front"]) dispatch_async(dispatch_get_main_queue(), ^{ [stage() orderFrontRegardless]; });
    else if ([c isEqual:@"back"]) dispatch_async(dispatch_get_main_queue(), ^{ [stage() orderBack:nil]; });
}

// The app takes events with this method. A wheel that waits goes first.
static NSEvent *(*real_next)(id, SEL, NSEventMask, NSDate *, NSRunLoopMode, BOOL);
static NSEvent *next_event(id self, SEL cmd, NSEventMask mask, NSDate *until, NSRunLoopMode mode, BOOL take) {
    NSEvent *e = real_next(self, cmd, mask, until, mode, take);
    if (e && e.type == NSEventTypeApplicationDefined && e.subtype == 0x5711) {
        @synchronized (wheels) { if (wheels.count) { e = wheels.firstObject; [wheels removeObjectAtIndex:0]; } }
    }
    return e;
}

__attribute__((constructor)) static void begin(void) {
    const char *where = getenv("PUPPET");
    if (!where) return;
    wheels = [NSMutableArray new];
    // It never comes to the front, and still looks as if it was there.
    Method policy = class_getInstanceMethod(NSApplication.class, @selector(setActivationPolicy:));
    class_addMethod(NSApplication.class, @selector(puppet_setActivationPolicy:), method_getImplementation(policy), method_getTypeEncoding(policy));
    put(NSApplication.class, @selector(setActivationPolicy:), (IMP)accessory);
    put(NSApplication.class, @selector(activateIgnoringOtherApps:), (IMP)nothing1);
    put(NSApplication.class, @selector(activate), (IMP)nothing);
    put(NSApplication.class, @selector(isActive), (IMP)yes);
    put(NSWindow.class, @selector(makeKeyAndOrderFront:), (IMP)to_back);
    put(NSWindow.class, @selector(isKeyWindow), (IMP)yes);
    put(NSWindow.class, @selector(isMainWindow), (IMP)yes);
    put(NSWindow.class, @selector(occlusionState), (IMP)visible);
    for (NSString *n in @[ @"_hasActiveAppearance", @"_hasActiveAppearanceIgnoringKeyFocus", @"hasKeyAppearance", @"hasMainAppearance", @"_hasActiveControls" ]) put(NSWindow.class, NSSelectorFromString(n), (IMP)yes);
    put(NSWindow.class, NSSelectorFromString(@"_hasActiveAppearanceForStandardWindowButton:"), (IMP)yes1);
    // Dark or light as whoever films wants it, and not as the Mac is. An argument would be a file for the app.
    const char *look = getenv("PUPPET_LOOK");
    [NSUserDefaults.standardUserDefaults removeVolatileDomainForName:NSArgumentDomain];
    [NSUserDefaults.standardUserDefaults setVolatileDomain:@{ @"AppleInterfaceStyle" : @(look ?: "Dark") } forName:NSArgumentDomain];
    // A click beside its aim must not open a dialog in front of whoever sits at the Mac.
    put(NSSavePanel.class, @selector(runModal), (IMP)cancelled);
    put(NSOpenPanel.class, @selector(runModal), (IMP)cancelled);
    method_setImplementation(class_getClassMethod(NSPasteboard.class, @selector(generalPasteboard)), (IMP)own_pasteboard);
    Method next = class_getInstanceMethod(NSApplication.class, @selector(nextEventMatchingMask:untilDate:inMode:dequeue:));
    real_next = (void *)method_getImplementation(next);
    method_setImplementation(next, (IMP)next_event);

    int fd = socket(AF_UNIX, SOCK_DGRAM, 0);
    struct sockaddr_un a = { .sun_family = AF_UNIX };
    strlcpy(a.sun_path, where, sizeof a.sun_path);
    unlink(where);
    if (bind(fd, (struct sockaddr *)&a, sizeof a) != 0) { perror("puppet"); return; }
    [NSThread detachNewThreadWithBlock:^{
        char buf[2048];
        for (;;) {
            ssize_t n = recv(fd, buf, sizeof buf - 1, 0);
            if (n <= 0) continue;
            buf[n] = 0;
            @autoreleasepool { for (NSString *line in [@(buf) componentsSeparatedByString:@"\n"]) if (line.length) obey(line); }
        }
    }];
}
