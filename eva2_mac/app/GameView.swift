import AppKit
import QuartzCore

/// What the game draws into, and what hears the mouse and the keys. The picture stands in the middle, as large as the
/// window allows (engine.mm).
final class GameView: NSView {
    private let bindings = Bindings.shared, panels = Panels.shared
    private var held: Set<String> = []    // keys that are down
    private var buttons: Set<Int> = []    // buttons of the mouse that went down in the picture
    private var shape = NSCursor.arrow
    var onPage: (String) -> Void = { _ in } // an input of the app itself: "fullscreen" or "settings"

    // ---- The picture ----

    override init(frame: NSRect) {
        super.init(frame: frame)
        wantsLayer = true
        layerContentsRedrawPolicy = .never
        addTrackingArea(NSTrackingArea(rect: .zero, options: [.mouseMoved, .cursorUpdate, .activeInKeyWindow, .inVisibleRect], owner: self))
    }
    required init?(coder: NSCoder) { fatalError() }

    override func makeBackingLayer() -> CALayer {
        let layer = CAMetalLayer()
        layer.isOpaque = true
        layer.backgroundColor = .black
        layer.colorspace = CGColorSpace(name: CGColorSpace.sRGB) // as a browser shows it, on displays with more colours too
        return layer
    }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        guard let window, let layer else { eva2_window(nil, nil); return }
        layer.contentsScale = window.backingScaleFactor
        let target = Unmanaged<AnyObject>.fromOpaque(eva2_refresh_target()).takeUnretainedValue()
        let link = displayLink(target: target, selector: Selector(("refresh:")))
        // A 120 Hz display then runs at 60 where it can: the same pictures for less power.
        link.preferredFrameRateRange = CAFrameRateRange(minimum: 60, maximum: 60, preferred: 60)
        eva2_window(Unmanaged.passUnretained(layer).toOpaque(), Unmanaged.passUnretained(link).toOpaque())
    }
    override func viewDidChangeBackingProperties() {
        super.viewDidChangeBackingProperties()
        layer?.contentsScale = window?.backingScaleFactor ?? 2
        eva2_resized()
    }
    override func setFrameSize(_ size: NSSize) {
        super.setFrameSize(size)
        eva2_resized()
    }

    // ---- Keys ----

    override var acceptsFirstResponder: Bool { true }

    func letGo() {
        held = []
        buttons = []
        eva2_let_go()
    }
    private func sendKeys(struck: UInt32 = 0) { eva2_keys(held.reduce(0) { $0 | bindings.bits($1) }, struck) }

    private func key(_ code: String, down: Bool, again: Bool = false) {
        if down, !again, let page = bindings.page(code) { onPage(page) }
        if panels.isOpen {
            let bits = Self.answers[code] ?? bindings.bits(code)
            if down { panels.press(bits != 0 ? bits : Self.spare[code] ?? 0, again: again) }
            return
        }
        let bits = bindings.bits(code)
        if !down {
            held.remove(code)
            sendKeys()
        } else if !held.contains(code) {
            // A key that repeats and is not known to be held went down before, in a message or the settings. That press
            // is used up, so it counts again when it is pressed anew. Only the directions go on, for somebody who walks.
            if again && bits & ~0xf0 != 0 { return }
            held.insert(code)
            sendKeys(struck: bits)
        }
    }
    // The panels name the first ones, so nothing else can be set for them there. The others only help out.
    private static let answers: [String: UInt32] = ["ArrowUp": 0x10, "ArrowDown": 0x40, "ArrowLeft": 0x80, "ArrowRight": 0x20, "Escape": 0x4000, "Delete": 0x1000]
    private static let spare: [String: UInt32] = ["KeyI": 0x10, "KeyK": 0x40, "KeyJ": 0x80, "KeyL": 0x20]
    /// What deletes a save in the list: △, as on a gamepad. The key called "delete" on a Mac is Backspace and goes back, as everywhere;
    /// the other Delete is only on large keyboards, or with Fn.
    static func deleteKey(_ bindings: Bindings) -> String {
        bindings.codes("menu").first { answers[$0] == nil && !$0.hasPrefix("Mouse") && !$0.hasPrefix("Wheel") }.map(bindings.spokenLabel) ?? "Fn+Delete"
    }

    override func keyDown(with event: NSEvent) {
        // With Option or Command it is a shortcut of the Mac.
        guard event.modifierFlags.intersection([.command, .option]).isEmpty else { letGo(); return }
        if let code = Keys.code(event) { key(code, down: true, again: event.isARepeat) }
    }
    override func keyUp(with event: NSEvent) {
        if let code = Keys.code(event) { key(code, down: false) }
    }
    override func flagsChanged(with event: NSEvent) {
        // A key that is let go while Command is down is never reported.
        if !event.modifierFlags.intersection([.command, .option]).isEmpty { letGo(); return }
        if let (code, down) = Keys.modifier(event) { key(code, down: down) }
    }

    // ---- The mouse ----

    /// In units of the PSP's picture
    private func place(_ event: NSEvent) -> (x: Double, y: Double) {
        let at = convert(event.locationInWindow, from: nil), fit = min(bounds.width / 480, bounds.height / 272)
        return ((at.x - (bounds.width - 480 * fit) / 2) / fit, (bounds.height - at.y - (bounds.height - 272 * fit) / 2) / fit)
    }
    // The right button is the second one here and the third in a browser's numbers.
    private func number(_ event: NSEvent) -> Int { [0, 2, 1][safe: event.buttonNumber] ?? event.buttonNumber }

    private func moved(_ event: NSEvent) {
        guard !panels.isOpen else { return }
        let at = place(event)
        eva2_mouse_move(at.x, at.y)
    }
    private func pressed(_ event: NSEvent) {
        guard !panels.isOpen else { return }
        let button = number(event), code = "Mouse\(button)", at = place(event)
        buttons.insert(button)
        eva2_mouse_press(Int32(button), bindings.bits(code), at.x, at.y)
        if let page = bindings.page(code) { onPage(page) }
    }
    private func released(_ event: NSEvent) {
        let button = number(event), at = place(event)
        guard buttons.remove(button) != nil else { return }
        eva2_mouse_release(Int32(button), at.x, at.y)
    }
    override func mouseMoved(with event: NSEvent) { moved(event) }
    override func mouseDragged(with event: NSEvent) { moved(event) }
    override func rightMouseDragged(with event: NSEvent) { moved(event) }
    override func otherMouseDragged(with event: NSEvent) { moved(event) }
    override func mouseDown(with event: NSEvent) { pressed(event) }
    override func rightMouseDown(with event: NSEvent) { pressed(event) }
    override func otherMouseDown(with event: NSEvent) { pressed(event) }
    override func mouseUp(with event: NSEvent) { released(event) }
    override func rightMouseUp(with event: NSEvent) { released(event) }
    override func otherMouseUp(with event: NSEvent) { released(event) }
    override func scrollWheel(with event: NSEvent) {
        guard !panels.isOpen, event.scrollingDeltaY != 0 else { return }
        // One notch of a wheel is one row, however fast it turns; a trackpad sends many small amounts instead.
        let amount = event.hasPreciseScrollingDeltas ? max(-49, min(49, -event.scrollingDeltaY)) : event.scrollingDeltaY > 0 ? -100 : 100, at = place(event)
        eva2_mouse_wheel(amount, bindings.bits("WheelUp"), bindings.bits("WheelDown"), at.x, at.y)
    }

    // ---- The pointer ----

    private static let none = NSCursor(image: NSImage(size: NSSize(width: 1, height: 1)), hotSpot: .zero)
    /// 0 none, 1 arrow, 2 hand
    func showPointer(_ now: Int) {
        shape = now == 0 ? Self.none : now == 2 ? .pointingHand : .arrow
        updatePointer()
    }
    func updatePointer() {
        guard let window, window.isKeyWindow, bounds.contains(convert(window.mouseLocationOutsideOfEventStream, from: nil)) else { return }
        (panels.isOpen ? .arrow : shape).set()
    }
    override func cursorUpdate(with event: NSEvent) { updatePointer() }
}

extension Array {
    subscript(safe at: Int) -> Element? { indices.contains(at) ? self[at] : nil }
}
