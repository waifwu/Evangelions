import AppKit
import SwiftUI

/// What the player has set.
final class Settings: ObservableObject {
    static let shared = Settings()
    static let sizes = [(0, t("Automatic")), (1, "480 × 272"), (2, "960 × 544"), (3, "1440 × 816"), (4, "1920 × 1088")]
    static let rates = [(60, t("60 a second")), (30, t("As the game draws it"))]
    private let store = UserDefaults.standard

    @Published var scale: Int /* 0: automatic */ { didSet { store.set(scale, forKey: "scale"); changed() } }
    @Published var rate: Int { didSet { store.set(rate, forKey: "rate"); changed() } }
    @Published var sound: Bool { didSet { store.set(sound, forKey: "sound"); changed() } }
    @Published var showsSpeed: Bool { didSet { store.set(showsSpeed, forKey: "speed"); changed() } }
    /// The size that the engine has found for this Mac (native/picture_size.hpp of the Android app)
    @Published private(set) var found: Int
    var changed: () -> Void = {}

    init() {
        store.register(defaults: ["scale": 0, "found": 4, "rate": 60, "sound": true, "speed": false])
        scale = min(max(store.integer(forKey: "scale"), 0), 4)
        found = min(max(store.integer(forKey: "found"), 1), 4)
        rate = store.integer(forKey: "rate") == 30 ? 30 : 60
        sound = store.bool(forKey: "sound")
        showsSpeed = store.bool(forKey: "speed")
    }
    var forEngine: Eva2Settings {
        // The largest size of use: that of the largest screen
        let high = NSScreen.screens.map { min($0.frame.width * $0.backingScaleFactor / 480, $0.frame.height * $0.backingScaleFactor / 272) }.max() ?? 4
        let most = min(max(Int((high - 0.2).rounded(.up)), 1), 4)
        return Eva2Settings(scale: Int32(scale > 0 ? scale : min(found, most)), between: rate == 60, muted: !sound, automatic: scale == 0, most: Int32(most), limit: Int32(tooMuch))
    }
    /// One that was too much within the last day, or 0
    private var tooMuch: Int { (0...86400).contains(Date().timeIntervalSince1970 - store.double(forKey: "tooMuchAt")) ? store.integer(forKey: "tooMuch") : 0 }
    func foundOut(_ size: Int, limit: Int, settled: Bool) {
        found = size
        guard settled else { return }
        store.set(size, forKey: "found")
        if limit != tooMuch { store.set(Date().timeIntervalSince1970, forKey: "tooMuchAt") }
        store.set(limit, forKey: "tooMuch")
    }
    /// A size as the menu and the window name it
    func name(_ size: (Int, String)) -> String { size.0 == 0 && scale == 0 ? "\(size.1) (\(Settings.sizes[found].1))" : size.1 }
}

/// The settings window. The keys that open it close it again.
final class SettingsWindow: NSWindow {
    private let tabs = NSTabViewController()
    func show(tab: Int) { tabs.selectedTabViewItemIndex = tab }

    init(export: @escaping () -> Void, take: @escaping () -> Void, show: @escaping () -> Void, speak: @escaping (Int) -> Void) {
        super.init(contentRect: NSRect(x: 0, y: 0, width: 760, height: 560), styleMask: [.titled, .closable], backing: .buffered, defer: true)
        title = t("Settings")
        isReleasedWhenClosed = false
        collectionBehavior = [.fullScreenAuxiliary, .moveToActiveSpace]
        tabs.tabStyle = .toolbar
        func tab(_ name: String, _ symbol: String, _ view: some View) {
            let host = NSHostingController(rootView: view)
            host.sizingOptions = .preferredContentSize
            host.title = t(name)
            let item = NSTabViewItem(viewController: host)
            item.label = t(name)
            item.image = NSImage(systemSymbolName: symbol, accessibilityDescription: nil)
            tabs.addTabViewItem(item)
        }
        tab("Game", "gamecontroller", GameSettings(export: export, take: take, show: show, speak: speak))
        tab("Controls", "keyboard", ControlSettings())
        contentViewController = tabs
        toolbarStyle = .preference
        center()
    }
    override func keyDown(with event: NSEvent) {
        let plain = event.modifierFlags.intersection([.command, .option, .control]).isEmpty
        if plain, !event.isARepeat, let code = Keys.code(event), code == "Escape" || Bindings.shared.page(code) == "settings" { close() } else { super.keyDown(with: event) }
    }
}

