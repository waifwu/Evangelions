import AppKit
import CoreText

/// The player's keys on the buttons that are pictures: the pulse check, and the buttons in front of a word on the Status
/// pages and in the store. Drawn as web/controls.js draws them (putSigns, putLabels), where the reasons are given.
enum KeyArt {
    private struct Lines {
        var lines: [String], size: Double, width: Double
    }
    // Buttons in front of a word: the piece of a numbered sheet, where its word is (from .. to), and the middle of the word.
    // The Spanish words are others: OBJETOS, ESTADO, TOMAR, CANASTA, DEVOLVER, ESTANTE.
    private static let labels: [(sheet: Int32, key: Int, x: Double, y: Double, w: Double, from: Double, to: Double, mid: Double)] = [
        (1, 0, 128, 88, 96, 19.5, ends[0], 10), (1, 0, 128, 108, 96, 20, ends[1], 9.5), (2, 0, 0, 24, 92, 21, ends[2], 10),
        (2, 3, 92, 24, 92, 21.75, ends[3], 10), (2, 0, 0, 48, 92, 20.75, ends[4], 8.5), (2, 3, 92, 48, 92, 23, ends[5], 8.5)
    ]
#if SPANISH
    private static let ends = [85, 78, 67.75, 79, 72, 79]
#else
    private static let ends = [63, 76.25, 56.75, 73, 72, 60]
#endif
    private static let labelHeight = 20.0, left = 2.5, gap = 1.5
    private static let sign = (w: 40.0, h: 16.0, room: 30.0)

    static func tellEngine() {
        let bindings = Bindings.shared, codes = bindings.onButtons, names = codes.map(bindings.label)
        // In the seconds of a pulse check B is nearer to the hand than Esc.
        let three = [names[0], bindings.codes("escape").contains("KeyB") ? bindings.label("KeyB") : names[1], names[3]]
        var signs: [UInt8] = [], width = 0, height = 0
        if three.contains(where: { !$0.isEmpty }) {
            (signs, width, height) = picture(sign.w * 3, sign.h * 2, 8) { pen in
                for (k, name) in three.enumerated() {
                    let text = name.isEmpty ? nil : set(name, sign.room), x = Double(k) * sign.w
                    key(pen, text, k, x + 0.5, 0.5)
                    key(pen, text, k, x + sign.w - signWidth(text) - 0.5, sign.h + 0.5)
                }
            }
        }
        var pictures: [[UInt8]] = [], wides: [Int] = []
        for l in labels {
            let name = names[l.key]
            guard !name.isEmpty else { pictures.append([]); wides.append(0); continue }
            let text = set(name, l.w - (l.to - l.from) - left - gap - 6)
            let made = picture((max(l.from, left + signWidth(text) + gap) * 4).rounded(.up) / 4, labelHeight, 4) { key($0, text, l.key, left, l.mid - 7.5) }
            pictures.append(made.pixels)
            wides.append(made.width)
        }
        let all = pictures.flatMap { $0 }, spelled = codes.map(bindings.spell)
        all.withUnsafeBufferPointer { pixels in
            var at = 0, given: [Eva2Label] = []
            for (n, l) in labels.enumerated() {
                given.append(Eva2Label(sheet: l.sheet, x: Int32(l.x * 4), y: Int32(l.y * 4), w: Int32(l.w * 4), h: Int32(labelHeight * 4), word: Int32(l.from * 4), wide: Int32(wides[n]),
                                       rgba: wides[n] > 0 ? pixels.baseAddress! + at : nil))
                at += pictures[n].count
            }
            eva2_names(spelled[0], spelled[1], spelled[2], spelled[3], signs, Int32(width), Int32(height), given, Int32(given.count))
        }
    }

