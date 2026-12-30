// A browser made of the WebKit of this Mac, which is the one that Safari uses, for `node site/check.mjs --in webkit`.
// Its windows lie under the picture of the desktop: they draw as if somebody looked at them, nobody sees them, and
// nothing takes the keyboard away from whoever works on this Mac. It reads a command on each line and answers on one.
import AppKit
import WebKit

/// A window that believes it is in front, wherever it is.
final class Below: NSWindow {
    override func constrainFrameRect(_ frame: NSRect, to screen: NSScreen?) -> NSRect { frame }
    override var canBecomeKey: Bool { true }
    override var isKeyWindow: Bool { true }
    override var isMainWindow: Bool { true }
}

@MainActor final class Page: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
    let window: Below, view: WKWebView
    var waiting: [(String?) -> Void] = []
    var gone = false
    /// The frame in the page that was opened last. It reports itself, because WebKit names it in no other way.
    var inner: WKFrameInfo?
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) { if !message.frameInfo.isMainFrame { inner = message.frameInfo } }

    init(width: Double, height: Double, scale: Double?, script: Bool, before: String) {
        let how = WKWebViewConfiguration()
        how.websiteDataStore = .nonPersistent()
        // As in Safari, where only what makes a sound waits for somebody to ask for it.
        how.mediaTypesRequiringUserActionForPlayback = .audio
        how.defaultWebpagePreferences.allowsContentJavaScript = script
        how.userContentController.addUserScript(WKUserScript(source: before, injectionTime: .atDocumentStart, forMainFrameOnly: false))
        how.userContentController.addUserScript(WKUserScript(source: "webkit.messageHandlers.frame.postMessage(0)", injectionTime: .atDocumentStart, forMainFrameOnly: false))
        view = WKWebView(frame: NSRect(x: 0, y: 0, width: width, height: height), configuration: how)
        let screen = NSScreen.screens.max { $0.frame.width < $1.frame.width }!.frame
        window = Below(contentRect: NSRect(x: screen.minX, y: screen.maxY - height, width: width, height: height), styleMask: .borderless, backing: .buffered, defer: false)
        super.init()
        view.navigationDelegate = self
        how.userContentController.add(self, name: "frame")
        // Nobody can see it, and it has to draw all the same.
        view.setValue(false, forKey: "windowOcclusionDetectionEnabled")
        if let scale { view.setValue(scale, forKey: "overrideDeviceScaleFactor") }
        // Everything plays, and nobody hears it.
        view.setValue(1, forKey: "pageMuted")
        window.isReleasedWhenClosed = false
        window.ignoresMouseEvents = true
        window.level = NSWindow.Level(Int(CGWindowLevelForKey(.desktopWindow)) - 1)
        window.collectionBehavior = [.stationary, .ignoresCycle]
        window.contentView = view
        window.orderBack(nil)
        window.makeFirstResponder(view)
    }

    func settle(_ error: String?) { let all = waiting; waiting = []; all.forEach { $0(error) } }
    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) { settle(nil) }
    func webView(_ view: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { settle(error.localizedDescription) }
    func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { settle(error.localizedDescription) }
    func webViewWebContentProcessDidTerminate(_ view: WKWebView) { gone = true; settle("the page crashed") }

    var clicks = 0
    func mouse(_ kind: String, _ x: Double, _ y: Double) {
        let at = view.convert(NSPoint(x: x, y: y), to: nil)
        func event(_ type: NSEvent.EventType, _ pressure: Float) -> NSEvent {
            NSEvent.mouseEvent(with: type, location: at, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil, eventNumber: clicks, clickCount: type == .mouseMoved ? 0 : 1, pressure: pressure)!
        }
        switch kind {
        case "down": clicks += 1; pressed = 1; view.mouseDown(with: event(.leftMouseDown, 1))
        case "up": pressed = 0; view.mouseUp(with: event(.leftMouseUp, 0))
        // Who follows the pointer is not the view itself, but the owner of its tracking area.
        default: (view.trackingAreas.first { $0.options.contains(.mouseMoved) }?.owner as? NSObject)?.perform(#selector(NSResponder.mouseMoved(with:)), with: event(.mouseMoved, 0))
        }
    }
    /// Calls `then` once the page has done what the mouse did.
    func afterMouse(_ then: @escaping @convention(block) () -> Void) {
        view.perform(NSSelectorFromString("_doAfterProcessingAllPendingMouseEvents:"), with: unsafeBitCast(then, to: AnyObject.self))
    }

    static let keys: [String: (UInt16, String)] = [
        "ArrowLeft": (123, "\u{F702}"), "ArrowRight": (124, "\u{F703}"), "ArrowDown": (125, "\u{F701}"), "ArrowUp": (126, "\u{F700}"),
        "Home": (115, "\u{F729}"), "End": (119, "\u{F72B}"), "Enter": (36, "\r"), "Escape": (53, "\u{1b}"), "Tab": (48, "\t"), " ": (49, " "), "/": (44, "/"),
        "a": (0, "a"), "b": (11, "b"), "c": (8, "c"), "d": (2, "d"), "e": (14, "e"), "f": (3, "f"), "g": (5, "g"), "h": (4, "h"), "i": (34, "i"), "j": (38, "j"),
        "k": (40, "k"), "l": (37, "l"), "m": (46, "m"), "n": (45, "n"), "o": (31, "o"), "p": (35, "p"), "q": (12, "q"), "r": (15, "r"), "s": (1, "s"), "t": (17, "t"),
        "u": (32, "u"), "v": (9, "v"), "w": (13, "w"), "x": (7, "x"), "y": (16, "y"), "z": (6, "z"),
    ]
    func key(_ name: String) -> Bool {
        guard let (code, text) = Page.keys[name] else { return false }
        for type in [NSEvent.EventType.keyDown, .keyUp] {
            let far: NSEvent.ModifierFlags = (115...126).contains(code) ? [.function, .numericPad] : []
            let event = NSEvent.keyEvent(with: type, location: .zero, modifierFlags: far, timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil, characters: text, charactersIgnoringModifiers: text, isARepeat: false, keyCode: code)!
            type == .keyDown ? view.keyDown(with: event) : view.keyUp(with: event)
        }
        return true
    }
}

@MainActor var pages: [Int: Page] = [:]
@MainActor var last = 0

@MainActor func answer(_ id: Any, _ value: Any?, error: String? = nil) {
    var out: [String: Any] = ["id": id]
    if let error { out["error"] = error } else { out["is"] = value ?? NSNull() }
    var line = try! JSONSerialization.data(withJSONObject: out)
    line.append(10)
    FileHandle.standardOutput.write(line)
}

@MainActor func perform(_ command: [String: Any]) {
    let id = command["id"]!, what = command["do"] as? String ?? ""
    func number(_ key: String) -> Double { (command[key] as? NSNumber)?.doubleValue ?? 0 }
    func word(_ key: String) -> String { command[key] as? String ?? "" }
    if what == "open" {
        last += 1
        let page = Page(width: number("width"), height: number("height"), scale: (command["scale"] as? NSNumber)?.doubleValue, script: command["script"] as? Bool ?? true, before: word("before"))
        pages[last] = page
        return answer(id, ["page": last, "window": page.window.windowNumber])
    }
    guard let page = pages[Int(number("page"))] else { return answer(id, nil, error: "there is no such page") }
    if page.gone { return answer(id, nil, error: "the page crashed") }
    switch what {
    case "go":
        page.waiting.append { error in answer(id, nil, error: error) }
        page.view.load(URLRequest(url: URL(string: word("url"))!, cachePolicy: .reloadIgnoringLocalCacheData))
    case "loaded":
        page.waiting.append { error in answer(id, nil, error: error) }
    case "run":
        let inside = command["inside"] as? Bool ?? false
        if inside && page.inner == nil { return answer(id, nil, error: "there is no frame in the page") }
        page.view.callAsyncJavaScript(word("code"), arguments: [:], in: inside ? page.inner : nil, in: .page) { result in
            switch result {
            case .success(let value): answer(id, value as? String)
            case .failure(let error): answer(id, nil, error: (error as NSError).userInfo["WKJavaScriptExceptionMessage"] as? String ?? error.localizedDescription)
            }
        }
    case "mouse":
        page.mouse(word("kind"), number("x"), number("y"))
        page.afterMouse { MainActor.assumeIsolated { answer(id, nil) } }
    case "key":
        page.key(word("key")) ? answer(id, nil) : answer(id, nil, error: "there is no key \(word("key"))")
    case "size":
        page.window.setFrame(NSRect(x: page.window.frame.minX, y: page.window.frame.maxY - number("height"), width: number("width"), height: number("height")), display: true)
        answer(id, nil)
    case "close":
        page.window.close()
        pages[Int(number("page"))] = nil
        answer(id, nil)
    default: answer(id, nil, error: "nothing is called \(what)")
    }
}

// WebKit asks the hardware which buttons are down. Whoever clicks somewhere else on this Mac would spoil the clicks in here.
nonisolated(unsafe) var pressed: UInt = 0
let hardware: @convention(block) (AnyObject) -> UInt = { _ in pressed }
method_setImplementation(class_getClassMethod(NSEvent.self, #selector(getter: NSEvent.pressedMouseButtons))!, imp_implementationWithBlock(hardware))

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
Thread.detachNewThread {
    while let line = readLine() {
        guard let command = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any] else { continue }
        DispatchQueue.main.async { MainActor.assumeIsolated { perform(command) } }
    }
    exit(0)
}
app.run()
