import AppKit
import UniformTypeIdentifiers

private func theApp() -> AppDelegate { NSApp.delegate as! AppDelegate }

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuItemValidation {
    private let settings = Settings.shared, panels = Panels.shared, bindings = Bindings.shared, updater = Updater.shared
    private(set) var window: NSWindow!
    private(set) var game: GameView!
    private lazy var settingsWindow: SettingsWindow = {
        let made = SettingsWindow(export: { [weak self] in self?.exportSaves(nil) }, take: { [weak self] in self?.importSaves(nil) }, show: { [weak self] in self?.showSaves(nil) },
                                  speak: { [weak self] in self?.speak($0) })
        made.delegate = self
        return made
    }()
    private var ready = false, hintDue = false, leaving = false, restarting = false
    private var awake: NSObjectProtocol?, speedTimer: Timer?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let given = UserDefaults.standard // -game <folder> and -saves <folder>, for the tests
        if let folder = given.string(forKey: "saves") { Saves.memoryStick = URL(fileURLWithPath: folder) }
        Saves.prepare()
        NSApp.mainMenu = menu()
        makeWindow()
        connect()
        eva2_start(host(), given.string(forKey: "game") ?? Bundle.main.resourcePath! + "/game", Saves.memoryStick.path, Int32(Language.now), settings.forEngine)
        tellOptions()
        KeyArt.tellEngine()
        Gamepads.shared.start()
        updater.start()
#if TESTS
        script = given.string(forKey: "script").map { Script($0, self) }
        script?.play()
        if Self.quiet { return }
#endif
        NSApp.activate()
    }
#if TESTS
    static let quiet = UserDefaults.standard.bool(forKey: "quiet")
    private var script: Script?
#endif

    private func makeWindow() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 960, height: 544), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = Edition.title
        window.isReleasedWhenClosed = false
        window.backgroundColor = .black
        window.collectionBehavior = .fullScreenPrimary
        window.contentAspectRatio = NSSize(width: 480, height: 272)
        window.contentMinSize = NSSize(width: 480, height: 272)
        window.delegate = self
        game = GameView(frame: NSRect(x: 0, y: 0, width: 960, height: 544))
        let over = PanelsHost(rootView: PanelsView())
        over.frame = game.bounds
        over.autoresizingMask = [.width, .height]
        over.sizingOptions = []
        game.addSubview(over)
        window.contentView = game
        window.center()
        window.setFrameAutosaveName("game")
        window.makeFirstResponder(game)
#if TESTS
        if Self.quiet {
            window.setFrameAutosaveName("")
            window.orderBack(nil)
            return
        }
