// letter.swift: draws lettering for redraw.py.
//
//   letter <jobs.json>
//
// jobs.json is a list of jobs: {"out": file, "w": width, "h": height, "items": [...]}. Each job
// gives one picture of that size, written to "out" as raw RGBA (4 bytes a pixel, row by row,
// alpha not multiplied in), clear wherever nothing was drawn. For every job one line goes to
// standard output: the box each item covers, as [left, top, right, bottom] in pixels.
//
// An item is one line of lettering:
//   text, font (PostScript name), size      what to write
//   x, y, anchor ("left", "center", "right") the point on the baseline the line hangs from
//   xscale     width of the letters (1 = as designed); fit = a width the line must not exceed,
//              the letters are narrowed until it does
//   track      extra space after every letter, in pixels
//   shear      slant (0.2 leans right like italics); rotate = degrees, counter-clockwise
//   box        [left, top, right, bottom]: instead of x, y, size and anchor, stretch the line so
//              that its ink fills this rectangle exactly (the patch's caption cards are made so)
//   color      [r, g, b, a] 0 to 255, or gradient: [[top colour], [bottom colour]]
//   stroke     {"color": [...], "width": pixels} an outline under the letters
//   shadow     {"dx":, "dy":, "blur":, "color": [...]} ; glow {"blur":, "color": [...], "times": n}
//   bold       pixels added around every letter (thickens a face that has no bold)
import Foundation
import CoreGraphics
import CoreText

func col(_ a: Any?) -> CGColor {
    let v = (a as? [NSNumber])?.map { CGFloat(truncating: $0) / 255 } ?? [1, 1, 1, 1]
    return CGColor(colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!, components: [v[0], v[1], v[2], v.count > 3 ? v[3] : 1])!
}
func num(_ d: [String: Any], _ k: String, _ def: CGFloat) -> CGFloat {
    if let n = d[k] as? NSNumber { return CGFloat(truncating: n) }
    return def
}

