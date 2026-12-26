// Draws single characters of an installed outline font for tools/build_hd_font.py.
//
//   swiftc -O tools/glyph_raster.swift -o <program>
//
// Reads one request a line and answers in order:
//   B <font> <code>                                       the outline's box and advance at 1000 units an em,
//                                                         "x0 y0 x1 y1 advance", or "none"
//   R <font> <code> <sx> <sy> <tx> <ty> <bold> <w> <h>    w * h grey bytes, top row first: the outline scaled
//                                                         by (sx, sy), moved to (tx, ty) from the bottom left,
//                                                         with a line of width <bold> pixels drawn along it
import CoreGraphics
import CoreText
import Foundation

var fonts: [String: CTFont] = [:]

func font(_ name: String) -> CTFont {
    if let known = fonts[name] { return known }
    let made = CTFontCreateWithName(name as CFString, 1000, nil)
    // Core Text hands back another font when it has none of this name.
    guard CTFontCopyPostScriptName(made) as String == name else {
        FileHandle.standardError.write("no font called \(name)\n".data(using: .utf8)!)
        exit(1)
    }
    fonts[name] = made
    return made
}

func outline(_ name: String, _ code: UInt32) -> (path: CGPath, advance: Double)? {
    var units = Array(String(UnicodeScalar(code)!).utf16)
    var glyphs = [CGGlyph](repeating: 0, count: units.count)
    guard CTFontGetGlyphsForCharacters(font(name), &units, &glyphs, units.count), glyphs[0] != 0 else { return nil }
    var advance = CGSize()
    CTFontGetAdvancesForGlyphs(font(name), .horizontal, glyphs, &advance, 1)
    return (CTFontCreatePathForGlyph(font(name), glyphs[0], nil) ?? CGMutablePath(), Double(advance.width))
}

let out = FileHandle.standardOutput
while let line = readLine() {
    let word = line.split(separator: " ").map(String.init)
    let found = outline(word[1], UInt32(word[2])!)
    if word[0] == "B" {
        var answer = "none\n"
        if let found {
            let box = found.path.boundingBoxOfPath
            answer = box.isNull ? "0 0 0 0 \(found.advance)\n" : "\(box.minX) \(box.minY) \(box.maxX) \(box.maxY) \(found.advance)\n"
        }
        out.write(answer.data(using: .utf8)!)
        continue
    }
    let v = word[3...7].map { CGFloat(Double($0)!) }, w = Int(word[8])!, h = Int(word[9])!
    var pixels = [UInt8](repeating: 0, count: w * h)
    pixels.withUnsafeMutableBytes { memory in
        let context = CGContext(data: memory.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w,
                                space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
        context.setShouldAntialias(true)
        context.setFillColor(gray: 1, alpha: 1)
        context.setStrokeColor(gray: 1, alpha: 1)
        var place = CGAffineTransform(a: v[0], b: 0, c: 0, d: v[1], tx: v[2], ty: v[3])
        guard let found, let path = found.path.copy(using: &place) else { return }
        context.addPath(path)
        context.fillPath()
        if v[4] > 0 {
            context.setLineWidth(v[4])
            context.setLineJoin(.miter)
            context.addPath(path)
            context.strokePath()
        }
    }
    out.write(Data(pixels))
}
