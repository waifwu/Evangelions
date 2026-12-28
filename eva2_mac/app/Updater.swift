import AppKit

/// Asks GitHub for the newest release a few seconds after the start and every six hours. It says so if that is newer; the
/// menu's line and the game's Options then download its disk image in the browser. The app does not replace itself: the Mac
/// lets an app do that only with a certificate of Apple's.
final class Updater {
    static let shared = Updater()
    enum State: Equatable { case idle, checking, available(String) }
    private(set) var state = State.idle
    var show: () -> Void = {} // the menu, once the state is another
#if TESTS
    // Another place that answers as GitHub does
    private let releases = ProcessInfo.processInfo.environment["EVA2_UPDATE_FEED"] ?? Bundle.main.object(forInfoDictionaryKey: "Releases") as? String ?? ""
#else
    private let releases = Bundle.main.object(forInfoDictionaryKey: "Releases") as? String ?? ""
#endif
    private let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0"
    private var timer: Timer?, told = ""
    private var file = "" // the disk image of the version that is available

    func start() {
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) { self.check(asked: false) }
        timer = Timer.scheduledTimer(withTimeInterval: 6 * 3600, repeats: true) { [weak self] _ in self?.check(asked: false) }
    }

    var menuLine: String {
        switch state {
        case .idle: t("Check for Updates…")
        case .checking: t("Checking for Updates…")
        case .available(let newest): t("Download Version %@…", newest)
        }
    }
    /// The menu's line, and the row in the game's Options
    func press() {
        if case .available(let newest) = state { offer(newest) } else { check(asked: true) }
    }

    static func newer(_ a: String, than b: String) -> Bool {
        let x = a.split(separator: ".", omittingEmptySubsequences: false).map { Int($0) }, y = b.split(separator: ".", omittingEmptySubsequences: false).map { Int($0) }
        guard !x.contains(nil), !y.contains(nil) else { return false }
        for i in 0..<max(x.count, y.count) {
            let one = i < x.count ? x[i]! : 0, other = i < y.count ? y[i]! : 0
            if one != other { return one > other }
        }
        return false
    }

    func check(asked: Bool) {
        guard state != .checking else { return }
        let before = state
        state = .checking
        show()
        Task { @MainActor in
            do { state = try await newest(before) } catch {
                log("could not ask: \(error.localizedDescription)")
                state = before // what was found earlier still holds
                show()
                if asked { say(t("Could not check for updates."), error.localizedDescription) }
                return
            }
            show()
            guard case .available(let newest) = state else {
                if asked { say(t("You have the newest version."), t("Version %@.", version)) }
                return
            }
            if asked { offer(newest) } else if told != newest {
                told = newest
                Panels.shared.tell(t("Version %@ is out. You can download it in Options.", newest))
            }
        }
    }
    /// The newest release may have files for the other systems only. What was found earlier still holds then.
    @MainActor private func newest(_ before: State) async throws -> State {
        let (code, data) = try await ask("/latest")
        guard code == 200, let tag = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["tag_name"] as? String else { throw Saves.Failure(t("GitHub answered %d.", code)) }
        let newest = tag.hasPrefix("v") ? String(tag.dropFirst()) : tag
        log("newest release \(tag), this app \(version)")
        guard Self.newer(newest, than: version) else { return .idle }
        let image = "/download/\(tag)/\(Edition.image)"
        switch try await ask(image, "HEAD").code {
        case 200..<400:
            file = image
            return .available(newest)
        case 404:
            log("it has no \(Edition.image)")
            return before
        case let code: throw Saves.Failure(t("GitHub answered %d.", code))
        }
    }
    private func ask(_ place: String, _ how: String = "GET") async throws -> (code: Int, data: Data) {
        guard let url = URL(string: releases + place) else { throw URLError(.badURL) }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
        request.httpMethod = how
        request.setValue("application/json", forHTTPHeaderField: "Accept") // then the page of the newest release answers with its data
        let (data, answer) = try await URLSession.shared.data(for: request, delegate: how == "HEAD" ? Stay() : nil)
        return ((answer as? HTTPURLResponse)?.statusCode ?? 0, data)
    }
    /// That a file is somewhere else also says that it is there.
    private final class Stay: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest) async -> URLRequest? { nil }
    }

    private func say(_ words: String, _ more: String) { Panels.shared.ask(.init(text: words + "\n\n" + more, buttons: [t("OK")]) { _ in }) }
    private func offer(_ newest: String) {
        let how = t("Download it, open the disk image and drag the app to Applications, over this one. Saves and settings are kept.")
        Panels.shared.ask(.init(text: t("Version %@ is available.", newest) + "\n\n" + how, buttons: [t("Download"), t("Later")]) { [releases, file] in
            if $0 == 0, let url = URL(string: releases + file) { Updater.open(url) }
        })
    }
#if TESTS
    static var open: (URL) -> Void = { print("[updater] opens", $0.absoluteString) }
#else
    static var open: (URL) -> Void = { NSWorkspace.shared.open($0) }
#endif

    /// A file beside the saves: the first thing to read when an update does not come
    private func log(_ line: String) {
        let file = Saves.memoryStick.appendingPathComponent("updater.log"), text = Data("\(ISO8601DateFormatter().string(from: Date())) \(line)\n".utf8)
        if let size = try? FileManager.default.attributesOfItem(atPath: file.path)[.size] as? Int, size > 256 * 1024 { try? FileManager.default.removeItem(at: file) }
        guard let old = try? FileHandle(forWritingTo: file) else { try? text.write(to: file); return }
        old.seekToEndOfFile()
        old.write(text)
        try? old.close()
    }
}
