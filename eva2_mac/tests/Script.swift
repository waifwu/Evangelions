import AppKit

// Only in the test build (tools/build_app.sh test): plays a file of commands with the same events that the Mac sends, so the
// whole way from the window to the game is used. With -quiet the window stays behind all others and takes no keys.
//   wait 1.5 · key KeyX [ms] · down KeyW · up KeyW · again KeyW · move x y · click x y [button] · press b · release b · wheel n
//   shot file.png (the game's picture) · window file.png (with the panels) · size w h · full · settings · menu Name
//   pad bits x y (a gamepad that holds this) · tap bits [times] (each up again within the same frame) · print · panel (what it says) · quit
//   pulse (at PRESS START: a pulse check) · buttons (what the game sees held)
//   title · room · town · choose row · save place (from the town) · open 1 (waits for a panel) · open 0 (until it is gone)
@_silgen_name("eva2_peek") private func eva2_peek(_ line: UnsafeMutablePointer<CChar>, _ room: Int32)
@_silgen_name("eva2_pulse") private func eva2_pulse() -> Int32
@_silgen_name("eva2_buttons") private func eva2_buttons() -> UInt32

@MainActor final class Script {
    private let lines: [[String]]
    private var at = (240.0, 136.0)
    private let app: AppDelegate
    private var window: NSWindow { app.window }
    init(_ file: String, _ app: AppDelegate) {
        lines = ((try? String(contentsOfFile: file, encoding: .utf8)) ?? "").split(separator: "\n").map { $0.split(separator: " ").map(String.init) }.filter { !($0.first ?? "#").hasPrefix("#") }
        self.app = app
    }
    func play() {
        Task { @MainActor in
            for line in lines {
                switch line[0] {
                case "title": print("[script] title", await toTitle())
                case "room": print("[script] room", await toRoom())
                case "town": print("[script] town", await toTown())
                case "choose": print("[script] choose", await choose(Int(line[1])!))
                case "save": print("[script] save", await save(Int(line[1])!))
                case "open": print("[script] open", line[1], await until(10) { Panels.shared.isOpen == (line[1] == "1") })
                case "tap": for _ in 0..<(line.count > 2 ? Int(line[2])! : 1) { Gamepads.shared.made = (UInt32(line[1])!, 0, 0); Gamepads.shared.made = (0, 0, 0); await sleep(1.0 / 60) }
                case "peek": print("[script]", peek.words.joined(separator: " "))
                case "pulse": print("[script] pulse", await until(30) { self.peek.name == "start" }, eva2_pulse())
                case "buttons": print("[script] buttons", String(eva2_buttons(), radix: 16))
                default: await sleep(run(line))
                }
            }
        }
    }

    // ---- Playing by what the game shows (the steps of the browser version's test of its saves) ----

