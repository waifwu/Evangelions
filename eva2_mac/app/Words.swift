import Foundation

/// The app's own words. They are English here and in Japanese in ja.lproj; which of the two the Mac takes is up to the
/// player's settings of the Mac, or for this app alone to the choice made in it, which is kept where System Settings keeps it.
func t(_ english: String, _ parts: CVarArg...) -> String {
    let words = NSLocalizedString(english, comment: "")
    return parts.isEmpty ? words : String(format: words, arguments: parts)
}

enum Language {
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
}
