import AppKit
import Carbon.HIToolbox

/// Which key or mouse button does what: web/bindings.js of the browser version. An input is the browser's name of a key
/// (KeyW, Enter), Mouse0 to Mouse4 (left, middle, right and the two at the side), WheelUp or WheelDown.
final class Bindings: ObservableObject {
    static let shared = Bindings()
    static let room = 3 // inputs for one action

    struct Action {
        let id: String, name: String, first: [String], what: String
        let not: String // the inputs that cannot do it
        let bits: UInt32 // those of native/desk.hpp; 0 for what the app itself does
        // The actions of the pointer belong to different places under it, so one button may have them all; no others share.
        var pointer: Bool { ["choose", "walk", "talk", "hurry"].contains(id) }

        init(id: String, name: String, first: [String], what: String, not: String = "", bits: UInt32 = 0) {
            (self.id, self.name, self.first, self.what, self.not, self.bits) = (id, t(name), first, t(what), not, bits)
        }
    }
    private static let wheel = "^Wheel" // cannot be held down
    static let columns: [[(name: String, actions: [Action])]] = [
        [("Mouse", [
            Action(id: "choose", name: "Choose / next line", first: ["Mouse0"], what: "Picks what the pointer is on, such as a menu line or the small battle map. In a conversation it shows the next line.", bits: 0x200000),
            Action(id: "walk", name: "Walk / steer", first: ["Mouse0"], what: "Walks to the place you click. Hold it to steer.", bits: 0x400000),
            Action(id: "talk", name: "Talk to someone", first: ["Mouse0"], what: "Walks up to the person you click and opens what you can say or do.", bits: 0x800000),
            Action(id: "hurry", name: "Hurry talk (hold)", first: ["Mouse0"], what: "Runs through a conversation for as long as you hold it.", not: wheel, bits: 0x1000000),
            Action(id: "back", name: "Back / actions", first: ["Mouse2", "Mouse3"], what: "Goes back. It opens the actions while you walk about, and the commands in battle.", bits: 0x40000),
            Action(id: "scrollUp", name: "Scroll up", first: ["WheelUp"], what: "Moves up a list.", bits: 0x80000),
            Action(id: "scrollDown", name: "Scroll down", first: ["WheelDown"], what: "Moves down a list.", bits: 0x100000)
        ]), ("Move", [
            Action(id: "up", name: "Up / forward", first: ["KeyW", "ArrowUp"], what: "Moves up in menus and walks up the picture. In battle it walks forward.", not: wheel, bits: 0x10),
            Action(id: "down", name: "Down / back", first: ["KeyS", "ArrowDown"], what: "Moves down in menus and walks down the picture. In battle it walks back.", not: wheel, bits: 0x40),
            Action(id: "left", name: "Left", first: ["KeyA", "ArrowLeft"], what: "Moves left in menus and walks left. In battle it turns left.", not: wheel, bits: 0x80),
            Action(id: "right", name: "Right", first: ["KeyD", "ArrowRight"], what: "Moves right in menus and walks right. In battle it turns right.", not: wheel, bits: 0x20),
            Action(id: "slow", name: "Walk slowly (hold)", first: ["ShiftLeft"], what: "Hold it with a direction to walk instead of run.", not: wheel, bits: 0x20000)
        ])],
        [("Buttons", [
            Action(id: "confirm", name: "○ Confirm / act", first: ["Enter", "Space", "KeyX"], what: "Chooses, and shows the next line of a conversation. It opens the actions while you walk about.", bits: 0x2000),
            Action(id: "cancel", name: "✕ Cancel", first: ["Backspace", "KeyZ"], what: "Goes back.", bits: 0x4000),
            Action(id: "escape", name: "✕ Cancel, or △", first: ["Escape", "KeyB"], what: "Goes back. Where nothing is open it opens the system menu instead.", bits: 0x10000),
            Action(id: "menu", name: "△ System menu", first: ["KeyV", "Mouse1"], what: "Opens Status, Relations and the rest of the menu. In battle it opens the large map.", bits: 0x1000),
            Action(id: "skip", name: "Skip text (hold)", first: ["ControlLeft"], what: "Runs through the text for as long as you hold it. It stops at a choice.", not: wheel, bits: 0x2000000),
            Action(id: "square", name: "□ Square", first: ["KeyC"], what: "The □ button of the PSP.", bits: 0x8000),
            Action(id: "l", name: "L trigger", first: ["KeyQ"], what: "The left trigger of the PSP.", bits: 0x100),
            Action(id: "r", name: "R trigger", first: ["KeyE"], what: "The right trigger of the PSP.", bits: 0x200),
            Action(id: "start", name: "Start", first: ["KeyP"], what: "The START button of the PSP.", bits: 0x8),
            Action(id: "select", name: "Select", first: ["KeyO"], what: "The SELECT button of the PSP.", bits: 0x1)
        ]), ("App", [
            Action(id: "fullscreen", name: "Fullscreen", first: ["KeyF"], what: "Fills the screen with the game, and leaves fullscreen again.", not: "^(Wheel|Escape|Control)"),
            Action(id: "settings", name: "Settings", first: ["KeyM"], what: "Opens picture size, sound, controls and copies of your saves.", not: "^(Wheel|Control)")
        ])]
    ]
    static let actions = columns.flatMap { $0.flatMap(\.actions) }
    static func action(_ id: String) -> Action { actions.first { $0.id == id }! }

