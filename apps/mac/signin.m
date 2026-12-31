// The sheet in which somebody signs in to the App Store with their Apple Account. The window library of Blood has no field for a
// password, and AppKit has a good one, which password managers know as well.
//
// What is typed here goes to one place: `ipatool`, the program that signs in at Apple. It asks its questions as in a terminal, so it
// gets one of its own, and the answers are typed into that. No password is ever on a command line, in a file, in a log or in the rest
// of the app, which only learns whether it worked and whose account it is. All of it runs on the main thread.
#import <AppKit/AppKit.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <string.h>
#include <sys/file.h>
#include <termios.h>
#include <unistd.h>
#include <util.h>

// In mac_extras.m: ends the wait for the next event, and the window of the app.
void littmann_mac_wake(void);
NSWindow *littmann_mac_window(void);

// What the app asks about: nobody signs in, somebody does, it worked, or `ipatool` has given up and the app has to say why.
typedef NS_ENUM(uint64_t, Door) { DoorClosed = 0, DoorOpen = 1, DoorIn = 2, DoorRefused = 3 };

// The questions of `ipatool`, which stand at the end of what it has written so far.
static NSString *const kAsksName = @"enter Apple ID (email address or phone number):";
static NSString *const kAsksPassword = @"enter password:";
static NSString *const kAsksCode = @"enter 2FA code:";
static NSString *const kAsksAgain = @"invalid 2FA code, please try again:";

static const CGFloat kWide = 400;
// No answer is longer. A terminal takes no more than this in one line.
static const NSUInteger kMostTyped = 512;
// What `ipatool` says is a few lines.
static const NSUInteger kMostSaid = 65536;

@interface LittmannDoor : NSObject <NSTextFieldDelegate>
@property(nonatomic) Door state;
@property(nonatomic, copy) NSString *words;
@end

@implementation LittmannDoor {
    // The program, and the file that whoever runs it holds, as in host/macos/store.blood. That is what `_turn` is while this has it, and somebody who
    // `_waits` has clicked while another one was at work.
    NSString *_tool, *_lock;
    int _turn;
    bool _waits;
    NSPanel *_sheet;
    NSTextField *_title, *_text, *_name, *_code, *_says;
    NSSecureTextField *_password;
    NSView *_who, *_number;
    NSButton *_go, *_cancel;
    NSProgressIndicator *_busy;
    // The program that signs in, the end of its terminal, and which one this is. What comes late from one before it counts for nothing.
    NSTask *_task;
    int _terminal;
    NSUInteger _run;
    // How many of its two streams are open, whether it has ended, and what it has said since the last answer, and in all.
    int _open;
    bool _ended;
    NSMutableString *_asked, *_out, *_err;
    NSString *_account;
    // Whether the code is what is asked for.
    bool _wants_code;
    // Looks at the fields while the sheet is open. A password manager can fill them without telling anybody.
    NSTimer *_looks;
}

- (instancetype)initWithTool:(NSString *)tool lock:(NSString *)lock {
    if (!(self = [super init])) return nil;
    _tool = tool;
    _lock = lock;
    _turn = -1;
    _terminal = -1;
    _state = DoorOpen;
    _words = @"";
    [self build];
    return self;
}

static NSTextField *label(NSString *text, CGFloat size, NSFontWeight weight, NSColor *color) {
    NSTextField *out = [NSTextField wrappingLabelWithString:text];
    out.font = [NSFont systemFontOfSize:size weight:weight];
    out.textColor = color;
    out.selectable = NO;
    return out;
}

static NSStackView *stack(NSUserInterfaceLayoutOrientation way, CGFloat spacing, NSArray<NSView *> *views) {
    NSStackView *out = [NSStackView stackViewWithViews:views];
    out.orientation = way;
    out.spacing = spacing;
    out.alignment = way == NSUserInterfaceLayoutOrientationVertical ? NSLayoutAttributeLeading : NSLayoutAttributeCenterY;
    return out;
}