let args = CommandLine.arguments
guard args.count == 2, let data = FileManager.default.contents(atPath: args[1]),
      let jobs = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else {
    FileHandle.standardError.write("usage: letter <jobs.json>\n".data(using: .utf8)!)
    exit(2)
}
let space = CGColorSpace(name: CGColorSpace.sRGB)!
for job in jobs {
    let w = Int(num(job, "w", 0)), h = Int(num(job, "h", 0))
    let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: space,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.setShouldAntialias(true)
    ctx.setAllowsAntialiasing(true)
    ctx.interpolationQuality = .high
    // picture coordinates: origin at the top left, y downwards
    ctx.translateBy(x: 0, y: CGFloat(h))
    ctx.scaleBy(x: 1, y: -1)
    var boxes: [[Int]] = []
    for item in (job["items"] as? [[String: Any]]) ?? [] {
        let text = (item["text"] as? String) ?? ""
        let size = num(item, "size", 16)
        let fontName = (item["font"] as? String) ?? "TimesNewRomanPSMT"
        let font = CTFontCreateWithName(fontName as CFString, size, nil)
        if (CTFontCopyPostScriptName(font) as String) != fontName {
            FileHandle.standardError.write("font not found: \(fontName), got \(CTFontCopyPostScriptName(font))\n".data(using: .utf8)!)
            exit(3)
        }
        let track = num(item, "track", 0)
        var xscale = num(item, "xscale", 1)
        let attr = NSAttributedString(string: text, attributes: [
            NSAttributedString.Key(kCTFontAttributeName as String): font,
            NSAttributedString.Key(kCTKernAttributeName as String): track,
            NSAttributedString.Key(kCTLigatureAttributeName as String): 0])
        let line = CTLineCreateWithAttributedString(attr)
        // the outline of the whole line, baseline at y = 0, y upwards
        let path = CGMutablePath()
        for run in CTLineGetGlyphRuns(line) as! [CTRun] {
            let n = CTRunGetGlyphCount(run)
            var glyphs = [CGGlyph](repeating: 0, count: n), pos = [CGPoint](repeating: .zero, count: n)
            CTRunGetGlyphs(run, CFRange(location: 0, length: n), &glyphs)
            CTRunGetPositions(run, CFRange(location: 0, length: n), &pos)
            let attrs = CTRunGetAttributes(run) as NSDictionary
            let runFont = attrs[kCTFontAttributeName as String] as! CTFont
            for i in 0..<n {
                if let g = CTFontCreatePathForGlyph(runFont, glyphs[i], nil) {
                    path.addPath(g, transform: CGAffineTransform(translationX: pos[i].x, y: pos[i].y))
                }
            }
        }
        var width = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil)) - track
        if width <= 0 { width = path.boundingBoxOfPath.maxX }
        let fit = num(item, "fit", 0)
        if fit > 0 && width * xscale > fit { xscale = fit / width }
        let anchor = (item["anchor"] as? String) ?? "left"
        let shift: CGFloat = anchor == "center" ? -width / 2 : (anchor == "right" ? -width : 0)
        let shear = num(item, "shear", 0), rot = num(item, "rotate", 0) * .pi / 180
        // glyph space (y up) -> picture space (y down)
        var t = CGAffineTransform(translationX: num(item, "x", 0), y: num(item, "y", 0))
        t = t.rotated(by: -rot)
        t = t.scaledBy(x: xscale, y: -1)
        t = CGAffineTransform(a: 1, b: 0, c: shear, d: 1, tx: 0, ty: 0).concatenating(t)
        t = CGAffineTransform(translationX: shift, y: 0).concatenating(t)
        if let bx = (item["box"] as? [NSNumber])?.map({ CGFloat(truncating: $0) }), bx.count == 4 {
            var sh = CGAffineTransform(a: 1, b: 0, c: shear, d: 1, tx: 0, ty: 0)
            let ink = (path.copy(using: &sh) ?? path).boundingBoxOfPath
            if ink.width > 0 && ink.height > 0 {
                let sx = (bx[2] - bx[0]) / ink.width, sy = (bx[3] - bx[1]) / ink.height
                // glyph (x, y up) -> picture: left edge to bx[0], top of the ink to bx[1]
                t = sh.concatenating(CGAffineTransform(a: sx, b: 0, c: 0, d: -sy, tx: bx[0] - ink.minX * sx, ty: bx[1] + ink.maxY * sy))
            }
        }
        guard let shape = path.copy(using: &t) else { boxes.append([0, 0, 0, 0]); continue }
        let bold = num(item, "bold", 0)
        let fillColor = col(item["color"])
        func paint(_ c: CGContext) {
            if let s = item["stroke"] as? [String: Any] {
                c.addPath(shape)
                c.setStrokeColor(col(s["color"]))
                c.setLineWidth(num(s, "width", 1) * 2 + bold * 2)
                c.setLineJoin(.round)
                c.strokePath()
            }
            if let g = item["gradient"] as? [Any], g.count == 2 {
                c.saveGState()
                if bold > 0 {
                    c.addPath(shape.copy(strokingWithWidth: bold * 2, lineCap: .round, lineJoin: .round, miterLimit: 2))
                }
                c.addPath(shape)
                c.clip(using: .winding)
                let b = shape.boundingBoxOfPath
                let grad = CGGradient(colorsSpace: space, colors: [col(g[0]), col(g[1])] as CFArray, locations: [0, 1])!
                c.drawLinearGradient(grad, start: CGPoint(x: 0, y: b.minY), end: CGPoint(x: 0, y: b.maxY),
                                     options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
                c.restoreGState()
            } else {
                c.setFillColor(fillColor)
                c.addPath(shape)
                c.fillPath(using: .winding)
                if bold > 0 {
                    c.addPath(shape)
                    c.setStrokeColor(fillColor)
                    c.setLineWidth(bold * 2)
                    c.setLineJoin(.round)
                    c.strokePath()
                }
            }
        }
        if let g = item["glow"] as? [String: Any] {
            for _ in 0..<max(1, Int(num(g, "times", 1))) {
                ctx.saveGState()
                ctx.setShadow(offset: .zero, blur: num(g, "blur", 4), color: col(g["color"]))
                ctx.beginTransparencyLayer(auxiliaryInfo: nil)
                paint(ctx)
                ctx.endTransparencyLayer()
                ctx.restoreGState()
            }
        }
        if let s = item["shadow"] as? [String: Any] {
            ctx.saveGState()
            // shadow offsets are in device space, where y still points up
            ctx.setShadow(offset: CGSize(width: num(s, "dx", 1), height: -num(s, "dy", 1)), blur: num(s, "blur", 0), color: col(s["color"]))
            ctx.beginTransparencyLayer(auxiliaryInfo: nil)
            paint(ctx)
            ctx.endTransparencyLayer()
            ctx.restoreGState()
        } else {
            paint(ctx)
        }
        let b = shape.boundingBoxOfPath
        boxes.append([Int(floor(b.minX)), Int(floor(b.minY)), Int(ceil(b.maxX)), Int(ceil(b.maxY))])
    }
    let buf = ctx.data!.bindMemory(to: UInt8.self, capacity: w * h * 4)
    var out = [UInt8](repeating: 0, count: w * h * 4)
    for i in 0..<(w * h) {
        let a = Int(buf[4 * i + 3])
        if a == 0 { continue }
        for k in 0..<3 { out[4 * i + k] = UInt8(min(255, (Int(buf[4 * i + k]) * 255 + a / 2) / a)) }
        out[4 * i + 3] = UInt8(a)
    }
    FileManager.default.createFile(atPath: (job["out"] as? String) ?? "out.raw", contents: Data(out))
    print(boxes)
}
