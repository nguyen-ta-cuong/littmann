// All of Littmann that goes online: it asks littmann.dev which version is the latest, and fetches that
// one. It talks to no other server and follows no way to one, keeps no cookie, and says nothing about the user, their
// apps or this Mac. Asking and fetching wait for the server, so they are for a worker and never for the main thread. Each
// has a turn, a number that is higher than all before it, so that nothing begins that was stopped already.
#import <CommonCrypto/CommonDigest.h>
#import <Foundation/Foundation.h>
#import <Security/Security.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static NSString *const HOST = @"littmann.dev";

// The turn of the file that is on its way, how much of it is here, and up to which turn nobody wants anything anymore.
static _Atomic uint64_t g_turn, g_loaded, g_stopped;

static bool is_over(uint64_t turn) { return atomic_load(&g_stopped) >= turn; }

// Takes one answer, into memory or into a file, and refuses whatever is not what was asked for.
@interface LittmannFetch : NSObject <NSURLSessionDataDelegate> {
  @public
    NSMutableData *text;
    FILE *file;
    uint64_t turn, most, got;
    CC_SHA256_CTX hash;
    bool good;
    dispatch_semaphore_t done;
}
@end

@implementation LittmannFetch
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveResponse:(NSURLResponse *)response completionHandler:(void (^)(NSURLSessionResponseDisposition))answer {
    (void)session; (void)task;
    NSHTTPURLResponse *said = [response isKindOfClass:NSHTTPURLResponse.class] ? (NSHTTPURLResponse *)response : nil;
    good = said.statusCode == 200 && (response.expectedContentLength < 0 || (uint64_t)response.expectedContentLength <= most);
    answer(good ? NSURLSessionResponseAllow : NSURLSessionResponseCancel);
}
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveData:(NSData *)data {
    (void)session;
    got += data.length;
    if (got > most) good = false;
    if (good && file) {
        __block bool wrote = true;
        [data enumerateByteRangesUsingBlock:^(const void *bytes, NSRange range, BOOL *stop) {
            CC_SHA256_Update(&self->hash, bytes, (CC_LONG)range.length);
            if (fwrite(bytes, 1, range.length, self->file) != range.length) { wrote = false; *stop = YES; }
        }];
        good = wrote;
        if (atomic_load(&g_turn) == turn) atomic_store(&g_loaded, got);
    } else if (good) {
        [text appendData:data];
    }
    if (!good) [task cancel];
}
// Another address could be anybody's.
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task willPerformHTTPRedirection:(NSHTTPURLResponse *)response newRequest:(NSURLRequest *)request completionHandler:(void (^)(NSURLRequest *))answer {
    (void)session; (void)task; (void)response; (void)request;
    answer(nil);
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task didCompleteWithError:(NSError *)error {
    (void)session; (void)task;
    if (error) good = false;
    dispatch_semaphore_signal(done);
}
@end

// Gets what is at `address` for `fetch`, within so many seconds.
static bool get(NSString *address, LittmannFetch *fetch, NSTimeInterval seconds) {
    if (is_over(fetch->turn)) return false;
    NSURL *url = [NSURL URLWithString:address];
    if (![url.scheme isEqualToString:@"https"] || ![url.host isEqualToString:HOST] || url.port || url.user || url.password) return false;
    NSURLSessionConfiguration *how = NSURLSessionConfiguration.ephemeralSessionConfiguration;
    how.HTTPCookieStorage = nil;
    how.HTTPShouldSetCookies = NO;
    how.URLCredentialStorage = nil;
    how.URLCache = nil;
    how.TLSMinimumSupportedProtocolVersion = tls_protocol_version_TLSv12;
    how.timeoutIntervalForRequest = 20;
    how.timeoutIntervalForResource = seconds;
    // By itself, macOS would say which languages the user speaks, and which versions of the app and of macOS this is.
    how.HTTPAdditionalHeaders = @{ @"User-Agent" : @"Littmann", @"Accept-Language" : @"en" };
    NSOperationQueue *queue = [NSOperationQueue new];
    queue.maxConcurrentOperationCount = 1;
    fetch->done = dispatch_semaphore_create(0);
    NSURLSession *session = [NSURLSession sessionWithConfiguration:how delegate:fetch delegateQueue:queue];
    NSURLSessionDataTask *task = [session dataTaskWithURL:url];
    [task resume];
    while (dispatch_semaphore_wait(fetch->done, dispatch_time(DISPATCH_TIME_NOW, 200 * (int64_t)NSEC_PER_MSEC)) != 0) {
        if (is_over(fetch->turn)) [task cancel];
    }
    [session finishTasksAndInvalidate];
    return fetch->good && !is_over(fetch->turn);
}

static NSString *string_of(const uint8_t *bytes, uint64_t len) { return [[NSString alloc] initWithBytes:bytes length:len encoding:NSUTF8StringEncoding]; }

// Copies `text` to `into`, and answers its length, or 0 when it is longer than `room`.
static uint64_t hand_over(NSString *text, uint8_t *into, uint64_t room) {
    NSData *bytes = [text dataUsingEncoding:NSUTF8StringEncoding];
    if (bytes.length == 0 || bytes.length > room) return 0;
    memcpy(into, bytes.bytes, bytes.length);
    return bytes.length;
}

// Writes the text at `address` to `into`, and answers its length. 0 means that there is no answer, or no short one.
uint64_t littmann_update_ask(uint64_t turn, const uint8_t *address, uint64_t len, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        LittmannFetch *fetch = [LittmannFetch new];
        fetch->text = [NSMutableData data];
        fetch->turn = turn;
        fetch->most = room;
        if (!get(string_of(address, len), fetch, 30)) return 0;
        memcpy(into, fetch->text.bytes, fetch->text.length);
        return fetch->text.length;
    }
}