    private struct Peek {
        let words: [String]
        var name: String { words[0] }
        func number(_ n: Int) -> Double { Double(words[n]) ?? 0 }
        var which: String { words[1] }
        var list: Bool { words[2] == "1" && !town && name != "title" && name != "scenarios" }
        var cursor: Int { Int(words[3])! }
        var text: Bool { words[5] == "1" }
        var town: Bool { words[6] == "1" }
        var walks: Bool { name == "room" && number(7) < 1e5 }
    }
    private var peek: Peek {
        var line = [CChar](repeating: 0, count: 300)
        eva2_peek(&line, 300)
        return Peek(words: String(cString: line).split(separator: " ").map(String.init))
    }
    private func sleep(_ seconds: Double) async { try? await Task.sleep(nanoseconds: UInt64(seconds * 1e9)) }
    @discardableResult private func until(_ seconds: Double, _ what: () -> Bool) async -> Bool {
        let end = Date() + seconds
        while Date() < end { if what() { return true }; await sleep(0.03) }
        return false
    }
    private func tap(_ code: String) async { key(code, true); await sleep(0.09); key(code, false); await sleep(0.09) }
    private func choose(_ row: Int) async -> Bool {
        for _ in 0..<20 where peek.cursor != row { await tap(peek.cursor < row ? "ArrowDown" : "ArrowUp"); await sleep(0.08) }
        guard peek.cursor == row else { return false }
        await tap("Enter")
        return true
    }
    /// Ends talks and lists until he can walk.
    private func free() async {
        let end = Date() + 30
        while Date() < end, !peek.town {
            if peek.name == "room" { await sleep(0.35); if peek.name == "room" { return }; continue }
            let was = peek
            if was.text { await tap("Enter"); continue }
            await tap("Backspace")
            if !(await until(0.6) { peek.which != was.which }), was.list { await tap("Enter") }
        }
    }
    private func go(_ x: Double, _ z: Double) async {
        var held: Set<String> = [], best = 1e9, since = Date()
        func hold(_ keys: Set<String>) {
            for one in held.subtracting(keys) { key(one, false) }
            for one in keys.subtracting(held) { key(one, true) }
            held = keys
        }
        let end = Date() + 12
        while Date() < end, !peek.town {
            let p = peek
            guard p.walks else { hold([]); await free(); since = Date(); continue }
            let dx = x - p.number(7), dz = z - p.number(8), d = hypot(dx, dz), hx = p.number(9), hz = p.number(10), l = hypot(hx, hz)
            if d < 0.25 { break }
            if d < best - 0.05 { best = d; since = Date() } else if Date().timeIntervalSince(since) > 1.5 { break }
            let right = (dz * hx - dx * hz) / l, up = (dx * hx + dz * hz) / l
            var keys: Set<String> = []
            if abs(right) > 0.38 * d { keys.insert(right > 0 ? "KeyD" : "KeyA") }
            if abs(up) > 0.38 * d { keys.insert(up > 0 ? "KeyW" : "KeyS") }
            hold(keys)
            await sleep(0.04)
        }
        hold([])
    }
    private func toTitle() async -> Bool {
        let last = Date() + 20
        while Date() < last, peek.name != "title" { if peek.name != "other" || peek.text { await tap("KeyO") }; await sleep(0.25) }
        await sleep(0.5)
        return peek.name == "title"
    }
    /// "Save Data" in the menu of the town, up to the choice of a place; true once that is made
    private func save(_ place: Int) async -> Bool {
        for _ in 0..<4 where !peek.list { await tap("Escape"); await until(1.5) { peek.list } }
        await sleep(0.4)
        guard await choose(6), await until(8, { Panels.shared.list != nil }) else { return false }
        for _ in 0..<20 where Panels.shared.list!.index != place { await tap("ArrowDown") }
        await tap("Enter")
        if Panels.shared.list?.confirming == true { await tap("Enter") }
        return Panels.shared.list == nil
    }
    /// From the start to Shinji's room in scenario 2
    private func toRoom() async -> Bool {
        _ = await toTitle()
        _ = await choose(0)
        await until(20) { peek.name == "scenarios" }
        await sleep(0.5)
        _ = await choose(1)
        key("ControlLeft", true)
        let end = Date() + 40
        while Date() < end, peek.name != "room" { if peek.name == "scenarios" || peek.list { await tap("Enter") }; await sleep(0.1) }
        key("ControlLeft", false)
        await free()
        return peek.name == "room"
    }
    /// Out of the apartment
    private func toTown() async -> Bool {
        func say(_ step: String) { print("[town]", step, peek.words.joined(separator: " ")) }
        say("start")
        for _ in 0..<4 where peek.name == "room" && peek.which == "5" { // the sliding door: "Open Fusum", then through it
            await go(-2.25, 6)
            await tap("Enter")
            if await until(1.2, { peek.list }) { await tap("Enter") }
            await sleep(2.5)
            key("KeyW", true)
            await until(3) { peek.name == "room" && peek.which != "5" }
            key("KeyW", false)
            await free()
            say("door")
        }
        for (x, z) in [(-0.8, 5.0), (-0.8, -2.2), (-1.5, -2.4), (-4, -2.5), (-3.9, 1), (-6.5, 1), (-7.4, 1.3), (-8.4, 1.3)] { await go(x, z); say("\(x) \(z)") }
        for _ in 0..<4 where !peek.town { // on through the open door to "Go Out"
            key("KeyW", true)
            await until(2.5) { peek.list || peek.town }
            key("KeyW", false)
            if peek.list { await sleep(0.2); await tap("Enter"); await until(8) { peek.town } }
            if !peek.town { await free(); await go(-8.4, 1.3) }
        }
        return peek.town
    }