// A field below its name.
- (NSView *)field:(NSTextField *)field named:(NSString *)name type:(NSTextContentType)type {
    field.font = [NSFont systemFontOfSize:NSFont.systemFontSize];
    field.contentType = type;
    field.delegate = self;
    field.accessibilityLabel = name;
    field.cell.usesSingleLineMode = YES;
    field.cell.scrollable = YES;
    [field.widthAnchor constraintEqualToConstant:kWide].active = YES;
    return stack(NSUserInterfaceLayoutOrientationVertical, 5, @[ label(name, NSFont.smallSystemFontSize, NSFontWeightMedium, NSColor.secondaryLabelColor), field ]);
}

- (void)build {
    _title = label(@"Sign in to the App Store", 15, NSFontWeightSemibold, NSColor.labelColor);
    _text = label(@"", NSFont.systemFontSize, NSFontWeightRegular, NSColor.secondaryLabelColor);
    _name = [NSTextField new];
    _password = [NSSecureTextField new];
    _code = [NSTextField new];
    _name.placeholderString = @"Email or phone number";
    _code.placeholderString = @"123456";
    _who = stack(NSUserInterfaceLayoutOrientationVertical, 12, @[ [self field:_name named:@"Apple Account" type:NSTextContentTypeUsername], [self field:_password named:@"Password" type:NSTextContentTypePassword] ]);
    _number = [self field:_code named:@"Code" type:NSTextContentTypeOneTimeCode];
    _says = label(@"", NSFont.smallSystemFontSize, NSFontWeightRegular, NSColor.secondaryLabelColor);
    _says.accessibilityLabel = @"Status";
    _busy = [NSProgressIndicator new];
    _busy.style = NSProgressIndicatorStyleSpinning;
    _busy.controlSize = NSControlSizeSmall;
    _busy.displayedWhenStopped = NO;
    _go = [NSButton buttonWithTitle:@"Sign In" target:self action:@selector(go:)];
    _go.keyEquivalent = @"\r";
    _cancel = [NSButton buttonWithTitle:@"Cancel" target:self action:@selector(cancel:)];
    _cancel.keyEquivalent = @"\033";
    NSView *gap = [NSView new];
    [gap setContentHuggingPriority:1 forOrientation:NSLayoutConstraintOrientationHorizontal];
    NSStackView *foot = stack(NSUserInterfaceLayoutOrientationHorizontal, 10, @[ _busy, gap, _cancel, _go ]);
    [foot.widthAnchor constraintEqualToConstant:kWide].active = YES;
    NSStackView *all = stack(NSUserInterfaceLayoutOrientationVertical, 14, @[ _title, _text, _who, _number, _says, foot ]);
    all.edgeInsets = NSEdgeInsetsMake(20, 20, 18, 20);
    [all setCustomSpacing:6 afterView:_title];
    for (NSTextField *text in @[ _title, _text, _says ]) [text.widthAnchor constraintEqualToConstant:kWide].active = YES;
    _sheet = [[NSPanel alloc] initWithContentRect:NSMakeRect(0, 0, kWide + 40, 260) styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:YES];
    _sheet.releasedWhenClosed = NO;
    _sheet.title = @"Sign in to the App Store";
    // The window lays out its own view, and what is in it says how large that has to be.
    NSView *room = [NSView new];
    all.translatesAutoresizingMaskIntoConstraints = NO;
    [room addSubview:all];
    for (NSLayoutConstraint *edge in @[ [all.leadingAnchor constraintEqualToAnchor:room.leadingAnchor], [all.trailingAnchor constraintEqualToAnchor:room.trailingAnchor], [all.topAnchor constraintEqualToAnchor:room.topAnchor], [all.bottomAnchor constraintEqualToAnchor:room.bottomAnchor] ]) edge.active = YES;
    _sheet.contentView = room;
    [self ask:false saying:@"" badly:false];
}

