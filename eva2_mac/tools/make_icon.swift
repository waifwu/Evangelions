// app/AppIcon.icns from the browser version's icon, in the shape of the Mac's icons:
//   swift tools/make_icon.swift ../eva2_psp/web/title/icon-512.png app/AppIcon.icns
import AppKit

let picture = NSImage(contentsOfFile: CommandLine.arguments[1])!, set = FileManager.default.temporaryDirectory.appendingPathComponent("eva2-\(getpid()).iconset")
try FileManager.default.createDirectory(at: set, withIntermediateDirectories: true)
for size in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let side = size * scale, unit = CGFloat(side) / 1024
        let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: side, pixelsHigh: side, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
        NSGraphicsContext.current!.imageInterpolation = .high
        let body = NSRect(x: 100 * unit, y: 100 * unit, width: 824 * unit, height: 824 * unit), shape = NSBezierPath(roundedRect: body, xRadius: 185 * unit, yRadius: 185 * unit)
        let shadow = NSShadow()
        shadow.shadowColor = .black.withAlphaComponent(0.3)
        shadow.shadowBlurRadius = 20 * unit
        shadow.shadowOffset = NSSize(width: 0, height: -10 * unit)
        NSGraphicsContext.saveGraphicsState()
        shadow.set()
        NSColor.black.setFill()
        shape.fill()
        NSGraphicsContext.restoreGraphicsState()
        shape.addClip()
        picture.draw(in: body)
        NSGraphicsContext.restoreGraphicsState()
        try rep.representation(using: .png, properties: [:])!.write(to: set.appendingPathComponent("icon_\(size)x\(size)\(scale == 2 ? "@2x" : "").png"))
    }
}
let tool = Process()
tool.executableURL = URL(fileURLWithPath: "/usr/bin/iconutil")
tool.arguments = ["-c", "icns", set.path, "-o", CommandLine.arguments[2]]
try tool.run()
tool.waitUntilExit()
try FileManager.default.removeItem(at: set)
exit(tool.terminationStatus)