    private func key(_ code: String, _ down: Bool, again: Bool = false) {
        guard let number = Keys.number(code) else { return print("[script] no key", code) }
        let modifiers: [String: NSEvent.ModifierFlags] = ["ShiftLeft": .init(rawValue: 0x20002), "ControlLeft": .init(rawValue: 0x40001)]
        let event: NSEvent
        if let flags = modifiers[code] {
            event = NSEvent.keyEvent(with: .flagsChanged, location: .zero, modifierFlags: down ? flags : [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber,
                                     context: nil, characters: "", charactersIgnoringModifiers: "", isARepeat: false, keyCode: number)!
        } else {
            event = NSEvent.keyEvent(with: down ? .keyDown : .keyUp, location: .zero, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber,
                                     context: nil, characters: "x", charactersIgnoringModifiers: "x", isARepeat: again, keyCode: number)!
        }
        window.sendEvent(event)
    }
    private func mouse(_ type: CGEventType, _ button: Int = 0) {
        let view = app.game!, fit = min(view.bounds.width / 480, view.bounds.height / 272)
        let inside = NSPoint(x: (view.bounds.width - 480 * fit) / 2 + at.0 * fit, y: view.bounds.height - (view.bounds.height - 272 * fit) / 2 - at.1 * fit)
        let kinds: [CGEventType: NSEvent.EventType] = [.mouseMoved: .mouseMoved, .leftMouseDown: .leftMouseDown, .leftMouseUp: .leftMouseUp, .leftMouseDragged: .leftMouseDragged,
                                                       .rightMouseDown: .rightMouseDown, .rightMouseUp: .rightMouseUp]
        let event = NSEvent.mouseEvent(with: kinds[type]!, location: view.convert(inside, to: nil), modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                       windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1)!
        // Straight to what lies there, as a window behind others gets no moves
        let hit = window.contentView!.hitTest(event.locationInWindow) ?? view
        switch type {
        case .mouseMoved: view.mouseMoved(with: event)
        case .leftMouseDragged: hit.mouseDragged(with: event)
        case .rightMouseDown: hit.rightMouseDown(with: event)
        case .rightMouseUp: hit.rightMouseUp(with: event)
        // A window behind others takes the first click for itself.
        case .leftMouseDown where !window.isKeyWindow: hit.mouseDown(with: event)
        case .leftMouseUp where !window.isKeyWindow: hit.mouseUp(with: event)
        default: window.sendEvent(event)
        }
    }
    private func save(_ image: CGImage?, _ file: String) {
        guard let image, let data = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else { return print("[script] no picture for", file) }
        try? data.write(to: URL(fileURLWithPath: file))
    }

    private func run(_ line: [String]) -> Double {
        let number = { (n: Int) in line.count > n ? Double(line[n]) ?? 0 : 0 }
        switch line[0] {
        case "wait": return number(1)
        case "key":
            let held = line.count > 2 ? number(2) / 1000 : 0.06
            key(line[1], true)
            DispatchQueue.main.asyncAfter(deadline: .now() + held) { self.key(line[1], false) }
            return held + 0.05
        case "down": key(line[1], true)
        case "up": key(line[1], false)
        case "again": key(line[1], true, again: true)
        case "move": at = (number(1), number(2)); mouse(.mouseMoved)
        case "drag": at = (number(1), number(2)); mouse(.leftMouseDragged)
        case "press": mouse(number(1) == 2 ? .rightMouseDown : .leftMouseDown)
        case "release": mouse(number(1) == 2 ? .rightMouseUp : .leftMouseUp)
        case "click":
            at = (number(1), number(2))
            mouse(.mouseMoved)
            let right = number(3) == 2
            mouse(right ? .rightMouseDown : .leftMouseDown)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { self.mouse(right ? .rightMouseUp : .leftMouseUp) }
            return 0.1
        case "wheel":
            let event = NSEvent(cgEvent: CGEvent(scrollWheelEvent2Source: nil, units: .line, wheelCount: 1, wheel1: Int32(-number(1)), wheel2: 0, wheel3: 0)!)!
            app.game.scrollWheel(with: event)
        case "shot":
            let scale = window.backingScaleFactor, w = Int(app.game.bounds.width * scale), h = Int(app.game.bounds.height * scale)
            var pixels = [UInt8](repeating: 0, count: w * h * 4), turned = pixels
            if !eva2_picture(&pixels, Int32(w), Int32(h)) { print("[script] no picture") }
            for y in 0..<h { turned.replaceSubrange(y * w * 4..<(y + 1) * w * 4, with: pixels[(h - 1 - y) * w * 4..<(h - y) * w * 4]) }
            for i in stride(from: 3, to: turned.count, by: 4) { turned[i] = 255 }
            let image = turned.withUnsafeMutableBytes { CGContext(data: $0.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!.makeImage() }
            save(image, line[1])
        case "window", "sheet": // as the Mac shows it
            typealias Capture = @convention(c) (CGRect, UInt32, UInt32, UInt32) -> Unmanaged<CGImage>?
            let of = line[0] == "sheet" ? NSApp.windows.last { $0.isVisible && $0 !== window && $0.className.contains("Settings") } ?? window : window
            guard let found = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "CGWindowListCreateImage") else { print("[script] no capture"); break }
            save(unsafeBitCast(found, to: Capture.self)(.null, 1 << 3, UInt32(of.windowNumber), 1)?.takeRetainedValue(), line[1])
        case "size": window.setContentSize(NSSize(width: number(1), height: number(2)))
        case "alert": // presses a button of the question that the app waits at
            guard let window = NSApp.modalWindow else { print("[script] no question"); break }
            func buttons(_ view: NSView) -> [NSButton] { (view as? NSButton).map { [$0] } ?? view.subviews.flatMap(buttons) }
            let all = buttons(window.contentView!).filter { !$0.title.isEmpty }
            print("[script] question with", all.map(\.title))
            all.first { $0.title == line[1] }?.performClick(nil)
        case "mini": if number(1) == 1 { window.miniaturize(nil) } else { window.deminiaturize(nil) }
        case "full": window.toggleFullScreen(nil)
        case "settings": app.openSettings(nil)
        case "close": NSApp.windows.first { $0.className.contains("Settings") }?.close()
        case "menu":
            let name = line.dropFirst().joined(separator: " ")
            for menu in NSApp.mainMenu!.items.compactMap(\.submenu) { for (n, item) in menu.items.enumerated() where item.title == name { nonisolated(unsafe) let menu = menu; RunLoop.main.perform { menu.performActionForItem(at: n) } } }
        case "export": print("[script] export", (try? Saves.export(to: URL(fileURLWithPath: line[1]))) ?? -1)
        case "import": do { print("[script] import", try Saves.take(from: URL(fileURLWithPath: line[1]))) } catch { print("[script] import:", error.localizedDescription) }
        case "post", "clickin": // the long way, through the app's queue, to the window with the keys; x and y from its top left
            guard let window = NSApp.keyWindow else { print("[script] no window has the keys"); break }
            let now = ProcessInfo.processInfo.systemUptime, high = window.frame.height
            if line[0] == "post", let code = Keys.number(line[1]) {
                for type in [NSEvent.EventType.keyDown, .keyUp] {
                    NSApp.postEvent(NSEvent.keyEvent(with: type, location: .zero, modifierFlags: [], timestamp: now, windowNumber: window.windowNumber, context: nil, characters: "x", charactersIgnoringModifiers: "x", isARepeat: false, keyCode: code)!, atStart: false)
                }
            } else {
                for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
                    NSApp.postEvent(NSEvent.mouseEvent(with: type, location: NSPoint(x: number(1), y: high - number(2)), modifierFlags: [], timestamp: now, windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1)!, atStart: false)
                }
            }
            return 0.4
        case "tab": (NSApp.windows.first { $0.className.contains("Settings") }?.contentViewController as? NSTabViewController)?.selectedTabViewItemIndex = Int(number(1))
        case "bind": print("[script] bind", Bindings.shared.assign(line[1], Int(line[2])!, line[3]).map { "\($0.action.name) now \($0.now)" })
        case "keys": KeyArt.tellEngine()
        case "pad": Gamepads.shared.made = (UInt32(number(1)), number(2), number(3))
        case "print": print("[script]", window.frame, "key", window.isKeyWindow, "open", Panels.shared.isOpen, "hint", Panels.shared.hint, "in play", eva2_in_play(), "full", window.styleMask.contains(.fullScreen), "window with the keys", NSApp.keyWindow?.title ?? "none")
        case "panel":
            let all = Panels.shared
            if let notice = all.notices.first { print("[script] notice:", notice.title, notice.text.debugDescription, notice.buttons, "chosen", all.chosen) }
            else if let list = all.list { print("[script] list:", list.title, "place", list.index, "of", list.slots.count, list.slots[list.index].head.debugDescription, list.verb, "pictures", list.slots.filter { $0.icon != nil }.count, "delete with", GameView.deleteKey(.shared)) }
            else { print("[script] no panel; hint", all.hint.debugDescription) }
        case "say": print("[script]", line.dropFirst().joined(separator: " "))
        case "quit": print("[script] done"); app.leave()
        default: print("[script] what is", line[0])
        }
        return 0.02
    }
}