    @Published private(set) var bound: [String: [String]]
    var onChange: () -> Void = {}
    private static let store = "controls"

    init() {
        bound = Self.beginning
        let kept = UserDefaults.standard.dictionary(forKey: Self.store) ?? [:]
        for action in Self.actions {
            guard let codes = kept[action.id] as? [String] else { continue }
            var good: [String] = []
            for code in codes where code.range(of: "^[A-Z][A-Za-z0-9]{0,30}$", options: .regularExpression) != nil && !good.contains(code) { good.append(code) }
            bound[action.id] = Array(good.prefix(Self.room))
        }
        // B came to Esc later. A table from before gets it too, unless its player changed that line or uses B for something.
        if !kept.isEmpty, kept["withB"] == nil, bound["escape"] == ["Escape"], !bound.values.contains(where: { $0.contains("KeyB") }) { bound["escape"] = ["Escape", "KeyB"] }
        // Another keyboard layout has other letters on the keys.
        DistributedNotificationCenter.default().addObserver(forName: NSNotification.Name(kTISNotifySelectedKeyboardInputSourceChanged as String), object: nil, queue: .main) { [weak self] _ in
            self?.objectWillChange.send()
            self?.onChange()
        }
    }

    // ---- The table ----

    static let beginning = Dictionary(uniqueKeysWithValues: actions.map { ($0.id, $0.first) })
    var isChanged: Bool { bound != Self.beginning }
    // These pairs do the same and count as one key.
    private static let twins = ["NumpadEnter": "Enter", "ShiftRight": "ShiftLeft", "ControlRight": "ControlLeft"]
    static func plain(_ code: String) -> String { twins[code] ?? code }

    func codes(_ id: String) -> [String] { bound[id] ?? [] }
    func bits(_ code: String) -> UInt32 {
        let plain = Self.plain(code)
        return Self.actions.reduce(0) { codes($1.id).contains(plain) ? $0 | $1.bits : $0 }
    }
    /// What an input does in the app itself: "fullscreen", "settings" or nothing
    func page(_ code: String) -> String? { Self.actions.first { $0.bits == 0 && codes($0.id).contains(Self.plain(code)) }?.id }
    /// The input that stands for an action in a text or picture: the one that was written for, or else the first it has
    func key(of id: String, _ code: String) -> String { codes(id).contains(code) ? code : codes(id).first ?? "" }

    private func keep() {
        if isChanged { UserDefaults.standard.set(bound.merging(["withB": []]) { mine, _ in mine }, forKey: Self.store) } else { UserDefaults.standard.removeObject(forKey: Self.store) }
        onChange()
    }
    func put(_ all: [String: [String]]) {
        bound = all
        keep()
    }
    func remove(_ id: String, _ slot: Int) -> String {
        let gone = bound[id]!.remove(at: slot)
        keep()
        return gone
    }
    private static func clash(_ a: Action, _ b: Action) -> Bool { a.id != b.id && !(a.pointer && b.pointer) }
    static func refuses(_ action: Action, _ code: String) -> Bool { !action.not.isEmpty && code.range(of: action.not, options: .regularExpression) != nil }

    /// Gives an action an input. Whatever had that input gets the one it replaces, if that is free then. Returns those
    /// others, each with what it has now, "" if the input was only taken away.
    func assign(_ id: String, _ slot: Int, _ code: String) -> [(action: Action, now: String)] {
        var mine = codes(id)
        let old = slot < mine.count ? mine[slot] : ""
        if let twin = mine.firstIndex(of: code) {
            if old.isEmpty || twin == slot { return [] }
            mine[twin] = old
        }
        if slot < mine.count { mine[slot] = code } else { mine.append(code) }
        bound[id] = mine
        var moved: [(Action, String)] = []
        for other in Self.actions {
            guard let at = codes(other.id).firstIndex(of: code), Self.clash(other, Self.action(id)) else { continue }
            let free = !old.isEmpty && !Self.refuses(other, old) && !codes(other.id).contains(old)
                && !Self.actions.contains { Self.clash($0, other) && codes($0.id).contains(old) }
            if free { bound[other.id]![at] = old } else { bound[other.id]!.remove(at: at) }
            moved.append((other, free ? old : ""))
        }
        keep()
        return moved
    }

