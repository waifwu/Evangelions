// draw_text.swift <width> <height> <font name> <size> <x> <baseline from top> <tracking> <text> <out.rgba>
// Draws one line of white text with a soft dark shadow on a clear picture and writes it as raw
// RGBA (alpha not multiplied in), top row first. Used for the title plates of added scenarios.
import Foundation
import CoreGraphics
import CoreText

let a = CommandLine.arguments
guard a.count == 10, let w = Int(a[1]), let h = Int(a[2]), let size = Double(a[4]), let x = Double(a[5]),
      let base = Double(a[6]), let track = Double(a[7]) else {
    FileHandle.standardError.write("usage: draw_text.swift w h font size x baseline tracking text out.rgba\n".data(using: .utf8)!)
    exit(2)
}
let font = CTFontCreateWithName(a[3] as CFString, CGFloat(size), nil)
let got = CTFontCopyPostScriptName(font) as String
if got != a[3] { FileHandle.standardError.write("font \(a[3]) not found (got \(got))\n".data(using: .utf8)!); exit(1) }
var data = [UInt8](repeating: 0, count: w * h * 4)
let space = CGColorSpaceCreateDeviceRGB()
data.withUnsafeMutableBytes { raw in
    let c = CGContext(data: raw.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: space,
                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    c.setShouldAntialias(true)
    c.setShouldSmoothFonts(false)
    let attrs: [NSAttributedString.Key: Any] = [
        NSAttributedString.Key(kCTFontAttributeName as String): font,
        NSAttributedString.Key(kCTForegroundColorAttributeName as String): CGColor(red: 1, green: 1, blue: 1, alpha: 1),
        NSAttributedString.Key(kCTKernAttributeName as String): track,
    ]
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: a[8], attributes: attrs))
    c.setShadow(offset: CGSize(width: 1, height: -1), blur: 1.5, color: CGColor(red: 0, green: 0, blue: 0, alpha: 0.9))
    c.textPosition = CGPoint(x: x, y: Double(h) - base)
    CTLineDraw(line, c)
    let b = CTLineGetBoundsWithOptions(line, .useGlyphPathBounds)
    print("ink x \(x + Double(b.minX)) to \(x + Double(b.maxX)), rows \(base - Double(b.maxY)) to \(base - Double(b.minY))")
}
for i in stride(from: 0, to: data.count, by: 4) {          // undo the premultiplication
    let al = Int(data[i + 3])
    if al > 0 && al < 255 { for k in 0..<3 { data[i + k] = UInt8(min(255, Int(data[i + k]) * 255 / al)) } }
}
try! Data(data).write(to: URL(fileURLWithPath: a[9]))