private struct GameSettings: View {
    @ObservedObject var settings = Settings.shared
    let export: () -> Void, take: () -> Void, show: () -> Void, speak: (Int) -> Void

    var body: some View {
        Form {
            Section {
                Picker("Language", selection: Binding(get: { Language.now }, set: speak)) { ForEach(Language.all, id: \.0) { Text($0.1).tag($0.0) } }
            }
            Section("Picture and sound") {
                Picker("Picture size", selection: $settings.scale) { ForEach(Settings.sizes, id: \.0) { Text(settings.name($0)).tag($0.0) } }
                Picker("Frame rate", selection: $settings.rate) { ForEach(Settings.rates, id: \.0) { Text($0.1).tag($0.0) } }
                Toggle("Sound", isOn: $settings.sound)
                Toggle("Show the speed", isOn: $settings.showsSpeed)
            }
            Section("Saves") {
                LabeledContent("Copies as a ZIP file") {
                    Button("Export…", action: export)
                    Button("Import…", action: take)
                }
                LabeledContent("On this Mac") { Button("Show in Finder", action: show) }
                Text("The browser version and the apps for Android and Windows take and make the same ZIP files.").font(.callout).foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped).scrollDisabled(true).frame(width: 520).fixedSize(horizontal: false, vertical: true)
    }
}

/// Takes the next press as the new input of an action (the panel of web/bindings.js).
private final class Taking: ObservableObject {
    @Published var id = ""
    @Published var slot = 0
    @Published var said = ""
    @Published var undo: [String: [String]]?
    private var monitor: Any?, turned = 0.0, sayEnd: DispatchWorkItem?
    private let bindings = Bindings.shared
    var isWaiting: Bool { !id.isEmpty }

    /// A message stays for a while, the question until it is answered.
    func say(_ text: String) {
        sayEnd?.cancel()
        said = text
        guard !text.isEmpty, !isWaiting else { return }
        let end = DispatchWorkItem { [weak self] in self?.said = "" }
        sayEnd = end
        DispatchQueue.main.asyncAfter(deadline: .now() + 6, execute: end)
    }
    private func names(_ all: [Bindings.Action]) -> String {
        if Language.now == 1 { return all.map { "「\($0.name)」" }.joined(separator: "、") }
        return all.count < 2 ? all.first?.name ?? "" : all.dropLast().map(\.name).joined(separator: ", ") + " and " + all.last!.name
    }
    private func without(_ all: [Bindings.Action]) -> String {
        let none = all.filter { bindings.codes($0.id).isEmpty }
        return none.isEmpty ? "" : " " + t("Nothing is set for %@ now.", names(none))
    }

    func ask(_ action: Bindings.Action, _ slot: Int, in window: NSWindow?) {
        stop()
        id = action.id
        self.slot = slot
        turned = 0
        say(t("Press the new key or mouse button for %@.", action.name))
        monitor = NSEvent.addLocalMonitorForEvents(matching: [.keyDown, .flagsChanged, .leftMouseDown, .rightMouseDown, .otherMouseDown, .scrollWheel]) { [weak self, weak window] event in
            guard let self, self.isWaiting else { return event }
            guard event.window === window else { self.leave(); return event }
            return self.take(event) ? nil : event
        }
    }
    func stop() {
        if let monitor { NSEvent.removeMonitor(monitor) }
        monitor = nil
        id = ""
    }
    func leave() {
        guard isWaiting else { return }
        stop()
        say("")
    }
    func remove() {
        let action = Bindings.action(id), gone = bindings.remove(id, slot)
        undo = nil
        stop()
        say(t("%1$@ no longer works for %2$@.", bindings.shown(gone), action.name) + without([action]))
    }
    func reset() {
        if let undo {
            self.undo = nil
            bindings.put(undo)
            say(t("Your own controls are back."))
        } else {
            undo = bindings.bound
            bindings.put(Bindings.beginning)
            say(t("All controls are back to how they began."))
        }
    }

