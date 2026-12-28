import Foundation

/// The two editions that tools/build_app.sh makes of these files. The Spanish one is an app of its own, which can be installed
/// beside the ordinary one: it has only the Spanish game in it, and its own name, settings, saves and file in a release.
enum Edition {
#if SPANISH
    static let name = "Evangelion 2 Español", title = "Neon Genesis Evangelion 2 Español · Master Edition", image = "Evangelion2-ES.dmg"
#else
    static let name = "Evangelion 2", title = "Neon Genesis Evangelion 2 · Master Edition", image = "Evangelion2.dmg"
#endif
}

/// The app's own words. They are English here and in Japanese in ja.lproj; which of the two the Mac takes is up to the
/// player's settings of the Mac, or for this app alone to the choice made in it, which is kept where System Settings keeps it.
/// The Spanish edition has es.lproj and nothing else, so the Mac takes that whatever it speaks itself.
func t(_ english: String, _ parts: CVarArg...) -> String {
    let words = NSLocalizedString(english, comment: "")
    return parts.isEmpty ? words : String(format: words, arguments: parts)
}

/// By their numbers in the game's Options: 0 English, 1 Japanese, 2 Spanish
enum Language {
#if SPANISH
    static let all = [(2, "Español")], now = 2
    static func choose(_ number: Int) {} // there is no other one
#else
    static let all = [(0, "English"), (1, "日本語")]
    private static let codes = ["en", "ja"], key = "AppleLanguages"
    static var now: Int { Bundle.main.preferredLocalizations.first == "ja" ? 1 : 0 }

    /// From the next start on. What the Mac would choose by itself is not kept, so that the game still follows the Mac.
    static func choose(_ number: Int) {
        let mac = UserDefaults.standard.persistentDomain(forName: UserDefaults.globalDomain)?[key] as? [String] ?? []
        if Bundle.preferredLocalizations(from: codes, forPreferences: mac).first == codes[number] { UserDefaults.standard.removeObject(forKey: key) }
        else { UserDefaults.standard.set([codes[number]], forKey: key) }
        UserDefaults.standard.synchronize()
    }
#endif
    /// Whether the menu, the settings and the game's Options offer another one
    static var canChange: Bool { all.count > 1 }

    /// Names in a row, for a sentence
    static func list(_ names: [String]) -> String {
        if now == 1 { return names.map { "「\($0)」" }.joined(separator: "、") }
        guard names.count > 1, let last = names.last else { return names.first ?? "" }
        // "y" becomes "e" before a word that begins with its sound.
        let and = now == 2 ? last.range(of: "^h?i", options: [.regularExpression, .caseInsensitive]) != nil ? " e " : " y " : " and "
        return names.dropLast().joined(separator: ", ") + and + last
    }
}
