// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Collegamento con Wirecast attraverso i comandi AppleScript che Wirecast stesso mette a disposizione.
// Gli script sono fissi: dal display arrivano solo numeri e parole di un elenco. Wirecast non viene mai avviato da qui.
import AppKit

final class WirecastLink {
    private let queue = DispatchQueue(label: "wirecast")
    private let fake: String?  // solo per le prove: programma al posto di osascript
    private var state = "{\"on\":false,\"rev\":0}", body = "", rev = 0
    private var asked = Date.distantPast, busy = false

    init(fake: String?) { self.fake = fake }

    private var running: Bool {
        fake != nil || !NSRunningApplication.runningApplications(withBundleIdentifier: "net.telestream.wirecast").isEmpty
    }

    static let read = """
    with timeout of 5 seconds
    tell application id "net.telestream.wirecast"
    if (count of documents) is 0 then return ""
    set d to document 1
    set out to "D" & tab & (auto live of d) & tab & (audio muted to speaker of d) & tab & (transition speed of d)
    repeat with i from 1 to (count of layers of d)
    set l to layer i of d
    set liveId to 0
    set previewId to 0
    try
    set liveId to id of (live shot of l)
    end try
    try
    set previewId to id of (preview shot of l)
    end try
    set out to out & linefeed & "L" & tab & (visibility of l) & tab & liveId & tab & previewId & tab & (name of l)
    repeat with k from 1 to (count of shots of l)
    if k > 60 then exit repeat
    set s to shot k of l
    set out to out & linefeed & "S" & tab & (id of s) & tab & (name of s)
    end repeat
    end repeat
    return out
    end tell
    end timeout
    """

    /// Comandi ammessi -> script. nil se il comando non e' nell'elenco.
    static func script(_ command: String) -> String? {
        let parts = command.split(separator: " ").map(String.init)
        var line: String
        switch (parts.first ?? "", parts.count) {
        case ("go", 1): line = "go document 1"
        case ("auto", 1): line = "set auto live of document 1 to not (auto live of document 1)"
        case ("mute", 1): line = "set audio muted to speaker of document 1 to not (audio muted to speaker of document 1)"
        case ("rec", 2) where ["0", "1"].contains(parts[1]): line = (parts[1] == "1" ? "start" : "stop") + " recording document 1"
        case ("live", 2) where ["0", "1"].contains(parts[1]): line = (parts[1] == "1" ? "start" : "stop") + " broadcasting document 1"
        case ("speed", 2) where ["slowest", "slow", "normal", "fast", "fastest"].contains(parts[1]):
            line = "set transition speed of document 1 to \"\(parts[1])\""
        case ("shot", 3):
            guard let layer = Int(parts[1]), let shot = Int(parts[2]), (1...20).contains(layer), shot > 0 else { return nil }
            // Si cerca per identificativo: se intanto l'ordine e' cambiato non parte l'inquadratura sbagliata.
            line = """
            set l to layer \(layer) of document 1
            repeat with k from 1 to (count of shots of l)
            if id of (shot k of l) is \(shot) then
            set active shot of l to shot k of l
            return "ok"
            end if
            end repeat
            error "inquadratura non trovata"
            """
        default: return nil
        }
        return "with timeout of 5 seconds\ntell application id \"net.telestream.wirecast\"\n\(line)\nend tell\nend timeout"
    }

    private func run(_ script: String, _ name: String) -> (String, String) {
        let process = Process(), out = Pipe(), err = Pipe()
        process.executableURL = URL(fileURLWithPath: fake ?? "/usr/bin/osascript")
        process.arguments = fake != nil ? [name] : ["-e", script]
        process.standardOutput = out
        process.standardError = err
        process.standardInput = FileHandle.nullDevice
        do { try process.run() } catch { return ("", "osascript non disponibile") }
        let text = String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        let problem = String(decoding: err.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        process.waitUntilExit()
        if process.terminationStatus == 0 { return (text, "") }
        if problem.contains("-1743") {
            return ("", "Manca il permesso: Impostazioni di Sistema > Privacy e sicurezza > Automazione > BeCockpit > Wirecast")
        }
        return ("", problem.contains("-1712") ? "Wirecast non risponde" : "Wirecast ha rifiutato il comando")
    }

    private func parse(_ text: String) -> [String: Any] {
        var out: [String: Any] = [:], layers: [[String: Any]] = []
        for line in text.split(whereSeparator: \.isNewline) {
            let f = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
            if f[0] == "D", f.count >= 4 {
                out["auto"] = f[1] == "true"; out["mute"] = f[2] == "true"; out["speed"] = f[3]
            } else if f[0] == "L", f.count >= 5 {
                layers.append(["vis": f[1] == "true", "live": Int(f[2]) ?? 0, "pre": Int(f[3]) ?? 0,
                               "name": String(f[4].prefix(30)), "shots": [[Any]]()])
            } else if f[0] == "S", f.count >= 3, let id = Int(f[1]), !layers.isEmpty {
                layers[layers.count - 1]["shots"] = (layers[layers.count - 1]["shots"] as? [[Any]] ?? []) + [[id, String(f[2].prefix(40))]]
            }
        }
        out["layers"] = layers
        return out
    }

    /// Da chiamare sul thread principale. Lo stato si legge in disparte: un Wirecast lento non ferma i tasti.
    private func refresh() {
        busy = true
        asked = Date()
        queue.async {
            let (text, problem) = self.run(Self.read, "read")
            var fields = self.parse(text)
            fields["err"] = problem
            let data = (try? JSONSerialization.data(withJSONObject: fields, options: [.sortedKeys])) ?? Data("{}".utf8)
            DispatchQueue.main.async {
                self.busy = false
                self.publish(String(decoding: data, as: UTF8.self), on: true)
            }
        }
    }

    private func publish(_ text: String, on: Bool) {
        guard text != body || state.hasPrefix("{\"on\":\(!on)") else { return }
        body = text
        rev += 1
        state = "{\"on\":\(on),\"rev\":\(rev),\"s\":\(text)}"
    }

    func snapshot(since known: Int) -> String {
        if !running {
            publish("{}", on: false)
        } else if !busy && Date().timeIntervalSince(asked) > 1 {
            refresh()
        }
        return known == rev ? "" : state
    }

    func command(_ text: String) -> String {
        guard let script = Self.script(text) else { return "ERR comando per Wirecast non valido" }
        guard running else { return "ERR Wirecast non è aperto" }
        queue.async {
            let (_, problem) = self.run(script, text)
            DispatchQueue.main.async {
                if problem.isEmpty { self.asked = .distantPast } else {
                    self.publish("{\"err\":\"\(problem)\",\"layers\":[]}", on: true)
                }
            }
        }
        return "OK"
    }
}