// Shows what somebody has to type now: the code, or name and password. `badly` is when something went wrong.
- (void)ask:(bool)code saying:(NSString *)says badly:(bool)badly {
    _wants_code = code;
    _who.hidden = code;
    _number.hidden = !code;
    _title.stringValue = code ? @"Enter the code" : @"Sign in to the App Store";
    _text.stringValue = code ? @"Apple has sent a code to your other devices, or to your phone."
                             : @"Use the Apple Account that has the app. Your password goes to ipatool, which signs in at Apple and keeps it in your keychain. Littmann never stores it.";
    _go.title = code ? @"Continue" : @"Sign In";
    [self say:says badly:badly];
    [self work:false];
    [_sheet makeFirstResponder:code ? _code : _name.stringValue.length > 0 ? _password : _name];
}

- (void)say:(NSString *)says badly:(bool)badly {
    _says.stringValue = says;
    _says.hidden = says.length == 0;
    _says.textColor = badly ? NSColor.systemRedColor : NSColor.secondaryLabelColor;
    if (says.length > 0) NSAccessibilityPostNotificationWithUserInfo(_sheet, NSAccessibilityAnnouncementRequestedNotification, @{ NSAccessibilityAnnouncementKey : says, NSAccessibilityPriorityKey : @(NSAccessibilityPriorityHigh) });
    [self fit];
}

// Lets nobody type while `ipatool` is at work.
- (void)work:(bool)busy {
    for (NSTextField *field in @[ _name, _password, _code ]) field.enabled = !busy;
    if (busy) [_busy startAnimation:nil]; else [_busy stopAnimation:nil];
    [self look];
}

// The sheet is as high as what is in it.
- (void)fit {
    [_sheet.contentView layoutSubtreeIfNeeded];
    NSSize size = _sheet.contentView.fittingSize;
    if (size.height <= 0 || size.height == _sheet.contentView.frame.size.height) return;
    NSRect frame = [_sheet frameRectForContentRect:NSMakeRect(0, 0, size.width, size.height)];
    NSRect now = _sheet.frame;
    [_sheet setFrame:NSMakeRect(now.origin.x, NSMaxY(now) - frame.size.height, frame.size.width, frame.size.height) display:YES animate:NO];
}

- (void)look {
    bool full = _wants_code ? _code.stringValue.length > 0 : _name.stringValue.length > 0 && _password.stringValue.length > 0;
    _go.enabled = full && _name.enabled;
}

- (void)controlTextDidChange:(NSNotification *)note {
    (void)note;
    [self look];
}

// Lets it down from the window of the app, once that is on the screen: it can be on its way out of the Dock, or hidden with the app. A window that
// never gets there, as in the tests, keeps its sheet to itself.
- (void)hang {
    NSWindow *window = littmann_mac_window();
    if (_sheet.sheetParent || !window.visible || window.miniaturized) return;
    [window beginSheet:_sheet completionHandler:nil];
    [_sheet makeFirstResponder:_name];
}

- (void)show {
    NSWindow *window = littmann_mac_window();
    if (window.miniaturized) [window deminiaturize:nil];
    [_sheet makeFirstResponder:_name];
    [self hang];
    __weak LittmannDoor *door = self;
    _looks = [NSTimer scheduledTimerWithTimeInterval:0.25 repeats:YES block:^(NSTimer *timer) {
        (void)timer;
        [door hang];
        [door look];
        [door go_on];
    }];
}

// Closes the sheet. What was typed is gone with it.
- (void)leave:(Door)state {
    [self end];
    [_looks invalidate];
    _name.stringValue = _password.stringValue = _code.stringValue = @"";
    if (_sheet.sheetParent) [_sheet.sheetParent endSheet:_sheet];
    [_sheet orderOut:nil];
    _state = state;
    littmann_mac_wake();
}

- (void)cancel:(id)sender {
    (void)sender;
    [self leave:DoorClosed];
}

