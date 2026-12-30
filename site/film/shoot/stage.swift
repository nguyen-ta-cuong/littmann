// Films a window of the app while it does what a script says. The events go to the app over the socket of puppet.m,
// so the pointer and the keyboard of whoever sits at the Mac stay theirs, and the window can be behind others.
//
//   stage PID OUT.mov SCRIPT        run a script and film the window
//   stage PID -        SCRIPT        run a script without filming
//   stage PID info                   say where the window is
//
// SCRIPT is a file with one action on each line. Places are points from the window's top left corner.
//   size W H                how large the window is
//   place X Y               where the pointer is at first
//   move X Y [MS]           glide the pointer there
//   click X Y [MS]          glide there and click
//   down | up               press or release where the pointer is
//   scroll DY [MS]          turn the wheel
//   key NAME [cmd|shift|ctrl|alt ...]
//   type TEXT               one letter after the other
//   wait MS
//   mark NAME               note this moment in the log
//   sh COMMAND              run a command, for example to copy an archive
//   shot FILE.png           take a picture of the window
//
// Beside OUT.mov lies OUT.json with every place of the pointer, every click and every mark, in seconds
// from the first frame. The film has no pointer in it: whoever cuts it draws one.
import AppKit
import AVFoundation
import ScreenCaptureKit

setbuf(stdout, nil)
let args = CommandLine.arguments
guard args.count >= 3, let pid = pid_t(args[1]) else { print("usage: stage PID OUT|-|info SCRIPT"); exit(2) }

func fail(_ s: String) -> Never { FileHandle.standardError.write((s + "\n").data(using: .utf8)!); exit(1) }

let app = AXUIElementCreateApplication(pid)
func attribute(_ e: AXUIElement, _ n: String) -> AnyObject? { var v: AnyObject?; AXUIElementCopyAttributeValue(e, n as CFString, &v); return v }
guard let window = (attribute(app, kAXWindowsAttribute) as? [AXUIElement])?.first else { fail("no window for \(pid)") }

func frame() -> CGRect {
    var p = CGPoint.zero, s = CGSize.zero
    if let v = attribute(window, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
    if let v = attribute(window, kAXSizeAttribute) { AXValueGetValue(v as! AXValue, .cgSize, &s) }
    return CGRect(origin: p, size: s)
}
func put(origin: CGPoint) { var p = origin; AXUIElementSetAttributeValue(window, kAXPositionAttribute as CFString, AXValueCreate(.cgPoint, &p)!) }
func put(size: CGSize) { var s = size; AXUIElementSetAttributeValue(window, kAXSizeAttribute as CFString, AXValueCreate(.cgSize, &s)!) }

func windowID() -> CGWindowID {
    let list = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as? [[String: Any]] ?? []
    let mine = list.filter { ($0[kCGWindowOwnerPID as String] as? pid_t) == pid && ($0[kCGWindowLayer as String] as? Int) == 0 }
    let best = mine.max { a, b in
        func area(_ w: [String: Any]) -> CGFloat { let r = CGRect(dictionaryRepresentation: w[kCGWindowBounds as String] as! CFDictionary) ?? .zero; return r.width * r.height }
        return area(a) < area(b)
    }
    return best?[kCGWindowNumber as String] as? CGWindowID ?? 0
}

if args[2] == "info" { print("window \(windowID()) at \(frame())"); exit(0) }
guard args.count >= 4, let script = try? String(contentsOfFile: args[3], encoding: .utf8) else { fail("no script") }

final class Film: NSObject, SCStreamOutput, SCStreamDelegate {
    let writer: AVAssetWriter
    let input: AVAssetWriterInput
    var stream: SCStream?
    var first: CMTime?
    var firstHost = 0.0
    var frames = 0
    let queue = DispatchQueue(label: "film")

    init(url: URL, width: Int, height: Int) throws {
        try? FileManager.default.removeItem(at: url)
        writer = try AVAssetWriter(outputURL: url, fileType: .mov)
        input = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.hevc, AVVideoWidthKey: width, AVVideoHeightKey: height,
            AVVideoColorPropertiesKey: [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2, AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2, AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2],
            AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 90_000_000, AVVideoMaxKeyFrameIntervalKey: 30, AVVideoExpectedSourceFrameRateKey: 60],
        ])
        input.expectsMediaDataInRealTime = true
        writer.add(input)
    }
    func start(_ filter: SCContentFilter, _ config: SCStreamConfiguration) async throws {
        writer.startWriting()
        let s = SCStream(filter: filter, configuration: config, delegate: self)
        try s.addStreamOutput(self, type: .screen, sampleHandlerQueue: queue)
        stream = s
        try await s.startCapture()
    }
    func stream(_ stream: SCStream, didOutputSampleBuffer b: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .screen, b.isValid, let info = CMSampleBufferGetSampleAttachmentsArray(b, createIfNecessary: false) as? [[SCStreamFrameInfo: Any]],
              let raw = info.first?[.status] as? Int, SCFrameStatus(rawValue: raw) == .complete else { return }
        let t = b.presentationTimeStamp
        if first == nil { first = t; firstHost = t.seconds; writer.startSession(atSourceTime: t) }
        if input.isReadyForMoreMediaData { input.append(b); frames += 1 }
    }
    func stream(_ stream: SCStream, didStopWithError error: Error) { print("film stopped: \(error)") }
    func stop() async {
        try? await stream?.stopCapture()
        queue.sync {}
        input.markAsFinished()
        await writer.finishWriting()
    }
}