    // ---- What an input is called ----

    private static let names = [
        "Mouse0": "Left click", "Mouse1": "Middle click", "Mouse2": "Right click", "Mouse3": "Side back", "Mouse4": "Side forward",
        "WheelUp": "Wheel up", "WheelDown": "Wheel down", "Escape": "Esc", "ShiftLeft": "Shift", "ControlLeft": "Ctrl", "PageUp": "Page up", "PageDown": "Page down",
        "ArrowUp": "↑", "ArrowDown": "↓", "ArrowLeft": "←", "ArrowRight": "→", "Backquote": "`", "Minus": "-", "Equal": "=", "BracketLeft": "[",
        "BracketRight": "]", "Backslash": "\\", "Semicolon": ";", "Quote": "'", "Comma": ",", "Period": ".", "Slash": "/", "IntlBackslash": "<",
        "NumpadAdd": "Num +", "NumpadSubtract": "Num -", "NumpadMultiply": "Num *", "NumpadDivide": "Num /", "NumpadDecimal": "Num ."
    ]
    private static let spoken = ["ArrowUp": "Up arrow", "ArrowDown": "Down arrow", "ArrowLeft": "Left arrow", "ArrowRight": "Right arrow"]

    private func named(_ code: String) -> String {
        if let name = Self.names[code] { return name }
        return code.replacingOccurrences(of: "^(Key|Digit)(?=.$)", with: "", options: .regularExpression)
            .replacingOccurrences(of: "^Numpad", with: "Num ", options: .regularExpression)
            .replacingOccurrences(of: "([a-z])(?=[A-Z])", with: "$1 ", options: .regularExpression)
    }
    func label(_ code: String) -> String { code.isEmpty ? "" : Keys.printed(code)?.uppercased() ?? named(code) }
    // For the app's own words. The game's texts and pictures of keys stay with plain letters.
    func shown(_ code: String) -> String { t(label(code)) }
    func spokenLabel(_ code: String) -> String { t(Self.spoken[code] ?? label(code)) }

    // The same in plain letters, for the texts of the game: "O umlaut" for the key with Ö. A French 2 has É on it as well.
    private static let marks: [Unicode.Scalar: String] = ["\u{300}": "grave", "\u{301}": "acute", "\u{302}": "hat", "\u{303}": "tilde", "\u{308}": "umlaut", "\u{30a}": "ring",
                                                          "\u{30c}": "caron", "\u{327}": "cedilla"]
    private static let signs = ["\u{b2}": "Squared", "\u{b4}": "Acute", "\u{a8}": "Umlaut", "\u{a7}": "Section", "\u{b0}": "Degree", "\u{c6}": "AE", "\u{152}": "OE", "\u{d8}": "O slash",
                                "\u{a1}": "Inverted !", "\u{bf}": "Inverted ?", "\u{ba}": "Ordinal", "\u{ab}": "Guillemet", "\u{bd}": "Half", "\\": "Backslash", "~": "Tilde"] // the game's font has a yen sign and a line above in these two places
    private func plainName(_ code: String) -> String {
        let name = label(code)
        if name.range(of: "^[ -~]+$", options: .regularExpression) != nil { return Self.signs[name] ?? name }
        if code.hasPrefix("Digit") { return named(code) }
        if Self.ownLetters.contains(name) { return name }
        let parts = Array(name.decomposedStringWithCanonicalMapping.unicodeScalars)
        if parts.count == 2, ("A"..."Z").contains(parts[0]), let mark = Self.marks[parts[1]] { return "\(parts[0]) \(mark)" }
        return Self.signs[name] ?? named(code)
    }
    // The game's font has a letter in the place of some signs: ñ in that of |, and in Spanish the accented ones in many more
    // (eva2_psp/tools/spanish_letters.py). desk.cpp puts these letters and the signs of double width in the game's code.
#if SPANISH
    private static let ownLetters: Set = ["Á", "É", "Í", "Ó", "Ú", "Ñ", "¿", "¡"], taken = "`^_{}|@#<>[]="
#else
    private static let ownLetters: Set<String> = [], taken = "|"
#endif
    /// What an input is called in a text inside the game, which shows plain letters only, twelve at most. A sign that has lost
    /// its place there is shown in the double width that Japanese text has.
    func spell(_ code: String) -> String {
        guard !code.isEmpty else { return "" }
        let name = Self.spoken[code] ?? plainName(code)
        if name.unicodeScalars.count == 1, Self.taken.contains(name), let wide = Unicode.Scalar(name.unicodeScalars.first!.value + 0xfee0) { return String(wide) }
        return String(name.prefix(12))
    }