    /// Whether the event was meant for this
    private func take(_ event: NSEvent) -> Bool {
        switch event.type {
        case .keyDown:
            if !event.modifierFlags.intersection([.command, .option]).isEmpty { return false }
            if event.isARepeat { return true }
            guard let code = Keys.code(event) else { return true }
            set(code)
        case .flagsChanged:
            guard let (code, down) = Keys.modifier(event) else {
                say(t("That key belongs to the Mac. Press another one for %@.", Bindings.action(id).name))
                return true
            }
            if down { set(code) }
        case .scrollWheel:
            turned -= event.hasPreciseScrollingDeltas ? event.scrollingDeltaY : event.scrollingDeltaY * 33
            if abs(turned) < 40 { return true }
            set(turned > 0 ? "WheelDown" : "WheelUp")
        default:
            guard let content = event.window?.contentView, let at = event.window.map({ _ in content.convert(event.locationInWindow, from: nil) }), content.bounds.contains(at) else { leave(); return false }
            if event.type == .leftMouseDown, content.bounds.height - (content.isFlipped ? at.y : content.bounds.height - at.y) < 64 { return false } // Remove and Cancel
            set("Mouse\([0, 2, 1][safe: event.buttonNumber] ?? event.buttonNumber)")
        }
        return true
    }
    private func set(_ input: String) {
        let action = Bindings.action(id), code = Bindings.plain(input)
        if Bindings.refuses(action, code) {
            turned = 0
            say(t("%1$@ cannot do that. Press something else for %2$@.", bindings.shown(code), action.name))
            return
        }
        let moved = bindings.assign(id, slot, code), swapped = moved.filter { !$0.now.isEmpty }, lost = moved.filter { $0.now.isEmpty }.map(\.action)
        undo = nil
        var text = t("%1$@ is now %2$@.", action.name, bindings.shown(code))
        if let first = swapped.first { text += " " + t(swapped.count > 1 ? "%1$@ have %2$@ instead." : "%1$@ has %2$@ instead.", names(swapped.map(\.action)), bindings.shown(first.now)) }
        if !lost.isEmpty { text += " " + t("It no longer works for %@.", names(lost)) + without(lost) }
        stop()
        say(text)
    }
}

private struct ControlSettings: View {
    @ObservedObject var bindings = Bindings.shared
    @StateObject private var taking = Taking()
    @State private var shown = ""

    var body: some View {
        VStack(spacing: 0) {
            HStack(alignment: .top, spacing: 14) {
                ForEach(Array(Bindings.columns.enumerated()), id: \.offset) { _, column in
                    VStack(spacing: 12) {
                        ForEach(column, id: \.name) { group in
                            GroupBox(label: Text(t(group.name)).font(.headline)) {
                                VStack(spacing: 0) { ForEach(group.actions, id: \.id) { line($0) } }.padding(.horizontal, 6).padding(.vertical, 3)
                            }
                        }
                    }.frame(width: 384)
                }
            }.padding(16)
            Divider()
            HStack(spacing: 10) {
                Text(!taking.said.isEmpty ? taking.said : shown.isEmpty ? t("Click a key to change it, or + to add one. Gamepads work too.") : Bindings.action(shown).what)
                    .font(.callout).foregroundStyle(taking.said.isEmpty ? .secondary : .primary).lineLimit(2).frame(maxWidth: .infinity, alignment: .leading)
                if taking.isWaiting {
                    if taking.slot < bindings.codes(taking.id).count { Button("Remove") { taking.remove() } }
                    Button("Cancel") { taking.leave() }
                } else {
                    Button(t(taking.undo == nil ? "Defaults" : "Undo")) { taking.reset() }.disabled(taking.undo == nil && !bindings.isChanged)
                }
            }.padding(.horizontal, 16).frame(height: 58)
        }
        .fixedSize().onDisappear { taking.leave(); taking.undo = nil }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didResignKeyNotification)) { _ in taking.leave() }
    }

    private func line(_ action: Bindings.Action) -> some View {
        HStack(spacing: 5) {
            Text(action.name)
            Spacer(minLength: 8)
            let codes = bindings.codes(action.id)
            ForEach(0..<min(codes.count + 1, Bindings.room), id: \.self) { slot in
                let code = codes[safe: slot], waits = taking.id == action.id && taking.slot == slot
                Button { taking.ask(action, slot, in: NSApp.keyWindow) } label: {
                    Text(code.map(bindings.shown) ?? "+").font(.system(size: 12, weight: .medium)).frame(minWidth: 14)
                }
                .buttonStyle(.bordered).controlSize(.small).tint(waits ? .accentColor : nil)
                .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(waits ? Color.accentColor : .clear, lineWidth: 2))
                .accessibilityLabel(code.map { t("%1$@: %2$@. Change", action.name, bindings.spokenLabel($0)) } ?? t("Add a key for %@", action.name))
            }
        }
        .frame(height: 26).contentShape(Rectangle()).onHover { if !taking.isWaiting { shown = $0 ? action.id : shown == action.id ? "" : shown } }
    }
}