- (void)go:(id)sender {
    (void)sender;
    if (!_go.enabled) return;
    if (!_wants_code) return [self start];
    NSString *code = [[_code.stringValue componentsSeparatedByCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet] componentsJoinedByString:@""];
    _code.stringValue = @"";
    if (![self type:code]) return [self ask:true saying:@"A code has only digits in it." badly:true];
    [self work:true];
    [self say:@"Checking the code" badly:false];
}

// Types `text` and Return into the terminal of `ipatool`. A key like Control-C would do something else there, so such a text is
// refused.
- (bool)type:(NSString *)text {
    NSMutableData *line = [[text dataUsingEncoding:NSUTF8StringEncoding] mutableCopy];
    if (line.length == 0 || line.length > kMostTyped || [text rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location != NSNotFound) return false;
    uint8_t enter = '\n';
    [line appendBytes:&enter length:1];
    ssize_t done = _terminal < 0 ? -1 : write(_terminal, line.bytes, line.length);
    bool all = done == (ssize_t)line.length;
    memset_s(line.mutableBytes, line.length, 0, line.length);
    return all;
}

// Takes the file that whoever runs `ipatool` holds, unless somebody has it. It is let go in `end`, and by macOS when the app is gone.
- (bool)take_turn {
    if (_turn >= 0 || _lock.length == 0) return true;
    int file = open(_lock.fileSystemRepresentation, O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600);
    // Where there can be no such file, everybody looks out for themselves.
    if (file < 0) return true;
    if (flock(file, LOCK_EX | LOCK_NB) != 0) {
        bool taken = errno == EWOULDBLOCK;
        close(file);
        return !taken;
    }
    _turn = file;
    return true;
}

// Starts for somebody who had to wait, as soon as the other one is done.
- (void)go_on {
    if (_waits && [self take_turn]) [self start];
}

// Starts `ipatool`, and answers what it asks from the fields.
- (void)start {
    [self end];
    if (![self take_turn]) {
        _waits = true;
        [self work:true];
        return [self say:@"Waiting for a download that an agent or a terminal has started" badly:false];
    }
    int here = -1, there = -1;
    if (openpty(&here, &there, NULL, NULL, NULL) != 0) return [self ask:false saying:@"macOS gave no terminal to ipatool." badly:true];
    // No other program that the app starts meanwhile gets either end of it.
    fcntl(here, F_SETFD, FD_CLOEXEC);
    fcntl(there, F_SETFD, FD_CLOEXEC);
    // Nothing that is typed comes back.
    struct termios quiet;
    if (tcgetattr(there, &quiet) == 0) {
        quiet.c_lflag &= ~(tcflag_t)(ECHO | ECHOE | ECHOK | ECHONL);
        tcsetattr(there, TCSANOW, &quiet);
    }
    NSUInteger run = ++_run;
    _terminal = here;
    _open = 2;
    _ended = false;
    _account = nil;
    _asked = [NSMutableString new];
    _out = [NSMutableString new];
    _err = [NSMutableString new];
    NSPipe *out = NSPipe.pipe, *err = NSPipe.pipe;
    NSTask *task = [NSTask new];
    task.executableURL = [NSURL fileURLWithPath:_tool];
    task.arguments = @[ @"auth", @"login", @"--format", @"json" ];
    task.standardInput = [[NSFileHandle alloc] initWithFileDescriptor:there closeOnDealloc:YES];
    task.standardOutput = out;
    task.standardError = err;
    __weak LittmannDoor *door = self;
    for (NSPipe *pipe in @[ out, err ]) {
        bool is_error = pipe == err;
        pipe.fileHandleForReading.readabilityHandler = ^(NSFileHandle *from) {
            NSData *said = from.availableData;
            if (said.length == 0) from.readabilityHandler = nil;
            dispatch_async(dispatch_get_main_queue(), ^{ [door hear:said wrong:is_error run:run]; });
        };
    }
    task.terminationHandler = ^(NSTask *over) {
        (void)over;
        dispatch_async(dispatch_get_main_queue(), ^{ [door over:run]; });
    };
    _task = task;
    [self work:true];
    [self say:@"Signing in at Apple" badly:false];
    NSError *why = nil;
    if (![task launchAndReturnError:&why]) {
        out.fileHandleForReading.readabilityHandler = err.fileHandleForReading.readabilityHandler = nil;
        [self end];
        [self ask:false saying:[NSString stringWithFormat:@"ipatool did not start: %@", why.localizedDescription] badly:true];
    }
}

// Ends `ipatool`, if it runs, and lets others have their turn.
- (void)end {
    _run++;
    _waits = false;
    if (_turn >= 0) close(_turn);
    _turn = -1;
    NSTask *task = _task;
    _task = nil;
    if (_terminal >= 0) close(_terminal);
    _terminal = -1;
    if (!task || !task.running) return;
    [task terminate];
    // It keeps no work of anybody that could be lost.
    pid_t pid = task.processIdentifier;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC), dispatch_get_main_queue(), ^{
        if (task.running) kill(pid, SIGKILL);
    });
}