    /// The inputs for circle, cross, square and triangle in the game's texts
    var onButtons: [String] {
        let escape = key(of: "escape", "Escape")
        return [key(of: "confirm", "Enter"), escape.isEmpty ? key(of: "cancel", "Backspace") : escape, key(of: "square", "KeyC"), key(of: "menu", "KeyV")]
    }
}

/// The keys of the Mac by the names that browsers have for them
enum Keys {
    private static let codes: [UInt16: String] = [
        0: "KeyA", 1: "KeyS", 2: "KeyD", 3: "KeyF", 4: "KeyH", 5: "KeyG", 6: "KeyZ", 7: "KeyX", 8: "KeyC", 9: "KeyV", 10: "IntlBackslash", 11: "KeyB", 12: "KeyQ", 13: "KeyW",
        14: "KeyE", 15: "KeyR", 16: "KeyY", 17: "KeyT", 18: "Digit1", 19: "Digit2", 20: "Digit3", 21: "Digit4", 22: "Digit6", 23: "Digit5", 24: "Equal", 25: "Digit9",
        26: "Digit7", 27: "Minus", 28: "Digit8", 29: "Digit0", 30: "BracketRight", 31: "KeyO", 32: "KeyU", 33: "BracketLeft", 34: "KeyI", 35: "KeyP", 36: "Enter", 37: "KeyL",
        38: "KeyJ", 39: "Quote", 40: "KeyK", 41: "Semicolon", 42: "Backslash", 43: "Comma", 44: "Slash", 45: "KeyN", 46: "KeyM", 47: "Period", 48: "Tab", 49: "Space",
        50: "Backquote", 51: "Backspace", 53: "Escape", 56: "ShiftLeft", 59: "ControlLeft", 60: "ShiftRight", 62: "ControlRight", 65: "NumpadDecimal", 67: "NumpadMultiply",
        69: "NumpadAdd", 71: "NumLock", 75: "NumpadDivide", 76: "NumpadEnter", 78: "NumpadSubtract", 81: "NumpadEqual", 82: "Numpad0", 83: "Numpad1", 84: "Numpad2",
        85: "Numpad3", 86: "Numpad4", 87: "Numpad5", 88: "Numpad6", 89: "Numpad7", 91: "Numpad8", 92: "Numpad9", 93: "IntlYen", 94: "IntlRo", 96: "F5", 97: "F6", 98: "F7", 99: "F3",
        100: "F8", 101: "F9", 103: "F11", 105: "F13", 106: "F16", 107: "F14", 109: "F10", 111: "F12", 113: "F15", 114: "Help", 115: "Home", 116: "PageUp", 117: "Delete",
        118: "F4", 119: "End", 120: "F2", 121: "PageDown", 122: "F1", 123: "ArrowLeft", 124: "ArrowRight", 125: "ArrowDown", 126: "ArrowUp"
    ]
    private static let numbers = Dictionary(uniqueKeysWithValues: codes.map { ($0.value, $0.key) })
    static func number(_ code: String) -> UInt16? { numbers[code] }
    static func code(_ event: NSEvent) -> String? { codes[event.keyCode] }

    /// Shift and Ctrl come as a change of what is held: which of them it was, and whether it went down
    static func modifier(_ event: NSEvent) -> (code: String, down: Bool)? {
        let bits: [UInt16: UInt] = [56: 0x2, 60: 0x4, 59: 0x1, 62: 0x2000] // NX_DEVICELSHIFTKEYMASK and so on
        guard let bit = bits[event.keyCode], let code = codes[event.keyCode] else { return nil }
        return (code, event.modifierFlags.rawValue & bit != 0)
    }

    /// What is printed on a key that writes something: KeyW is Z on a French keyboard.
    static func printed(_ code: String) -> String? {
        guard let number = numbers[code], code.range(of: "^(Key.|Digit.|Back(quote|slash)|Minus|Equal|Bracket.*|Semicolon|Quote|Comma|Period|Slash|Intl.*)$", options: .regularExpression) != nil,
              let source = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(), let property = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData) else { return nil }
        let data = Unmanaged<CFData>.fromOpaque(property).takeUnretainedValue() as Data
        var dead: UInt32 = 0, length = 0, characters = [UniChar](repeating: 0, count: 4)
        let status = data.withUnsafeBytes { bytes in
            UCKeyTranslate(bytes.baseAddress!.assumingMemoryBound(to: UCKeyboardLayout.self), number, UInt16(kUCKeyActionDisplay), 0, UInt32(LMGetKbdType()),
                           OptionBits(kUCKeyTranslateNoDeadKeysMask), &dead, characters.count, &length, &characters)
        }
        let text = String(utf16CodeUnits: characters, count: length).trimmingCharacters(in: .whitespacesAndNewlines.union(.controlCharacters))
        return status == noErr && !text.isEmpty ? text : nil
    }
}
