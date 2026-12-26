import AppKit

/// What lies over the game and waits for an answer: messages, one after the other, and the game's list of saves
/// (shell.html of the browser version, from "asked" to pspSaveDialog).
final class Panels: ObservableObject {
    static let shared = Panels()
    // Buttons of the PSP, and what else answers
    static let up: UInt32 = 0x10 | 0x80000, down: UInt32 = 0x40 | 0x100000, left: UInt32 = 0x80, right: UInt32 = 0x20
    static let confirm: UInt32 = 0x2000, cancel: UInt32 = 0x4000 | 0x10000 | 0x40000, remove: UInt32 = 0x1000

    struct Notice: Identifiable {
        let id = UUID()
        var title = ""
        let text: String, buttons: [String]
        var first = 0
        var byGame = false // or else the game stands still meanwhile
        let answer: (Int) -> Void // the number of the button, or -1 for back
    }
    struct Slot {
        let number: Int // what the game calls it, also after one was deleted
        let name: String, title: String, subtitle: String, detail: String, time: Double
        let icon: NSImage?
        var exists: Bool

        // The game names its folders "_USR0000" and on, which is no name to show.
        var placeName: String {
            guard name.hasPrefix("_USR"), name.count == 8, let number = Int(name.dropFirst(4)) else { return name }
            return t("Slot %d", number + 1)
        }
        var head: String { !exists ? t("New save") : !subtitle.isEmpty ? subtitle : !title.isEmpty ? title : placeName }
        var words: String { exists ? detail.replacingOccurrences(of: "\\s*\\n\\s*", with: "\n", options: .regularExpression).trimmingCharacters(in: .whitespacesAndNewlines) : placeName }
        var when: String { exists && time > 0 ? DateFormatter.localizedString(from: Date(timeIntervalSince1970: time), dateStyle: .medium, timeStyle: .short) : "" }
    }
    struct List {
        let game: String, mode: String
        var slots: [Slot]
        var index: Int
        var confirming = false, deleting = false

        private var deletes: Bool { mode == "delete" || deleting }
        var title: String { t(confirming ? (deletes ? "Delete this save?" : "Overwrite this save?") : ["save": "Save game", "delete": "Delete saved data"][mode] ?? "Load game") }
        var verb: String { t(confirming ? (deletes ? "Delete" : "Overwrite") : ["save": "Save", "delete": "Delete"][mode] ?? "Load") }
        var canDelete: Bool { !confirming && mode != "delete" && slots[index].exists }
    }

    @Published private(set) var notices: [Notice] = []
    @Published private(set) var chosen = 0
    @Published private(set) var list: List?
    @Published private(set) var hint = ""      // the notice in fullscreen; "" is none
    @Published private(set) var unlocked = "" // scenarios that have just opened
    @Published var speed = ""
    var isOpen: Bool { !notices.isEmpty || list != nil }
    /// The game waits for something that is not its own.
    var stops: Bool { notices.contains { !$0.byGame } }
    var opened: () -> Void = {}, changed: () -> Void = {}

    func ask(_ notice: Notice) {
        notices.append(notice)
        if notices.count == 1 { chosen = notice.first }
        opened()
        changed()
    }
    func choose(_ button: Int) { chosen = button }
    func answer(_ button: Int) {
        guard !notices.isEmpty else { return }
        let notice = notices.removeFirst()
        chosen = notices.first?.first ?? 0
        notice.answer(button)
        changed()
    }

    /// A key, or a button of a gamepad. One that is held repeats; that moves along the choices but answers nothing.
    func press(_ buttons: UInt32, again: Bool = false) {
        if let notice = notices.first {
            let step = buttons & (Self.up | Self.left) != 0 ? -1 : buttons & (Self.down | Self.right) != 0 ? 1 : 0
            if step != 0 { chosen = (chosen + step + notice.buttons.count) % notice.buttons.count }
            else if again { return }
            else if buttons & Self.confirm != 0 { answer(chosen) }
            else if buttons & Self.cancel != 0 { answer(-1) }
        } else if list != nil {
            if buttons & Self.up != 0 { move(-1) }
            else if buttons & Self.down != 0 { move(1) }
            else if again { return }
            else if buttons & Self.remove != 0 { askDelete() }
            else if buttons & Self.confirm != 0 { confirmSave() }
            else if buttons & Self.cancel != 0 { cancelSave() }
        }
    }

    // ---- The list of saves ----

    func saves(_ json: String) {
        let info = (try? JSONSerialization.jsonObject(with: Data(json.utf8))) as? [String: Any] ?? [:]
        let game = info["game"] as? String ?? ""
        let slots = (info["slots"] as? [[String: Any]] ?? []).enumerated().map { n, one in
            let name = one["name"] as? String ?? "", exists = one["exists"] as? Bool ?? false
            return Slot(number: n, name: name, title: one["title"] as? String ?? "", subtitle: one["subtitle"] as? String ?? "",
                        detail: one["detail"] as? String ?? "", time: (one["time"] as? NSNumber)?.doubleValue ?? 0,
                        icon: exists ? NSImage(contentsOf: Saves.folder.appendingPathComponent(game + name).appendingPathComponent("ICON0.PNG")) : nil, exists: exists)
        }
        guard !slots.isEmpty else {
            ask(Notice(text: t("There is no saved data."), buttons: [t("OK")], byGame: true) { _ in eva2_choose(-1) })
            return
        }
        list = List(game: game, mode: info["mode"] as? String ?? "load", slots: slots, index: min(max(info["focus"] as? Int ?? 0, 0), slots.count - 1))
        opened()
        changed()
    }
    private func close(_ choice: Int) {
        list = nil
        eva2_choose(Int32(choice))
        changed()
    }
    func move(_ step: Int) {
        guard let all = list else { return }
        select((all.index + step + all.slots.count) % all.slots.count)
    }
    func select(_ index: Int) {
        list?.index = index
        list?.confirming = false
        list?.deleting = false
    }
    // The game has no way to delete a save, so its lists have one of their own.
    func askDelete() {
        guard list?.canDelete == true else { return }
        list?.confirming = true
        list?.deleting = true
    }
    func confirmSave() {
        guard var all = list else { return }
        let slot = all.slots[all.index]
        if !all.confirming, all.mode == "delete" || (all.mode == "save" && slot.exists) {
            list?.confirming = true
            return
        }
        guard all.deleting else { close(slot.number); return }
        let gone = Saves.delete(all.game + slot.name)
        all.confirming = false
        all.deleting = false
        if gone {
            if all.mode == "save" { all.slots[all.index].exists = false } // the place stays, for a new save
            else { all.slots.remove(at: all.index) }
        }
        if all.slots.isEmpty { close(-1); return }
        all.index = min(all.index, all.slots.count - 1)
        list = all
    }
    func cancelSave() {
        guard let all = list else { return }
        if all.confirming { select(all.index) } else { close(-1) }
    }

    // ---- Words that go by themselves ----

    private var hintEnd: DispatchWorkItem?, unlockedEnd: DispatchWorkItem?
    func tell(_ text: String) {
        hintEnd?.cancel()
        hint = text
        guard !text.isEmpty else { return }
        let end = DispatchWorkItem { [weak self] in self?.hint = "" }
        hintEnd = end
        DispatchQueue.main.asyncAfter(deadline: .now() + 5, execute: end)
    }
    func announce(_ lines: String) {
        unlockedEnd?.cancel()
        unlocked = lines
        let end = DispatchWorkItem { [weak self] in self?.unlocked = "" }
        unlockedEnd = end
        DispatchQueue.main.asyncAfter(deadline: .now() + 8, execute: end)
    }
}