#endif
        window.makeKeyAndOrderFront(nil)
        if UserDefaults.standard.bool(forKey: "fullscreen") { window.toggleFullScreen(nil) }
    }

    private func connect() {
        game.onPage = { [weak self] page in
            if page == "fullscreen" { self?.window.toggleFullScreen(nil) } else { self?.openSettings(nil) }
        }
        settings.changed = { [weak self] in
            guard let self else { return }
            eva2_set(self.settings.forEngine)
            self.tellOptions()
            self.showSpeed()
        }
        bindings.onChange = { KeyArt.tellEngine() }
        panels.opened = { [weak self] in
            self?.settingsWindow.close()
            self?.game.letGo()
        }
        panels.changed = { [weak self] in
            self?.updateRunning()
            self?.game.updatePointer()
            Gamepads.shared.read()
            self?.showHint()
        }
        Gamepads.shared.pressed = { [weak self] in self?.panels.press($0) }
        updater.show = { [weak self] in self?.updateLine.title = Updater.shared.menuLine }
        showSpeed()
    }

    // ---- From the engine ----

    /// The engine calls from its own thread, and a C function cannot hold on to anything.
    private func host() -> Eva2Host {
        var host = Eva2Host()
        host.message = { words, question, no in
            let text = String(cString: words!)
            DispatchQueue.main.async {
                Panels.shared.ask(.init(text: text, buttons: question ? [t("Yes"), t("No")] : [t("OK")], first: question && no ? 1 : 0, byGame: true) { eva2_answer($0 < 0 ? 3 : Int32($0 + 1)) })
            }
        }
        host.saves = { words in
            let json = String(cString: words!)
            DispatchQueue.main.async { Panels.shared.saves(json) }
        }
        host.unlocked = { words in
            let lines = String(cString: words!)
            DispatchQueue.main.async { Panels.shared.announce(lines) }
        }
        host.stopped = { words in
            let reason = String(cString: words!)
            DispatchQueue.main.async { theApp().stopped(reason) }
        }
        host.save_failed = { full in
            DispatchQueue.main.async {
                Panels.shared.ask(.init(title: t("Not saved"), text: t(full ? "The Mac has no room left. Make some, then save again." : "The save could not be written. Try it again.") + "\n\n" + t("What was saved before is still there."), buttons: [t("OK")]) { _ in })
            }
        }
        host.scale = { size, limit, settled in DispatchQueue.main.async { Settings.shared.foundOut(Int(size), limit: Int(limit), settled: settled) } }
        host.chosen = { row, value in DispatchQueue.main.async { theApp().chosen(Eva2Row(UInt32(row)), Int(value)) } }
        host.pointer = { shape in DispatchQueue.main.async { theApp().game.showPointer(Int(shape)) } }
        host.ready = {
            DispatchQueue.main.async {
                theApp().ready = true
                theApp().showHint()
            }
        }
        return host
    }
    private func stopped(_ reason: String) {
        panels.ask(.init(title: t("The game has stopped"), text: t(reason.isEmpty ? "It ended by itself." : reason), buttons: [t("Back to title"), t("Quit")]) { [weak self] in
            if $0 == 1 { self?.leave() } else { self?.restart { self?.stopped(reason) } }
        })
    }

    // ---- When it runs ----

    /// The game stands still while nobody sees it, behind the settings, and while the app itself has something to say.
    private func updateRunning() {
        var seen = window.occlusionState.contains(.visible)
#if TESTS
        seen = seen || Self.quiet
#endif
        let runs = seen && !restarting && !panels.stops && NSApp.modalWindow == nil && window.attachedSheet == nil && !(settingsWindow.isVisible && settingsWindow.isKeyWindow)
        eva2_run(runs)
        // Somebody who plays with a gamepad touches no key for a long time.
        var active = NSApp.isActive
#if TESTS
        active = active || Self.quiet // or the Mac slows down the one that started itself again
#endif
        if runs, active, awake == nil {
            awake = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical, .idleDisplaySleepDisabled], reason: "The game is running")
        } else if !runs || !active, let one = awake {
            ProcessInfo.processInfo.endActivity(one)
            awake = nil
        }
    }
    func windowDidChangeOcclusionState(_ notification: Notification) { updateRunning() }
    func windowDidBecomeKey(_ notification: Notification) {
        updateRunning()
        if notification.object as? NSWindow === window { Gamepads.shared.read() }
    }
    func windowDidResignKey(_ notification: Notification) {
        if notification.object as? NSWindow === window {
            game.letGo()
            NSCursor.arrow.set()
        }
        DispatchQueue.main.async { self.updateRunning() } // once another window has become the one with the keys
    }
    func windowWillClose(_ notification: Notification) { DispatchQueue.main.async { self.updateRunning() } }
    func applicationDidBecomeActive(_ notification: Notification) { updateRunning() }
    func applicationDidResignActive(_ notification: Notification) { updateRunning() }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        if sender !== window { return true }
        NSApp.terminate(nil)
        return false
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard !leaving, eva2_in_play() else { return .terminateNow }
        let alert = NSAlert()
        alert.messageText = t("Quit the game?")
        alert.informativeText = t("What you have not saved will be lost.")
        alert.addButton(withTitle: t("Quit"))
        alert.addButton(withTitle: t("Cancel"))
        eva2_run(false)
        game.letGo()
#if TESTS
        if Self.quiet { alert.window.alphaValue = 0 }
