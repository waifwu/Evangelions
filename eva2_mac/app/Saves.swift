import Compression
import Foundation

/// The saves, as the PSP and the browser version keep them; the ZIP files of all versions can be exchanged. Beside the saves are
/// ".new" and ".old" while native/save_files.cpp of the Android app changes one.
enum Saves {
    struct Failure: LocalizedError {
        let errorDescription: String?
        init(_ words: String) { errorDescription = words }
    }
    static var memoryStick = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Evangelion 2")
    static var folder: URL { memoryStick.appendingPathComponent("PSP/SAVEDATA") }

    static func prepare() { try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true) }

    /// The files of all saves, as "folder/file"
    private static func files(in root: URL) -> [(save: String, name: String, at: URL)] {
        let manager = FileManager.default
        func inside(_ url: URL) -> [URL] {
            ((try? manager.contentsOfDirectory(at: url, includingPropertiesForKeys: [.isDirectoryKey, .isRegularFileKey], options: .skipsHiddenFiles)) ?? []).sorted { $0.path < $1.path }
        }
        return inside(root).filter { (try? $0.resourceValues(forKeys: [.isDirectoryKey]))?.isDirectory == true }.flatMap { save in
            inside(save).filter { (try? $0.resourceValues(forKeys: [.isRegularFileKey]))?.isRegularFile == true && $0.pathExtension != "new" }
                .map { (save.lastPathComponent, $0.lastPathComponent, $0) }
        }
    }

    /// Meanwhile no save is put in place, and what a crash has left half done is done or undone first.
    private static func held<T>(_ work: () throws -> T) rethrows -> T {
        eva2_hold_saves(folder.path)
        defer { eva2_release_saves() }
        return try work()
    }

    private static func run(_ tool: String, _ arguments: [String], in folder: URL) throws {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: tool)
        process.arguments = arguments
        process.currentDirectoryURL = folder
        process.standardOutput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        try process.run()
        process.waitUntilExit()
        if process.terminationStatus != 0 { throw Failure(t("The ZIP file could not be used.")) }
    }
    private static func temporary() throws -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("evangelion-2-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    /// The number of saves in the ZIP file; it is only made if there are any.
    static func export(to file: URL) throws -> Int {
        let place = try temporary()
        defer { try? FileManager.default.removeItem(at: place) }
        let zip = place.appendingPathComponent("saves.zip")
        let count = try held {
            let all = files(in: folder)
            if !all.isEmpty { try run("/usr/bin/zip", ["-q", "-X", "-D", zip.path] + all.map { "./\($0.save)/\($0.name)" }, in: folder) }
            return Set(all.map(\.save)).count
        }
        if count > 0 { try Data(contentsOf: zip).write(to: file, options: .atomic) }
        return count
    }

    /// The number of saves taken from the ZIP file. All of them get in place, or none.
    static func take(from file: URL) throws -> Int {
        if let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize, size > mostBytes { throw tooLarge }
        let place = try temporary()
        defer { try? FileManager.default.removeItem(at: place) }
        var found = Set<String>()
        for one in try unpacked(Data(contentsOf: file)) {
            // The saves themselves, or a folder "SAVEDATA" with them somewhere inside
            let path = one.path.lastIndex { $0.uppercased() == "SAVEDATA" }.map { Array(one.path[($0 + 1)...]) } ?? one.path
            guard path.count == 2, !path[0].hasPrefix("."), !path[1].hasSuffix(".new") else { continue } // left by a version that was cut off
            if path.contains(where: { $0.contains(":") }) { throw badName(path.joined(separator: "/")) }
            let save = place.appendingPathComponent(path[0])
            try FileManager.default.createDirectory(at: save, withIntermediateDirectories: true)
            try one.data.write(to: save.appendingPathComponent(path[1]))
            found.insert(path[0])
        }
        if found.isEmpty { return 0 }
        switch eva2_take_saves(folder.path, place.path) {
        case 0: return found.count
        case 1: throw CocoaError(.fileWriteOutOfSpace)
        default: throw CocoaError(.fileWriteUnknown)
        }
    }

    // An import takes this much at most. The game's 18 places, all of them full, have 14 MB.
    private static let mostFiles = 5000, mostBytes = 64 << 20
    private static var tooLarge: Failure { Failure(t("The ZIP file is too large.")) }
    private static func badName(_ name: String) -> Failure { Failure(t("It has a file name that is not allowed: %@", name)) }

    /// The files in a ZIP file. What they hold takes the place of saves, so everything is checked, as by readZip() of the browser
    /// version: that both headers of a file say the same, that all is where they say, its size and its sum.
    private static func unpacked(_ data: Data) throws -> [(path: [String], data: Data)] {
        let zip = [UInt8](data)
        func check(_ right: Bool) throws { if !right { throw Failure(t("This is not a ZIP file, or it is damaged.")) } }
        func two(_ at: Int) throws -> Int { try check(at + 2 <= zip.count); return Int(zip[at]) | Int(zip[at + 1]) << 8 }
        func four(_ at: Int) throws -> Int { try two(at) | two(at + 2) << 16 }
        try check(zip.count >= 22)
        var end = zip.count - 22
        while try four(end) != 0x06054b50 || end + 22 + two(end + 20) > zip.count {
            try check(end > 0 && zip.count - end < 22 + 0xffff)
            end -= 1
        }
        let count = try two(end + 10), list = try four(end + 16), listEnd = try list + four(end + 12)
        if count > mostFiles { throw tooLarge }
        try check(listEnd <= end && two(end + 8) == count)
        var at = list, whole = 0, out: [(path: [String], data: Data)] = []
        for _ in 0..<count {
            try check(at + 46 <= listEnd && four(at) == 0x02014b50)
            let flags = try two(at + 8), kind = try two(at + 10), sum = try four(at + 16), packed = try four(at + 20), size = try four(at + 24)
            let length = try two(at + 28), local = try four(at + 42), inside = at + 46
            at = try inside + length + two(at + 30) + two(at + 32)
            var from = local + 30 + length
            try check(at <= listEnd && from <= list && four(local) == 0x04034b50 && two(local + 8) == kind && two(local + 26) == length)
            try check(zip[inside..<(inside + length)] == zip[(local + 30)..<from])
            // With this flag sum and sizes were not known yet when the first header was written.
            try check(two(local + 6) & 8 != 0 || (four(local + 14) == sum && four(local + 18) == packed && four(local + 22) == size))
            from += try two(local + 28)
            try check(from + packed <= list)
            let name = String(decoding: zip[inside..<(inside + length)], as: UTF8.self)
            var path = name.utf8.split(omittingEmptySubsequences: false) { $0 == 0x2f || $0 == 0x5c }.map { String($0)! } // at / and \
            let isFolder = path.count > 1 && path.last == ""
            if isFolder { path.removeLast() }
            if name.range(of: "^[A-Za-z]:|\\p{Cc}", options: .regularExpression) != nil || path.contains(where: { ["", ".", ".."].contains($0) }) { throw badName(name) }
            // What the Mac notes about the files goes into this folder and under names with a dot in front.
            if isFolder || path.contains("__MACOSX") || path.last!.hasPrefix(".") { continue }
            if flags & 1 != 0 || (kind != 0 && kind != 8) { throw Failure(t("%@ uses an unsupported compression method.", name)) }
            whole += size
            if whole > mostBytes { throw tooLarge }
            let piece = Array(zip[from..<(from + packed)]), file = kind == 0 ? piece : inflated(piece, size)
            try check(file.count == size && crc(file) == sum)
            out.append((path, Data(file)))
        }
        try check(at == listEnd)
        return out
    }
    /// One byte more than there should be, if there is as much
    private static func inflated(_ piece: [UInt8], _ size: Int) -> [UInt8] {
        [UInt8](unsafeUninitializedCapacity: size + 1) { $1 = compression_decode_buffer($0.baseAddress!, size + 1, piece, piece.count, nil, COMPRESSION_ZLIB) }
    }
    private static let sums: [UInt32] = (0..<256).map { (0..<8).reduce(UInt32($0)) { sum, _ in sum & 1 != 0 ? 0xedb88320 ^ sum >> 1 : sum >> 1 } }
    private static func crc(_ file: [UInt8]) -> Int {
        Int(~file.reduce(~UInt32(0)) { sums[Int(UInt8(truncatingIfNeeded: $0) ^ $1)] ^ $0 >> 8 })
    }

    /// Whether the save is gone. It leaves its place in one step: cut off in between, half of its files would be left there.
    static func delete(_ name: String) -> Bool {
        guard !name.isEmpty, !name.contains("/"), !name.hasPrefix(".") else { return false }
        let save = folder.appendingPathComponent(name), aside = folder.appendingPathComponent(".new")
        return held {
            try? FileManager.default.moveItem(at: save, to: aside)
            try? FileManager.default.removeItem(at: aside)
            return !FileManager.default.fileExists(atPath: save.path)
        }
    }
}
