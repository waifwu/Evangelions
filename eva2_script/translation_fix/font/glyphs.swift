// glyphs.swift <font file> <cell width> <cell height> <em width> <em height> <baseline row> <supersample> <out>
// Draws the characters 0x21...0x7E of a font file, each into a cell of <cell width> x <cell height>
// pixels drawn <supersample> times larger, with separate horizontal and vertical em sizes, and writes
// the grey values (one byte a sample, rows from the top) of the 94 cells one after another.
// The baseline row is the number of rows above the baseline. 0x5C is drawn as the yen sign, which
// is what that code shows in the game's Japanese fonts.
import Foundation
import CoreText
import CoreGraphics

let a = CommandLine.arguments
guard a.count == 9 else { FileHandle.standardError.write("usage: see top of file\n".data(using: .utf8)!); exit(2) }
let cellW = Int(a[2])!, cellH = Int(a[3])!
let emX = Double(a[4])!, emY = Double(a[5])!, base = Double(a[6])!, ss = Int(a[7])!
guard let provider = CGDataProvider(url: URL(fileURLWithPath: a[1]) as CFURL), let cg = CGFont(provider) else {
    FileHandle.standardError.write("cannot read font\n".data(using: .utf8)!); exit(1)
}
let font = CTFontCreateWithGraphicsFont(cg, 1000, nil, nil)        // 1000 units to the em
let W = cellW * ss, H = cellH * ss
var out = Data()
var info = ""
var moved = ""
for code in 0x21...0x7E {
    var ch: [UniChar] = [UniChar(code == 0x5C ? 0xA5 : code)]
    var g: [CGGlyph] = [0]
    CTFontGetGlyphsForCharacters(font, &ch, &g, 1)
    var adv = CGSize.zero
    CTFontGetAdvancesForGlyphs(font, .horizontal, &g, &adv, 1)
    let sx = emX / 1000 * Double(ss), sy = emY / 1000 * Double(ss)
    let left = (Double(cellW) - Double(adv.width) / 1000 * emX) / 2 * Double(ss)
    // a glyph taller than the cell (brackets, the bar) is moved, and if need be shrunk, to fit it
    var box = CGRect.zero
    CTFontGetBoundingRectsForGlyphs(font, .horizontal, &g, &box, 1)
    var fitY = 1.0, moveY = 0.0
    let tall = Double(box.height) / 1000 * emY
    if tall > Double(cellH) { fitY = Double(cellH) / tall }
    let top = base - Double(box.maxY) / 1000 * emY * fitY, bottom = base - Double(box.minY) / 1000 * emY * fitY
    if top < 0 { moveY = top } else if bottom > Double(cellH) { moveY = bottom - Double(cellH) }
    if fitY != 1 || moveY != 0 { moved += String(UnicodeScalar(UInt8(code))) }
    var t = CGAffineTransform(a: CGFloat(sx), b: 0, c: 0, d: CGFloat(sy * fitY), tx: CGFloat(left), ty: CGFloat((Double(cellH) - base + moveY) * Double(ss)))
    var buf = [UInt8](repeating: 0, count: W * H)
    buf.withUnsafeMutableBytes { p in
        let ctx = CGContext(data: p.baseAddress, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W,
                            space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
        ctx.setFillColor(gray: 1, alpha: 1)
        ctx.setShouldAntialias(true)
        if let path = CTFontCreatePathForGlyph(font, g[0], &t) {
            ctx.addPath(path)
            ctx.fillPath()
        }
    }
    out.append(contentsOf: buf)
    info += "\(code) \(g[0]) \(adv.width)\n"
}
try! out.write(to: URL(fileURLWithPath: a[8]))
print("units/em \(CTFontGetUnitsPerEm(font)) cap \(CTFontGetCapHeight(font)) x \(CTFontGetXHeight(font)) ascent \(CTFontGetAscent(font)) descent \(CTFontGetDescent(font))")
print("moved or shrunk to fit the cell: \(moved.isEmpty ? "none" : moved)")