#endif
        let quits = alert.runModal() == .alertFirstButtonReturn
        if !quits { updateRunning() }
        return quits ? .terminateNow : .terminateCancel
    }
    /// The usual way out clears the engine's memory while its threads still run, which would end in a crash.
    func applicationWillTerminate(_ notification: Notification) {
        eva2_end()
        window.saveFrame(usingName: "game")
        UserDefaults.standard.synchronize()
        _exit(0)
    }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }
    func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool { true }

    func leave() {
        leaving = true
        NSApp.terminate(nil)
    }
    /// The engine lives as long as its process, so the title screen comes with a new one.
    /// What this start was told, but for the language, which may have been changed since.
    private static var argumentsAgain: [String] {
        var all = Array(CommandLine.arguments.dropFirst())
        if let at = all.firstIndex(of: "-AppleLanguages") { all.removeSubrange(at..<min(at + 2, all.count)) }
        #if TESTS
        if let at = all.firstIndex(of: "-script"), let next = all.firstIndex(of: "-then"), all.indices.contains(next + 1) { all[at + 1] = all[next + 1] }
        #endif
        return all
    }
    /// If the Mac cannot open the app again, because it was moved for instance, this one goes on.
    private func restart(_ otherwise: @escaping () -> Void = {}) {
        restarting = true
        updateRunning()
        _ = eva2_settle() // the new one reads the saves
        let how = NSWorkspace.OpenConfiguration()
        how.createsNewApplicationInstance = true
        how.arguments = Self.argumentsAgain
        #if TESTS
        how.activates = !Self.quiet
        #endif
        NSWorkspace.shared.openApplication(at: Bundle.main.bundleURL, configuration: how) { _, error in
            DispatchQueue.main.async {
                guard let error else { self.leave(); return }
                self.restarting = false
                self.tellOptions()
                self.panels.ask(.init(text: t("The app could not open itself again. Quit it and open it yourself.") + "\n\n" + error.localizedDescription, buttons: [t("OK")]) { _ in otherwise() })
            }
        }
    }

    // ---- Fullscreen ----

    func windowDidEnterFullScreen(_ notification: Notification) {
        UserDefaults.standard.set(true, forKey: "fullscreen")
        hintDue = true
        showHint()
        game.updatePointer()
        tellOptions()
    }
    func windowDidExitFullScreen(_ notification: Notification) { tellOptions() }
    func windowDidFailToEnterFullScreen(_ window: NSWindow) { tellOptions() }
    func windowWillExitFullScreen(_ notification: Notification) {
        UserDefaults.standard.set(false, forKey: "fullscreen")
        hintDue = false
        panels.tell("")
    }
    /// Names the key that leaves fullscreen, once the game is there and nothing lies over it.
    private func showHint() {
        guard hintDue, ready, !panels.isOpen, window.styleMask.contains(.fullScreen) else { return }
        hintDue = false
        let key = bindings.label(bindings.key(of: "fullscreen", "KeyF"))
        panels.tell(t("Press |%@| to exit fullscreen", key.isEmpty ? "⌃⌘F" : t(key)))
    }

    // ---- The app's rows in the game's Options ----

    private func tellOptions() {
        let shown: [Eva2Row] = (Language.canChange ? [EVA2_LANGUAGE] : [])
            + [EVA2_AUTOMATIC_SIZE, EVA2_RATE, EVA2_FULLSCREEN, EVA2_SOUND, EVA2_SPEED, EVA2_CONTROLS, EVA2_EXPORT, EVA2_IMPORT, EVA2_FOLDER, EVA2_UPDATE, EVA2_TITLE]
        var values = [Int32](repeating: 0, count: Int(EVA2_ROWS.rawValue))
        let holds: [(Eva2Row, Int)] = [(EVA2_LANGUAGE, Language.now), (EVA2_AUTOMATIC_SIZE, settings.scale), (EVA2_RATE, settings.rate == 60 ? 0 : 1),
                                       (EVA2_FULLSCREEN, window.styleMask.contains(.fullScreen) ? 1 : 0), (EVA2_SOUND, settings.sound ? 1 : 0), (EVA2_SPEED, settings.showsSpeed ? 1 : 0)]
        for (row, value) in holds { values[Int(row.rawValue)] = Int32(value) }
        eva2_options(shown.reduce(0) { $0 | 1 << $1.rawValue }, values)
    }
    fileprivate func chosen(_ row: Eva2Row, _ value: Int) {
        switch row {
        case EVA2_LANGUAGE: speak(value)
        case EVA2_AUTOMATIC_SIZE: settings.scale = value
        case EVA2_RATE: settings.rate = value == 0 ? 60 : 30
        #if TESTS
        case EVA2_FULLSCREEN where Self.quiet: print("[script] full screen:", value) // not on the screen of who works at this Mac
        #endif
        case EVA2_FULLSCREEN: if window.styleMask.contains(.fullScreen) != (value == 1) { window.toggleFullScreen(nil) }
        case EVA2_SOUND: settings.sound = value == 1
        case EVA2_SPEED: settings.showsSpeed = value == 1
        case EVA2_CONTROLS:
            openSettings(nil)
            settingsWindow.show(tab: 1)
        case EVA2_EXPORT: exportSaves(nil)
        case EVA2_IMPORT: importSaves(nil)
        case EVA2_FOLDER: showSaves(nil)
        case EVA2_UPDATE: updater.press()
        case EVA2_TITLE: backToTitle(nil)
        default: break
        }
    }

    // ---- The language ----

    /// The game and the app's own words change with a new start.
    private func speak(_ number: Int) {
        guard number != Language.now else { return }
        func change() {
            Language.choose(number)
            restart()
        }
        settingsWindow.close()
        guard eva2_in_play() else { change(); return }
        panels.ask(.init(text: t("The game starts again in the other language.") + "\n\n" + t("What you have not saved will be lost."), buttons: [t("Start again"), t("Keep playing")], first: 1) { [weak self] in
            if $0 == 0 { change() } else { self?.tellOptions() }
        })
    }

    // ---- The menus ----

    private lazy var updateLine = NSMenuItem(title: updater.menuLine, action: #selector(update(_:)), keyEquivalent: "")

    private func menu() -> NSMenu {
        let bar = NSMenu()
        func add(_ name: String, _ items: [NSMenuItem]) -> NSMenu {
            let menu = NSMenu(title: t(name))
            menu.items = items
            let item = NSMenuItem()
            item.submenu = menu
            bar.addItem(item)
            return menu
        }
        func item(_ name: String, _ action: Selector?, _ key: String = "", _ flags: NSEvent.ModifierFlags = .command, tag: Int = 0) -> NSMenuItem {
            let made = NSMenuItem(title: t(name), action: action, keyEquivalent: key)
            made.keyEquivalentModifierMask = flags
            made.tag = tag
            return made
        }
        func choices(_ name: String, _ all: [(Int, String)], _ action: Selector) -> NSMenuItem {
            let made = NSMenuItem(title: t(name), action: nil, keyEquivalent: "")
            made.submenu = NSMenu(title: t(name))
            made.submenu!.items = all.map { item($0.1, action, tag: $0.0) }
            return made
        }
        let line = NSMenuItem.separator
        _ = add("Evangelion 2", [
            item("About Evangelion 2", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), updateLine, line(),
            item("Settings…", #selector(openSettings(_:)), ","), line(),
            item("Hide Evangelion 2", #selector(NSApplication.hide(_:)), "h"), item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item("Show All", #selector(NSApplication.unhideAllApplications(_:))), line(), item("Quit Evangelion 2", #selector(NSApplication.terminate(_:)), "q")
        ])
        _ = add("Game", [
            item("Back to Title…", #selector(backToTitle(_:))), line(), item("Export Saves…", #selector(exportSaves(_:)), "e"), item("Import Saves…", #selector(importSaves(_:)), "i"),
            item("Show Saves in Finder", #selector(showSaves(_:)))
        ])
        _ = add("View", [
            item("Sound", #selector(toggleSound(_:)), "s", [.command, .shift]), line(), choices("Picture Size", Settings.sizes, #selector(chooseSize(_:))),
            choices("Frame Rate", Settings.rates, #selector(chooseRate(_:))), item("Show the Speed", #selector(toggleSpeed(_:))), line()
        ] + (Language.canChange ? [choices("Language", Language.all, #selector(chooseLanguage(_:))), line()] : []) + [
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])
        ])
        NSApp.windowsMenu = add("Window", [
            item("Close", #selector(NSWindow.performClose(_:)), "w"), item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), item("Zoom", #selector(NSWindow.performZoom(_:)))
        ])
        return bar
    }
    func validateMenuItem(_ item: NSMenuItem) -> Bool {
        switch item.action {
        case #selector(toggleSound(_:)): item.state = settings.sound ? .on : .off
        case #selector(toggleSpeed(_:)): item.state = settings.showsSpeed ? .on : .off
        case #selector(chooseSize(_:)):
            item.state = item.tag == settings.scale ? .on : .off
            item.title = settings.name(Settings.sizes[item.tag])
        case #selector(chooseRate(_:)): item.state = item.tag == settings.rate ? .on : .off
        case #selector(chooseLanguage(_:)):
            item.state = item.tag == Language.now ? .on : .off
            return !panels.isOpen && window.attachedSheet == nil
        case #selector(update(_:)): return updater.state != .checking && !panels.isOpen && window.attachedSheet == nil
        // The list on the screen shows the saves as they were when it opened.
        case #selector(openSettings(_:)), #selector(importSaves(_:)), #selector(exportSaves(_:)), #selector(backToTitle(_:)): return !panels.isOpen && window.attachedSheet == nil
        default: break
        }
        return true
    }

    @objc func openSettings(_ sender: Any?) {
        guard !panels.isOpen else { return }
        game.letGo()
        settingsWindow.makeKeyAndOrderFront(nil)
    }
    @objc private func toggleSound(_ sender: Any?) { settings.sound.toggle() }
    @objc private func toggleSpeed(_ sender: Any?) { settings.showsSpeed.toggle() }
    @objc private func chooseSize(_ sender: NSMenuItem) { settings.scale = sender.tag }
    @objc private func chooseRate(_ sender: NSMenuItem) { settings.rate = sender.tag }
    @objc private func chooseLanguage(_ sender: NSMenuItem) { speak(sender.tag) }
    @objc private func update(_ sender: Any?) { updater.press() }
    @objc private func backToTitle(_ sender: Any?) {
        guard eva2_in_play() else { restart(); return }
        panels.ask(.init(text: t("Go back to the title screen?") + "\n\n" + t("What you have not saved will be lost."), buttons: [t("Go back"), t("Keep playing")], first: 1) { [weak self] in
            if $0 == 0 { self?.restart() }
        })
    }
    private func showSpeed() {
        speedTimer?.invalidate()
        speedTimer = nil
        panels.speed = ""
        guard settings.showsSpeed else { return }
        speedTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            var line = [CChar](repeating: 0, count: 400)
            eva2_speed(&line, Int32(line.count))
            self?.panels.speed = String(cString: line)
        }
    }

    // ---- Saves ----

    /// The window that is in use shows the list of files and what came of it.
    private var front: NSWindow { settingsWindow.isVisible && settingsWindow.isKeyWindow ? settingsWindow : window }
    private func say(_ title: String, _ words: String = "", on place: NSWindow) {
        let alert = NSAlert()
        alert.messageText = title
        alert.informativeText = words
        alert.beginSheetModal(for: place) { _ in self.updateRunning() }
        updateRunning()
    }
    private func choose(_ panel: NSSavePanel, _ work: @escaping (URL) -> Void) {
        let place = front
        game.letGo()
        panel.beginSheetModal(for: place) { answer in
            panel.orderOut(nil)
            if answer == .OK, let file = panel.url { work(file) }
            self.updateRunning()
        }
        updateRunning()
    }
    @objc private func exportSaves(_ sender: Any?) {
        let place = front, panel = NSSavePanel(), day = DateFormatter()
        day.dateFormat = "yyyy-MM-dd"
        day.locale = Locale(identifier: "en_US_POSIX")
        panel.allowedContentTypes = [.zip]
        panel.nameFieldStringValue = "evangelion-2-saves-\(day.string(from: Date())).zip"
        choose(panel) { file in
            do {
                let count = try Saves.export(to: file)
                self.say(count == 0 ? t("There are no saves yet.") : t(count == 1 ? "Exported 1 save." : "Exported %d saves.", count), on: place)
            } catch { self.say(t("The saves could not be exported."), error.localizedDescription, on: place) }
        }
    }
    @objc private func importSaves(_ sender: Any?) {
        let place = front, panel = NSOpenPanel()
        panel.allowedContentTypes = [.zip]
        panel.message = t("Choose a ZIP file with saves. A save you have with the same name is replaced.")
        choose(panel) { file in
            do {
                let count = try Saves.take(from: file)
                self.say(count == 0 ? t("No saves were found in that file.") : t(count == 1 ? "Imported 1 save." : "Imported %d saves.", count), on: place)
            } catch { self.say(t("The saves could not be imported."), error.localizedDescription, on: place) }
        }
    }
    @objc private func showSaves(_ sender: Any?) {
        Saves.prepare()
        NSWorkspace.shared.open(Saves.folder)
    }
}