    /// RGBA with colours that are not multiplied by the opacity, the topmost row first; y goes down while drawing.
    private static func picture(_ w: Double, _ h: Double, _ fine: Double, _ draw: (CGContext) -> Void) -> (pixels: [UInt8], width: Int, height: Int) {
        let width = Int(w * fine), height = Int(h * fine)
        var pixels = [UInt8](repeating: 0, count: width * height * 4)
        pixels.withUnsafeMutableBytes { bytes in
            let pen = CGContext(data: bytes.baseAddress, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
            pen.translateBy(x: 0, y: CGFloat(height))
            pen.scaleBy(x: fine, y: -fine)
            pen.textMatrix = CGAffineTransform(scaleX: 1, y: -1)
            pen.setShouldSmoothFonts(false)
            draw(pen)
        }
        for i in stride(from: 0, to: pixels.count, by: 4) {
            let a = Int(pixels[i + 3])
            guard a > 0, a < 255 else { continue }
            for c in i..<i + 3 { pixels[c] = UInt8(min(255, (Int(pixels[c]) * 255 + a / 2) / a)) }
        }
        return (pixels, width, height)
    }

    private static func line(_ text: String, _ size: Double) -> CTLine {
        let font = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, size, nil)
        let colour = CGColor(srgbRed: 0, green: 1, blue: 0, alpha: 1) // as in the game's texts
        return CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: [.init(kCTFontAttributeName as String): font, .init(kCTForegroundColorAttributeName as String): colour]))
    }
    private static func measure(_ text: String, _ size: Double) -> Double { CTLineGetTypographicBounds(line(text, size), nil, nil, nil) }

    // A name in one line, or in two where its letters come out larger that way
    private static func set(_ name: String, _ room: Double) -> Lines {
        func fit(_ lines: [String], _ most: Double) -> Lines {
            let widest = lines.map { measure($0, most) }.max()!
            return Lines(lines: lines, size: most * min(1, room / widest), width: min(widest, room))
        }
        let one = fit([name], ["←", "↑", "→", "↓"].contains(name) ? 14 : 9.5)
        guard let space = name.firstIndex(of: " ") else { return one }
        let two = fit([String(name[..<space]), String(name[name.index(after: space)...])], 6.8)
        return two.size > one.size ? two : one
    }
    private static func signWidth(_ text: Lines?) -> Double { text.map { max(15, $0.width + 6) } ?? 15 }

    // A key like the game's own round buttons: black, with light falling on it from the upper left
    private static func key(_ pen: CGContext, _ text: Lines?, _ k: Int, _ x: Double, _ y: Double) {
        let w = signWidth(text), h = 15.0
        func grey(_ v: Double) -> CGColor { CGColor(srgbRed: v / 255, green: v / 255, blue: v / 255, alpha: 1) }
        func plate(_ rect: CGRect, _ radius: Double) { pen.addPath(CGPath(roundedRect: rect, cornerWidth: radius, cornerHeight: radius, transform: nil)) }
        pen.saveGState()
        plate(CGRect(x: x, y: y, width: w, height: h), text != nil ? 3.5 : h / 2)
        pen.clip()
        let light = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!, colors: [grey(0xb4), grey(0x3c), grey(0x14)] as CFArray, locations: [0, 0.6, 1])!
        pen.drawLinearGradient(light, start: CGPoint(x: x, y: y), end: CGPoint(x: x + h * 0.6, y: y + h), options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
        pen.restoreGState()
        pen.setFillColor(grey(0))
        plate(CGRect(x: x + 1, y: y + 1, width: w - 2, height: h - 2), text != nil ? 2.5 : (h - 2) / 2)
        pen.fillPath()
        let mx = x + w / 2, my = y + h / 2
        guard let text else { symbol(pen, k, mx, my); return }
        for (n, words) in text.lines.enumerated() {
            // Capitals are 0.72 of the size high.
            pen.textPosition = CGPoint(x: mx - measure(words, text.size) / 2, y: my + text.size * (0.36 + (Double(n) - Double(text.lines.count - 1) / 2) * 0.95))
            CTLineDraw(line(words, text.size), pen)
        }
    }
    // Circle, cross or triangle, for a button without a key beside others that have one
    private static func symbol(_ pen: CGContext, _ k: Int, _ x: Double, _ y: Double) {
        pen.setStrokeColor(CGColor(srgbRed: 0.784, green: 0.784, blue: 0.784, alpha: 1))
        pen.setLineWidth(1.2)
        switch k {
        case 0: pen.addEllipse(in: CGRect(x: x - 4, y: y - 4, width: 8, height: 8))
        case 1:
            pen.move(to: CGPoint(x: x - 3.5, y: y - 3.5)); pen.addLine(to: CGPoint(x: x + 3.5, y: y + 3.5))
            pen.move(to: CGPoint(x: x + 3.5, y: y - 3.5)); pen.addLine(to: CGPoint(x: x - 3.5, y: y + 3.5))
        default:
            pen.move(to: CGPoint(x: x, y: y - 4.2)); pen.addLine(to: CGPoint(x: x + 4.4, y: y + 3)); pen.addLine(to: CGPoint(x: x - 4.4, y: y + 3)); pen.closePath()
        }
        pen.strokePath()
    }
}