// Fetches the file at `address`, which has `bytes` bytes, to a new one at `path`. Writes its SHA-256 to `into`, as 64 letters
// and digits, and answers how many those are, or 0 when it did not come as a whole.
uint64_t littmann_update_load(uint64_t turn, const uint8_t *address, uint64_t len, const uint8_t *path, uint64_t path_len, uint64_t bytes, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        LittmannFetch *fetch = [LittmannFetch new];
        fetch->turn = turn;
        fetch->most = bytes;
        CC_SHA256_Init(&fetch->hash);
        atomic_store(&g_turn, turn);
        atomic_store(&g_loaded, 0);
        fetch->file = fopen(string_of(path, path_len).fileSystemRepresentation, "wbx");
        if (!fetch->file) return 0;
        bool good = get(string_of(address, len), fetch, 1800) && fetch->got == bytes;
        good = fclose(fetch->file) == 0 && good;
        if (!good) return 0;
        unsigned char digest[CC_SHA256_DIGEST_LENGTH];
        CC_SHA256_Final(digest, &fetch->hash);
        NSMutableString *hex = [NSMutableString string];
        for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) [hex appendFormat:@"%02x", digest[i]];
        return hand_over(hex, into, room);
    }
}

uint64_t littmann_update_loaded(void) { return atomic_load(&g_loaded); }

// Ends everything up to this turn, also what has not begun.
void littmann_update_stop(uint64_t turn) {
    uint64_t was = atomic_load(&g_stopped);
    while (was < turn && !atomic_compare_exchange_weak(&g_stopped, &was, turn)) {}
}

// The team that signed this very program, by Apple's id for it, or nil when none did: one that somebody built on their own
// Mac has a signature without a name.
static NSString *own_team(void) {
    SecCodeRef me = NULL;
    SecStaticCodeRef there = NULL;
    CFDictionaryRef said = NULL;
    NSString *team = nil;
    if (SecCodeCopySelf(kSecCSDefaultFlags, &me) == errSecSuccess && SecCodeCopyStaticCode(me, kSecCSDefaultFlags, &there) == errSecSuccess &&
        SecCodeCopySigningInformation(there, kSecCSSigningInformation, &said) == errSecSuccess) {
        team = [((__bridge NSDictionary *)said)[(__bridge NSString *)kSecCodeInfoTeamIdentifier] copy];
    }
    if (said) CFRelease(said);
    if (there) CFRelease(there);
    if (me) CFRelease(me);
    NSCharacterSet *odd = [[NSCharacterSet characterSetWithCharactersInString:@"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"] invertedSet];
    return team.length == 10 && [team rangeOfCharacterFromSet:odd].location == NSNotFound ? team : nil;
}