/// macOS composes a display only as often as something changes on it, and a window that is covered does not count. This dot of two
/// points in a corner changes all the time, so that the film gets its 60 pictures in a second.
final class Dot: NSView {
    private var on = false
    static func show(besides window: CGRect) {
        guard let first = NSScreen.screens.first else { return }
        let middle = NSPoint(x: window.midX, y: first.frame.maxY - window.midY)
        let screen = NSScreen.screens.first { $0.frame.contains(middle) } ?? first
        NSApplication.shared.setActivationPolicy(.accessory)
        let panel = NSPanel(contentRect: NSRect(x: screen.frame.minX, y: screen.frame.minY, width: 2, height: 2), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        let dot = Dot(frame: NSRect(x: 0, y: 0, width: 2, height: 2))
        dot.wantsLayer = true
        panel.contentView = dot
        panel.level = .screenSaver
        panel.ignoresMouseEvents = true
        panel.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
        panel.orderFrontRegardless()
        dot.displayLink(target: dot, selector: #selector(change)).add(to: .main, forMode: .common)
        kept = panel
    }
    private static var kept: NSPanel?
    @objc private func change() { on.toggle(); layer?.backgroundColor = CGColor(gray: on ? 0.10 : 0.12, alpha: 1) }
}

let host = { CMClockGetTime(CMClockGetHostTimeClock()).seconds }
struct Entry { var t: Double; var kind: String; var x: Double; var y: Double; var name: String }
var log: [Entry] = []
var here = CGPoint.zero

func note(_ kind: String, _ name: String = "") { let f = frame(); log.append(Entry(t: host(), kind: kind, x: here.x - f.minX, y: here.y - f.minY, name: name)) }

let socketFD = socket(AF_UNIX, SOCK_DGRAM, 0)
func tell(_ line: String) {
    var a = sockaddr_un(); a.sun_family = sa_family_t(AF_UNIX)
    let path = ProcessInfo.processInfo.environment["PUPPET"] ?? "puppet.sock"
    withUnsafeMutableBytes(of: &a.sun_path) { p in path.utf8CString.withUnsafeBytes { p.copyMemory(from: UnsafeRawBufferPointer(rebasing: $0[0..<min($0.count, p.count)])) } }
    _ = line.withCString { c in withUnsafePointer(to: &a) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { sendto(socketFD, c, strlen(c), 0, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } } }
}
func post(_ type: CGEventType, _ at: CGPoint, _ clicks: Int64 = 1) {
    let f = home, x = at.x - f.minX, y = at.y - f.minY
    switch type {
    case .leftMouseDown: tell("d \(x) \(y) \(clicks)")
    case .leftMouseUp: tell("u \(x) \(y)")
    case .leftMouseDragged: tell("g \(x) \(y)")
    default: tell("m \(x) \(y)")
    }
}
var home = CGRect.zero
var pressed = false
var interrupted = false

/// A hand speeds up, slows down, and does not move in a straight line.
func glide(to: CGPoint, ms: Double) async {
    let from = here, d = hypot(to.x - from.x, to.y - from.y)
    if d < 0.5 { return }
    let took = ms > 0 ? ms / 1000 : min(0.95, 0.28 + d / 1500)
    let bow = min(d * 0.07, 34) * ((Int(from.x + to.y) % 2 == 0) ? 1 : -1)
    let n = CGPoint(x: -(to.y - from.y) / d, y: (to.x - from.x) / d)
    let start = host()
    while true {
        let u = min(1, (host() - start) / took)
        let e = u < 0.5 ? 8 * u * u * u * u : 1 - pow(-2 * u + 2, 4) / 2
        let b = sin(.pi * e) * bow
        here = CGPoint(x: from.x + (to.x - from.x) * e + n.x * b, y: from.y + (to.y - from.y) * e + n.y * b)
        post(pressed ? .leftMouseDragged : .mouseMoved, here)
        note("p")
        if u >= 1 { break }
        try? await Task.sleep(nanoseconds: 8_000_000)
    }
}

let codes: [String: CGKeyCode] = ["return": 36, "tab": 48, "space": 49, "delete": 51, "escape": 53, "left": 123, "right": 124, "down": 125, "up": 126, "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "a": 0, "s": 1, "d": 2, "f": 3, "g": 5, "h": 4, "i": 34, "o": 31, "r": 15, "w": 13, "q": 12, "c": 8, "v": 9, "z": 6]
func press(_ name: String, _ mods: [String]) {
    guard let code = codes[name] else { print("no key \(name)"); return }
    var flags = CGEventFlags()
    for m in mods { switch m { case "cmd": flags.insert(.maskCommand); case "shift": flags.insert(.maskShift); case "ctrl": flags.insert(.maskControl); default: flags.insert(.maskAlternate) } }
    for down in [true, false] { if down { tell("k \(code) \(flags.rawValue) \(["return": "\r", "escape": "\u{1b}", "delete": "\u{7f}", "space": "SPACE", "tab": "\t", "left": "\u{f702}", "right": "\u{f703}", "up": "\u{f700}", "down": "\u{f701}"][name] ?? name)") } }
}
func type(_ c: Character) { tell("k \(codes[String(c).lowercased()] ?? 0) 0 \(c == " " ? "SPACE" : String(c))") }

func main() async {
    home = frame()
    let lines = script.split(separator: "\n").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty && !$0.hasPrefix("#") }
    // Where the window goes comes before the film.
    var rest = lines[...]
    while let l = rest.first, l.hasPrefix("size ") || l.hasPrefix("at ") || l.hasPrefix("place ") {
        let n = l.split(separator: " ").dropFirst().compactMap { Double($0) }
        if l.hasPrefix("size ") { put(size: CGSize(width: n[0], height: n[1])) } else if l.hasPrefix("at ") { put(origin: CGPoint(x: n[0], y: n[1])) } else { let f = frame(); home = f; here = CGPoint(x: f.minX + n[0], y: f.minY + n[1]); post(.mouseMoved, here) }
        rest = rest.dropFirst()
        try? await Task.sleep(nanoseconds: 250_000_000)
    }
    let f0 = frame()
    home = f0
    if here == .zero { here = CGPoint(x: f0.midX, y: f0.maxY + 60) }
    var film: Film?
    if args[2] != "-" {
        do {
            let content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
            let id = windowID()
            guard let w = content.windows.first(where: { $0.windowID == id }) else { fail("the window cannot be filmed") }
            let c = SCStreamConfiguration()
            c.width = Int(f0.width * 2); c.height = Int(f0.height * 2)
            c.minimumFrameInterval = CMTime(value: 1, timescale: 60)
            c.showsCursor = false
            c.pixelFormat = kCVPixelFormatType_32BGRA
            c.colorSpaceName = CGColorSpace.sRGB
            c.ignoreShadowsSingleWindow = true
            c.backgroundColor = .clear
            c.queueDepth = 8
            let one = try Film(url: URL(fileURLWithPath: args[2]), width: c.width, height: c.height)
            try await one.start(SCContentFilter(desktopIndependentWindow: w), c)
            film = one
            await MainActor.run { Dot.show(besides: f0) }
            for _ in 0..<200 where one.first == nil { try? await Task.sleep(nanoseconds: 10_000_000) }
        } catch { fail("cannot film: \(error)") }
    }
    note("p")
    for l in rest {
        if interrupted { break }
        let p = l.split(separator: " ", maxSplits: 1).map(String.init)
        let tail = p.count > 1 ? p[1] : ""
        let n = tail.split(separator: " ").compactMap { Double($0) }
        let f = frame()
        switch p[0] {
        case "move": await glide(to: CGPoint(x: f.minX + n[0], y: f.minY + n[1]), ms: n.count > 2 ? n[2] : 0)
        case "click":
            if n.count >= 2 { await glide(to: CGPoint(x: f.minX + n[0], y: f.minY + n[1]), ms: n.count > 2 ? n[2] : 0) }
            try? await Task.sleep(nanoseconds: 110_000_000)
            if interrupted { break }
            note("click"); post(.leftMouseDown, here)
            try? await Task.sleep(nanoseconds: 70_000_000)
            post(.leftMouseUp, here); note("release")
        case "down": pressed = true; note("click"); post(.leftMouseDown, here)
        case "up": pressed = false; post(.leftMouseUp, here); note("release")
        case "scroll":
            let ms = n.count > 1 ? n[1] : 500, steps = max(1, Int(ms / 12))
            var done = 0.0
            for i in 1...steps {
                let u = Double(i) / Double(steps), e = u < 0.5 ? 2 * u * u : 1 - pow(-2 * u + 2, 2) / 2
                let d = (n[0] * e - done).rounded(); done += d
                tell("s \(here.x - home.minX) \(here.y - home.minY) \(d)")
                try? await Task.sleep(nanoseconds: 12_000_000)
            }
            note("p")
        case "key": let k = tail.split(separator: " ").map(String.init); note("key", tail); press(k[0], Array(k.dropFirst()))
        case "type": for c in tail { note("key", String(c)); type(c); try? await Task.sleep(nanoseconds: UInt64(65_000_000 + (c.asciiValue.map { UInt64($0) % 5 } ?? 0) * 9_000_000)) }
        case "wait": try? await Task.sleep(nanoseconds: UInt64(n[0] * 1_000_000))
        case "mark": note("mark", tail)
        case "sh": let t = Process(); t.executableURL = URL(fileURLWithPath: "/bin/sh"); t.arguments = ["-c", tail]; try? t.run(); t.waitUntilExit(); note("mark", "sh")
        case "shot":
            let t = Process(); t.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture"); t.arguments = ["-o", "-x", "-l", "\(windowID())", tail]; try? t.run(); t.waitUntilExit()
        default: print("what is \(l)?")
        }
    }
    try? await Task.sleep(nanoseconds: 200_000_000)
    if let film {
        await film.stop()
        let zero = film.firstHost
        let rows = log.map { e in "{\"t\":\(String(format: "%.4f", e.t - zero)),\"k\":\"\(e.kind)\",\"x\":\(String(format: "%.1f", e.x)),\"y\":\(String(format: "%.1f", e.y))\(e.name.isEmpty ? "" : ",\"n\":\"\(e.name.replacingOccurrences(of: "\"", with: "'"))\"")}" }
        let out = args[2].replacingOccurrences(of: ".mov", with: ".json")
        try? "{\"w\":\(f0.width),\"h\":\(f0.height),\"log\":[\n\(rows.joined(separator: ",\n"))\n]}\n".write(toFile: out, atomically: true, encoding: .utf8)
        print("\(args[2]): \(film.frames) frames in \(String(format: "%.1f", host() - zero)) s, window \(Int(f0.width))x\(Int(f0.height))\(interrupted ? ", INTERRUPTED" : "")")
    }
    exit(interrupted ? 3 : 0)
}
Task { await main() }
RunLoop.main.run()