static NSString *text_of(NSData *data) { return [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] ?: [[NSString alloc] initWithData:data encoding:NSISOLatin1StringEncoding]; }

- (void)hear:(NSData *)said wrong:(bool)is_error run:(NSUInteger)run {
    if (run != _run) return;
    if (said.length == 0) {
        _open--;
        return [self settle];
    }
    NSMutableString *into = is_error ? _err : _out;
    if (into.length < kMostSaid) [into appendString:text_of(said)];
    if (!is_error) return [self read];
    [_asked appendString:text_of(said)];
    if (_asked.length > 4096) [_asked deleteCharactersInRange:NSMakeRange(0, _asked.length - 4096)];
    NSString *end = [_asked stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    bool name = [end hasSuffix:kAsksName], password = [end hasSuffix:kAsksPassword], code = [end hasSuffix:kAsksCode], again = [end hasSuffix:kAsksAgain];
    if (!name && !password && !code && !again) return;
    [_asked setString:@""];
    if (code || again) return [self ask:true saying:again ? @"Apple did not take that code. Try again." : @"" badly:again];
    if (![self type:name ? [_name.stringValue stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet] : _password.stringValue]) {
        [self end];
        return [self ask:false saying:name ? @"That is no Apple Account." : @"This password has something in it that nobody can type." badly:true];
    }
    if (password) _password.stringValue = @"";
}

// Looks at the lines that `ipatool` has printed: how far it is, and in the end whose account it is.
- (void)read {
    for (NSString *line in [_out componentsSeparatedByString:@"\n"]) {
        NSDictionary *said = [NSJSONSerialization JSONObjectWithData:[line dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil];
        if (![said isKindOfClass:NSDictionary.class]) continue;
        if ([said[@"message"] isKindOfClass:NSString.class] && !_wants_code) [self say:@"Signing in at Apple. The first time can take a few minutes." badly:false];
        if ([said[@"success"] isEqual:@YES]) _account = [said[@"email"] isKindOfClass:NSString.class] ? said[@"email"] : @"";
    }
}

- (void)over:(NSUInteger)run {
    if (run != _run) return;
    _ended = true;
    [self settle];
    // Something that it has started could keep its streams open for ever.
    __weak LittmannDoor *door = self;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC), dispatch_get_main_queue(), ^{ [door give_up:run]; });
}

- (void)give_up:(NSUInteger)run {
    if (run != _run) return;
    _open = 0;
    [self settle];
}

// Once it has ended and all that it said is here, somebody is signed in, or the app says why not.
- (void)settle {
    if (!_ended || _open > 0 || _state != DoorOpen) return;
    bool in = _task.terminationStatus == 0 && _account;
    _words = in ? _account : [NSString stringWithFormat:@"%@\n%@", _out, _err];
    if (in) return [self leave:DoorIn];
    [self end];
    _state = DoorRefused;
    littmann_mac_wake();
}