// Whether the maker of this program signed what is at `path`, with everything in it, and Apple has looked at it: a disk image,
// or with an `id` the app that has that. This alone decides which file may take the place of this app.
uint64_t littmann_update_is_ours(const uint8_t *path, uint64_t len, const uint8_t *id, uint64_t id_len) {
    @autoreleasepool {
        NSString *team = own_team(), *name = string_of(path, len), *bundle = id_len > 0 ? string_of(id, id_len) : nil;
        if (!team || name.length == 0 || (id_len > 0 && bundle.length == 0)) return 0;
        // "Developer ID" is the kind of certificate for apps outside of the App Store.
        NSString *rule = [NSString stringWithFormat:@"%@anchor apple generic and notarized and certificate 1[field.1.2.840.113635.100.6.2.6] exists and certificate leaf[field.1.2.840.113635.100.6.1.13] exists and certificate leaf[subject.OU] = \"%@\"",
                                                    bundle ? [NSString stringWithFormat:@"identifier \"%@\" and ", bundle] : @"", team];
        SecRequirementRef must = NULL;
        SecStaticCodeRef code = NULL;
        bool good = SecRequirementCreateWithString((__bridge CFStringRef)rule, kSecCSDefaultFlags, &must) == errSecSuccess &&
                    SecStaticCodeCreateWithPath((__bridge CFURLRef)[NSURL fileURLWithPath:name], kSecCSDefaultFlags, &code) == errSecSuccess &&
                    SecStaticCodeCheckValidity(code, kSecCSCheckAllArchitectures | kSecCSCheckNestedCode | kSecCSStrictValidate | kSecCSNoNetworkAccess, must) == errSecSuccess;
        if (must) CFRelease(must);
        if (code) CFRelease(code);
        return good ? 1 : 0;
    }
}

// Where this app is.
uint64_t littmann_update_home(uint8_t *into, uint64_t room) {
    @autoreleasepool { return hand_over(NSBundle.mainBundle.bundleURL.URLByResolvingSymlinksInPath.path, into, room); }
}

// Whether something else can take the place of what is at `path`.
uint64_t littmann_update_may_replace(const uint8_t *path, uint64_t len) {
    @autoreleasepool {
        NSString *name = string_of(path, len), *folder = name.stringByDeletingLastPathComponent;
        return folder.length > 0 && access(name.fileSystemRepresentation, W_OK) == 0 && access(folder.fileSystemRepresentation, W_OK) == 0 ? 1 : 0;
    }
}

// Makes an empty folder on the same disk as `path`, from which something can take its place in one step.
uint64_t littmann_update_room(const uint8_t *path, uint64_t len, uint8_t *into, uint64_t room) {
    @autoreleasepool {
        NSURL *there = [NSURL fileURLWithPath:string_of(path, len)];
        NSURL *folder = [NSFileManager.defaultManager URLForDirectory:NSItemReplacementDirectory inDomain:NSUserDomainMask appropriateForURL:there create:YES error:nil];
        return hand_over(folder.path, into, room);
    }
}

// The version of macOS: 27002 for 27.2.
uint64_t littmann_update_system(void) {
    NSOperatingSystemVersion v = NSProcessInfo.processInfo.operatingSystemVersion;
    return (uint64_t)v.majorVersion * 1000 + (uint64_t)v.minorVersion;
}

// Has the app at `path` opened as soon as this process has ended, with the file at `with` if there is one. When it does not
// end within half a minute, it is still there, and only comes to the front.
uint64_t littmann_update_reopen(const uint8_t *path, uint64_t len, const uint8_t *with, uint64_t with_len) {
    @autoreleasepool {
        NSTask *task = [NSTask new];
        task.executableURL = [NSURL fileURLWithPath:@"/bin/sh"];
        NSString *script = @"n=0; while /bin/kill -0 \"$1\" 2>/dev/null; do [ $n -lt 300 ] || exec /usr/bin/open \"$2\"; /bin/sleep 0.1; n=$((n+1)); done\n"
                            "if [ -n \"$3\" ]; then exec /usr/bin/open -n \"$2\" --args \"$3\"; else exec /usr/bin/open -n \"$2\"; fi";
        task.arguments = @[ @"-c", script, @"littmann", [NSString stringWithFormat:@"%d", NSProcessInfo.processInfo.processIdentifier], string_of(path, len), with_len > 0 ? string_of(with, with_len) : @"" ];
        task.standardInput = NSFileHandle.fileHandleWithNullDevice;
        task.standardOutput = NSFileHandle.fileHandleWithNullDevice;
        task.standardError = NSFileHandle.fileHandleWithNullDevice;
        return [task launchAndReturnError:nil] ? 1 : 0;
    }
}
