import AppKit
// icon APP OUT.png SIZE [light|dark]
let a = CommandLine.arguments, side = CGFloat(Double(a[3])!)
let look = NSAppearance(named: a.count > 4 && a[4] == "dark" ? .darkAqua : .aqua)!
let icon = NSWorkspace.shared.icon(forFile: a[1])
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(side), pixelsHigh: Int(side), bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
NSGraphicsContext.current?.imageInterpolation = .high
look.performAsCurrentDrawingAppearance { icon.draw(in: NSRect(x: 0, y: 0, width: side, height: side), from: .zero, operation: .copy, fraction: 1) }
NSGraphicsContext.restoreGraphicsState()
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]))