// The app says why it did not work, and somebody can try again.
- (void)refuse:(NSString *)why {
    if (_state != DoorRefused) return;
    _state = DoorOpen;
    _code.stringValue = @"";
    [self ask:false saying:why badly:true];
}

// For the tests: what somebody would do, and what they see.
- (bool)test:(uint64_t)what with:(NSString *)text {
    NSTextField *field = what == 1 ? _name : what == 2 ? _password : what == 3 ? _code : nil;
    if (field) {
        if (!field.enabled || field.hiddenOrHasHiddenAncestor) return false;
        field.stringValue = text;
        [self look];
        return true;
    }
    NSButton *button = what == 4 ? _go : _cancel;
    if (!button.enabled) return false;
    [button performClick:nil];
    return true;
}
- (NSString *)seen {
    NSMutableArray<NSString *> *out = [NSMutableArray arrayWithObjects:_title.stringValue, _says.stringValue, _go.title, _go.enabled ? @"ready" : @"", nil];
    return [out componentsJoinedByString:@"|"];
}
- (NSPanel *)sheet { return _sheet; }
@end

static LittmannDoor *g_door;

static NSString *string_at(const uint8_t *text, uint64_t len) { return [[NSString alloc] initWithBytes:text length:len encoding:NSUTF8StringEncoding] ?: @""; }

static uint64_t copy_to(NSString *text, uint8_t *into, uint64_t room) {
    NSData *data = [text dataUsingEncoding:NSUTF8StringEncoding];
    if (data.length > room) data = [data subdataWithRange:NSMakeRange(0, room)];
    memcpy(into, data.bytes, data.length);
    return data.length;
}

// Shows the sheet, in which the `ipatool` at `tool` asks its questions. Whoever runs that holds the file at `lock`.
void littmann_mac_open_door(const uint8_t *tool, uint64_t len, const uint8_t *lock, uint64_t lock_len) {
    @autoreleasepool {
        if (g_door.state == DoorOpen || g_door.state == DoorRefused) return;
        g_door = [[LittmannDoor alloc] initWithTool:string_at(tool, len) lock:string_at(lock, lock_len)];
        [g_door show];
    }
}

// How far that is: 0 when nobody signs in, 1 while somebody does, 2 when it has worked, and 3 when it has not and the app has to say
// why.
uint64_t littmann_mac_door(void) { return g_door.state; }

// Writes whose account it is to `into`, or what `ipatool` has said when it did not work. Answers the length of that.
uint64_t littmann_mac_door_words(uint8_t *into, uint64_t room) {
    @autoreleasepool { return copy_to(g_door.words ?: @"", into, room); }
}

// Says in the sheet why it did not work, so that somebody can try again.
void littmann_mac_refuse_at_door(const uint8_t *why, uint64_t len) {
    @autoreleasepool { [g_door refuse:string_at(why, len)]; }
}

// Closes the sheet, and ends `ipatool` with it.
void littmann_mac_close_door(void) {
    @autoreleasepool {
        if (g_door.state == DoorOpen || g_door.state == DoorRefused) [g_door leave:DoorClosed];
        g_door = nil;
    }
}

// Types `text` into the field 1, 2 or 3, or presses the button 4 or 5. Answers 1 when somebody could do that.
uint64_t littmann_mac_test_door(uint64_t what, const uint8_t *text, uint64_t len) {
    @autoreleasepool { return [g_door test:what with:string_at(text, len)] ? 1 : 0; }
}

// Writes what is in the sheet to `into`: its title, what it says, and its button. Answers the length of that.
uint64_t littmann_mac_test_door_says(uint8_t *into, uint64_t room) {
    @autoreleasepool { return copy_to(g_door ? [g_door seen] : @"", into, room); }
}
