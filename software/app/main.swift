// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// BeCockpit per Mac: riceve i comandi firmati dal server e preme i tasti.
// Stesso protocollo della S3 mini (TCP a righe, porta 4210), quindi il server non cambia.
//
//   BeCockpit                    finestra di stato e icona nella barra dei menu
//   --config FILE                 altro file di configurazione
//   --prova                       mostra i tasti su stdout senza premerli
//   --mappa                       legge "E6,33" da stdin e dice quale carattere produce
import AppKit
import Carbon
import CryptoKit
import Network
import ServiceManagement

// MARK: Tasti

let modifiers: [Int: (key: CGKeyCode, flag: CGEventFlags)] = [
    0xE0: (0x3B, .maskControl), 0xE1: (0x38, .maskShift), 0xE2: (0x3A, .maskAlternate), 0xE3: (0x37, .maskCommand),
    0xE4: (0x3E, .maskControl), 0xE5: (0x3C, .maskShift), 0xE6: (0x3D, .maskAlternate), 0xE7: (0x36, .maskCommand),
]

// Codici HID 0x04... in ordine -> codici tasto del Mac
let keyTable: [Int: CGKeyCode] = {
    var table: [Int: CGKeyCode] = [:]
    let from04: [CGKeyCode] = [
        0x00, 0x0B, 0x08, 0x02, 0x0E, 0x03, 0x05, 0x04, 0x22, 0x26, 0x28, 0x25, 0x2E, 0x2D, 0x1F, 0x23, 0x0C,  // a-q
        0x0F, 0x01, 0x11, 0x20, 0x09, 0x0D, 0x07, 0x10, 0x06,                                                  // r-z
        0x12, 0x13, 0x14, 0x15, 0x17, 0x16, 0x1A, 0x1C, 0x19, 0x1D,                                            // 1-0
        0x24, 0x35, 0x33, 0x30, 0x31, 0x1B, 0x18, 0x21, 0x1E, 0x2A, 0x2A, 0x29, 0x27]                          // invio...'
    for (i, key) in from04.enumerated() { table[0x04 + i] = key }
    let function: [CGKeyCode] = [0x7A, 0x78, 0x63, 0x76, 0x60, 0x61, 0x62, 0x64, 0x65, 0x6D, 0x67, 0x6F]       // F1-F12
    for (i, key) in function.enumerated() { table[0x3A + i] = key }
    let extra: [CGKeyCode] = [0x69, 0x6B, 0x71, 0x6A, 0x40, 0x4F, 0x50, 0x5A]                                  // F13-F20
    for (i, key) in extra.enumerated() { table[0x68 + i] = key }
    table.merge([0x36: 0x2B, 0x37: 0x2F, 0x38: 0x2C, 0x46: 0x69, 0x49: 0x72, 0x4A: 0x73, 0x4B: 0x74, 0x4C: 0x75,
                 0x4D: 0x77, 0x4E: 0x79, 0x4F: 0x7C, 0x50: 0x7B, 0x51: 0x7D, 0x52: 0x7E]) { $1 }
    return table
}()

let mediaTable: [Int: Int32] = [0xE9: 0, 0xEA: 1, 0xE2: 7, 0xCD: 16, 0xB5: 17, 0xB6: 18,
                                0x6F: 2, 0x70: 3]  // luminosita'

/// I due tasti accanto a 1 e a Maiusc sono scambiati tra tastiere ISO e ANSI.
func macKey(_ usage: Int) -> CGKeyCode? {
    let iso = KBGetLayoutType(Int16(LMGetKbdType())) == PhysicalKeyboardLayoutType(kKeyboardISO)
    if usage == 0x35 { return iso ? 0x0A : 0x32 }
    if usage == 0x64 { return iso ? 0x32 : 0x0A }
    return keyTable[usage]
}

struct Chord {
    var mods: [(key: CGKeyCode, flag: CGEventFlags)] = []
    var keys: [CGKeyCode] = []

    init?(_ list: String) {
        for part in list.split(separator: ",", omittingEmptySubsequences: false) {
            guard let usage = Int(part, radix: 16) else { return nil }
            if let mod = modifiers[usage] { mods.append(mod) }
            else if let key = macKey(usage), keys.count < 6 { keys.append(key) }
            else { return nil }
        }
    }

    var flags: CGEventFlags { mods.reduce(into: []) { $0.insert($1.flag) } }

    func press() {
        let source = CGEventSource(stateID: .privateState)
        func post(_ key: CGKeyCode, _ down: Bool, _ flags: CGEventFlags) {
            guard let event = CGEvent(keyboardEventSource: source, virtualKey: key, keyDown: down) else { return }
            event.flags = event.flags.intersection([.maskSecondaryFn, .maskNumericPad]).union(flags)
            event.post(tap: .cghidEventTap)
        }
        var held: CGEventFlags = []
        for mod in mods { held.insert(mod.flag); post(mod.key, true, held) }
        for key in keys { post(key, true, held) }
        usleep(20_000)
        for key in keys.reversed() { post(key, false, held) }
        for mod in mods.reversed() { held.remove(mod.flag); post(mod.key, false, held) }
        usleep(5_000)
    }

    /// Carattere prodotto con la tastiera attiva, senza premere nulla.
    func character() -> String {
        guard let key = keys.first,
              let input = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(),
              let raw = TISGetInputSourceProperty(input, kTISPropertyUnicodeKeyLayoutData) else { return "" }
        let data = Unmanaged<CFData>.fromOpaque(raw).takeUnretainedValue() as Data
        var state = 0
        if flags.contains(.maskShift) { state |= shiftKey >> 8 }
        if flags.contains(.maskAlternate) { state |= optionKey >> 8 }
        var dead: UInt32 = 0, length = 0
        var chars = [UniChar](repeating: 0, count: 4)
        data.withUnsafeBytes { bytes in
            let layout = bytes.bindMemory(to: UCKeyboardLayout.self).baseAddress!
            _ = UCKeyTranslate(layout, key, UInt16(kUCKeyActionDown), UInt32(state), UInt32(LMGetKbdType()), 0,
                               &dead, 4, &length, &chars)
        }
        return dead != 0 ? "(tasto morto)" : String(utf16CodeUnits: chars, count: length)
    }
}

func pressMedia(_ code: Int32) {
    for down in [true, false] {
        let state = down ? 0xA : 0xB
        NSEvent.otherEvent(with: .systemDefined, location: .zero, modifierFlags: .init(rawValue: UInt(state << 8)),
                           timestamp: 0, windowNumber: 0, context: nil, subtype: 8,
                           data1: Int(code) << 16 | state << 8, data2: -1)?.cgEvent?.post(tap: .cghidEventTap)
        usleep(20_000)
    }
}

// MARK: Programmi

enum Programs {
    /// "A id1,id2" -> "OK APP <id in primo piano o -> <id aperti>". Risponde solo sui programmi richiesti:
    /// il nome di qualsiasi altro programma non esce dal Mac.
    static func status(_ list: Substring) -> String {
        let asked = Set(list.split(separator: ",").map(String.init))
        let front = NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? ""
        let running = Set(NSWorkspace.shared.runningApplications.compactMap(\.bundleIdentifier)).intersection(asked)
        return "OK APP \(asked.contains(front) ? front : "-") \(running.sorted().joined(separator: ","))"
    }

    /// "W" -> "OK FRONT <id> <nome>": serve a proporre un profilo per un programma che non ne ha.
    /// Solo programmi con una finestra propria, mai BeCockpit; niente titoli di finestre o documenti.
    static func front() -> String {
        guard let app = NSWorkspace.shared.frontmostApplication, app.activationPolicy == .regular,
              let id = app.bundleIdentifier, id != Bundle.main.bundleIdentifier else { return "OK FRONT -" }
        let name = (app.localizedName ?? id).components(separatedBy: .controlCharacters).joined()
        return "OK FRONT \(id) \(name.prefix(30))"
    }

    /// Apre il programma o lo porta in primo piano.
    static func open(_ id: String, dryRun: Bool) -> String {
        let running = NSRunningApplication.runningApplications(withBundleIdentifier: id).first?.bundleURL
        guard let url = running ?? NSWorkspace.shared.urlForApplication(withBundleIdentifier: id) else {
            return "ERR programma non trovato sul Mac"
        }
        if dryRun { print("apri \(id)"); fflush(stdout); return "OK" }
        let options = NSWorkspace.OpenConfiguration()
        options.activates = true
        NSWorkspace.shared.openApplication(at: url, configuration: options)
        return "OK"
    }
}

// MARK: Configurazione

struct Config: Codable {
    var token = ""
    var porta: UInt16 = 4210
    var bluetooth: Bool?  // assente = attivo
    var dock: Bool?  // assente = icona nel Dock
    var raspberry: String?  // ultimo indirizzo visto
    var cockpit: String?  // indirizzo del Cockpit scelto per la finestra; assente = quello acceso
    var nomi: [String: String]?  // Cockpit gia' visti: indirizzo e nome, per sceglierli anche da spenti
    var puntina: Bool?  // finestra Cockpit sempre in primo piano
    var finestra: Bool?  // finestra Cockpit aperta: torna al prossimo avvio
    var novita: Bool?  // assente = avvisa quando esce una versione nuova
    var solo_locale = false  // true: accetta solo collegamenti da questo Mac

    static func load(_ url: URL) throws -> Config {
        guard FileManager.default.fileExists(atPath: url.path) else { return Config() }
        return try JSONDecoder().decode(Config.self, from: Data(contentsOf: url))
    }

    func save(_ url: URL) throws {
        let folder = url.deletingLastPathComponent()
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        try JSONEncoder().encode(self).write(to: url, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
    }
}

// MARK: Rete

final class Session {
    let connection: NWConnection?  // nil = Bluetooth
    var onClose: () -> Void = {}
    let nonce = (0..<16).map { _ in String(format: "%02x", UInt8.random(in: 0...255)) }.joined()
    var buffer = Data()
    var lastSeq: UInt32 = 0
    var trusted = false
    var seen = Date()  // ultimo comando: se al Cockpit si stacca la corrente, il collegamento sembra ancora aperto
    init(_ connection: NWConnection?) { self.connection = connection }
}

final class Receiver {
    var config: Config
    let dryRun: Bool
    var beforeKeys: () -> Void = {}  // la finestra Cockpit lascia la tastiera prima che partano i tasti
    var onChange: () -> Void = {}
    var onAddress: () -> Void = {}  // indirizzo nuovo del Raspberry, da salvare
    private(set) var problem = ""
    private var mackie: Mackie?
    private var blender: BlenderLink?
    private var wirecast: WirecastLink?
    private(set) var bluetooth: BluetoothServer?
    var folder = URL(fileURLWithPath: NSTemporaryDirectory())
    private var listener: NWListener?
    private var sessions: [ObjectIdentifier: Session] = [:]
    var online: Bool { sessions.values.contains { $0.trusted } }

    init(_ config: Config, dryRun: Bool) { self.config = config; self.dryRun = dryRun }

    func start() {
        mackie = Mackie(name: dryRun ? "BeCockpit prova" : "BeCockpit", fixedID: !dryRun)
        // In prova mai il Wirecast vero: solo quello finto, se c'e'.
        let fake = folder.appendingPathComponent("finto_wirecast").path
        if !dryRun { wirecast = WirecastLink(fake: nil) } else if FileManager.default.isExecutableFile(atPath: fake) { wirecast = WirecastLink(fake: fake) }
        blender = BlenderLink(path: folder.appendingPathComponent("blender.sock").path)
        if !dryRun && config.bluetooth != false { bluetooth = BluetoothServer(self) }
        let parameters = NWParameters.tcp
        let port = NWEndpoint.Port(rawValue: config.porta)!
        parameters.allowLocalEndpointReuse = true
        if config.solo_locale { parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: port) }
        do {
            let listener = config.solo_locale ? try NWListener(using: parameters)
                                              : try NWListener(using: parameters, on: port)
            listener.newConnectionHandler = { [weak self] in self?.accept($0) }
            listener.stateUpdateHandler = { [weak self] state in
                switch state {
                case .ready: self?.problem = ""
                case .failed(let error), .waiting(let error): self?.problem = "porta non disponibile (\(error))"
                default: return
                }
                self?.onChange()
            }
            listener.start(queue: .main)
            self.listener = listener
        } catch { problem = "porta non disponibile (\(error))"; onChange() }
    }

    /// Indirizzo del Raspberry: quello del collegamento in corso, altrimenti l'ultimo visto.
    var raspberry: String {
        let here = cockpits
        if let known = config.raspberry, here.isEmpty || here.contains(known) { return known }
        guard let host = here.first else { return "becockpit.local" }
        config.raspberry = host
        if !dryRun { onAddress() }
        return host
    }

    /// Cockpit collegati adesso via rete.
    var cockpits: [String] {
        Set(sessions.values.filter { $0.trusted && $0.seen.timeIntervalSinceNow > -40 }.compactMap { session -> String? in
            guard case .hostPort(host: .ipv4(let address), port: _)? = session.connection?.endpoint else { return nil }
            return "\(address)".components(separatedBy: "%")[0]
        }).sorted()
    }

    /// Cockpit della finestra: quello scelto, altrimenti quello acceso.
    var shown: String { config.cockpit ?? raspberry }

    /// Nome da mostrare: "Raspberry · becockpit.casa.lan", oppure l'indirizzo.
    func name(_ host: String) -> String { config.nomi?[host] ?? host }

    /// Chiede una volta a ogni Cockpit collegato come si chiama.
    func learnNames() {
        for host in cockpits where asked.insert(host).inserted {
            guard let ask = URL(string: "http://\(host):8080/https") else { continue }
            URLSession(configuration: .ephemeral).dataTask(with: URLRequest(url: ask, timeoutInterval: 3)) { data, _, _ in
                let found = data.flatMap { try? JSONDecoder().decode([String: String].self, from: $0) } ?? [:]
                let kind = ["raspberry": "Raspberry", "docker": "Docker"][found["kind"] ?? ""]
                let site = (found["name"] ?? "").range(of: "^[A-Za-z0-9.-]{3,100}$", options: .regularExpression) != nil ? found["name"]! : host
                let name = [kind, site].compactMap { $0 }.joined(separator: " · ")
                DispatchQueue.main.async {
                    guard self.config.nomi?[host] != name else { return }
                    self.config.nomi = (self.config.nomi ?? [:]).filter { $0.value != name || $0.key == self.config.cockpit }  // ha cambiato indirizzo
                    self.config.nomi?[host] = name
                    if !self.dryRun { self.onAddress() }
                }
            }.resume()
        }
        asked.formIntersection(cockpits)  // chi torna dopo uno spegnimento puo' essere stato aggiornato
    }
    private var asked: Set<String> = []

    /// Indirizzo per la finestra Cockpit. HTTPS se il Cockpit ce l'ha e questo Mac lo riconosce: cifrato, e con il terminale.
    func cockpitURL(then done: @escaping (URL?) -> Void) {
        let host = shown, plain = { done(self.configuratorURL(host)) }
        let session = URLSession(configuration: .ephemeral)
        guard let ask = URL(string: "http://\(host):8080/https") else { return plain() }
        session.dataTask(with: URLRequest(url: ask, timeoutInterval: 3)) { data, _, _ in
            let name = data.flatMap { try? JSONDecoder().decode([String: String].self, from: $0) }?["name"] ?? ""
            guard name.range(of: "^[A-Za-z0-9.-]{3,100}$", options: .regularExpression) != nil, let secure = URL(string: "https://\(name)/") else {
                return DispatchQueue.main.async(execute: plain)
            }
            session.dataTask(with: URLRequest(url: secure, timeoutInterval: 3)) { _, reply, _ in
                let good = (reply as? HTTPURLResponse)?.statusCode == 200
                DispatchQueue.main.async { good ? done(self.entry("https://\(name)")) : plain() }
            }.resume()
        }.resume()
    }

    /// Collegamento firmato per entrare senza PIN (vale 2 minuti, una volta sola).
    func configuratorURL(_ chosen: String? = nil) -> URL? { entry("http://\(chosen ?? raspberry):8080") }

    private func entry(_ base: String) -> URL? {
        guard !config.token.isEmpty else { return nil }
        let now = Int(Date().timeIntervalSince1970), once = UUID().uuidString
        let sign = HMAC<SHA256>.authenticationCode(for: Data("login \(now) \(once)".utf8), using: SymmetricKey(data: Data(config.token.utf8)))
        return URL(string: "\(base)/entra?t=\(now)&n=\(once)&m=\(sign.map { String(format: "%02x", $0) }.joined())")
    }

    /// Chiude i collegamenti aperti con il token precedente.
    func dropAll() { sessions.values.forEach(close) }

    private func accept(_ connection: NWConnection) {
        guard sessions.count < 8 else { return connection.cancel() }
        let session = Session(connection)
        sessions[ObjectIdentifier(session)] = session
        connection.stateUpdateHandler = { [weak self, weak session] state in
            guard let self, let session else { return }
            switch state {
            case .failed, .cancelled, .waiting: self.close(session)
            default: break
            }
        }
        connection.start(queue: .main)
        send("HELLO \(session.nonce)", to: session)
        read(session)
        DispatchQueue.main.asyncAfter(deadline: .now() + 10) { [weak self, weak session] in
            if let session, !session.trusted { self?.close(session) }
        }
    }

    /// Sessione del Bluetooth: conta come collegamento e si chiude come le altre.
    func adopt(_ session: Session) { sessions[ObjectIdentifier(session)] = session }

    func close(_ session: Session) {
        guard sessions.removeValue(forKey: ObjectIdentifier(session)) != nil else { return }
        session.connection?.cancel()
        session.onClose()
        onChange()
    }

    private func send(_ text: String, to session: Session) {
        session.connection?.send(content: Data((text + "\n").utf8), completion: .contentProcessed { _ in })
    }

    private func read(_ session: Session) {
        session.connection?.receive(minimumIncompleteLength: 1, maximumLength: 1024) { [weak self] data, _, done, error in
            guard let self, self.sessions[ObjectIdentifier(session)] != nil else { return }
            session.buffer.append(data ?? Data())
            while let end = session.buffer.firstIndex(of: 10) {
                let line = String(decoding: session.buffer[..<end], as: UTF8.self)
                session.buffer = Data(session.buffer[(end + 1)...])
                self.send(self.handle(line.trimmingCharacters(in: .whitespaces), session), to: session)
            }
            if done || error != nil || session.buffer.count > 2000 { return self.close(session) }
            self.read(session)
        }
    }

    // Riga: "<seq> <comando> <hmac di 'nonce seq comando'>"
    func handle(_ line: String, _ session: Session) -> String {
        guard let first = line.firstIndex(of: " "), let last = line.lastIndex(of: " "), first < last,
              let seq = UInt32(line[..<first]) else { return "ERR formato" }
        guard !config.token.isEmpty else { return "ERR token non impostato nell'app" }
        let command = String(line[line.index(after: first)..<last])
        let mac = Self.bytes(line[line.index(after: last)...])
        let message = Data("\(session.nonce) \(seq) \(command)".utf8)
        // Confronto a tempo costante
        guard HMAC<SHA256>.isValidAuthenticationCode(mac, authenticating: message,
                                                     using: SymmetricKey(data: Data(config.token.utf8)))
        else { return "ERR firma" }
        guard seq > session.lastSeq else { return "ERR sequenza" }
        session.lastSeq = seq
        session.seen = Date()
        if !session.trusted { session.trusted = true; onChange() }
        return run(command)
    }

    private static func bytes(_ hex: Substring) -> Data {
        let digits = Array(hex.utf8)
        guard digits.count == 64 else { return Data() }
        return Data(stride(from: 0, to: 64, by: 2).compactMap {
            UInt8(String(decoding: digits[$0...($0 + 1)], as: UTF8.self), radix: 16)
        })
    }

    /// Indirizzi di rete di questo Mac: con Wi-Fi e cavo insieme il browser puo' usarne uno diverso dall'app.
    private func addresses() -> [String] {
        var first: UnsafeMutablePointer<ifaddrs>?, found: [String] = []
        guard getifaddrs(&first) == 0 else { return [] }
        defer { freeifaddrs(first) }
        for item in sequence(first: first, next: { $0?.pointee.ifa_next }) {
            guard let item, let address = item.pointee.ifa_addr, address.pointee.sa_family == UInt8(AF_INET),
                  item.pointee.ifa_flags & UInt32(IFF_LOOPBACK) == 0 else { continue }
            var text = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            if getnameinfo(address, socklen_t(address.pointee.sa_len), &text, socklen_t(text.count), nil, 0, NI_NUMERICHOST) == 0 { found.append(String(cString: text)) }
        }
        return Array(Set(found)).sorted()
    }

    private func run(_ command: String) -> String {
        if command == "PING" { return "OK" }
        if command == "A" || command.hasPrefix("A ") { return Programs.status(command.dropFirst(2)) }
        if command == "W" { return Programs.front() }
        if command == "U" { return Volume.status() }
        if command.hasPrefix("U "), let percent = Int(command.dropFirst(2)), (0...100).contains(percent) {
            if dryRun { print("volume \(percent)"); fflush(stdout); return "OK VOL \(percent) 0" }
            return Volume.set(percent)
        }
        if command == "N" { return "OK NET " + addresses().joined(separator: " ") }
        if command == "S" {  // per l'abbinamento: il Mac si fa vedere solo con queste impostazioni aperte
            if dryRun { print("impostazioni Bluetooth"); fflush(stdout); return "OK" }
            return NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.BluetoothSettings")!) ? "OK" : "ERR impostazioni non aperte"
        }
        if command == "V" { return "OK BT " + (bluetooth?.address ?? "-") }
        if command.hasPrefix("O ") { return Programs.open(String(command.dropFirst(2)), dryRun: dryRun) }
        if command.hasPrefix("L "), let rev = Int(command.dropFirst(2)) {
            let running = dryRun || !NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.logic10").isEmpty
            return "OK LOGIC " + (mackie?.snapshot(since: rev, running: running) ?? "")
        }
        if command.hasPrefix("B "), let rev = Int(command.dropFirst(2)) {
            return "OK BLENDER " + (blender?.snapshot(since: rev) ?? "")
        }
        if command.hasPrefix("Y "), let rev = Int(command.dropFirst(2)) {
            return "OK WIRECAST " + (wirecast?.snapshot(since: rev) ?? "")
        }
        if command.hasPrefix("Z ") { return wirecast?.command(String(command.dropFirst(2))) ?? "ERR Wirecast non disponibile" }
        if command.hasPrefix("X ") { return blender?.command(String(command.dropFirst(2))) ?? "ERR Blender non collegato" }
        if command.hasPrefix("M ") {
            return mackie?.command(String(command.dropFirst(2))) == true ? "OK" : "ERR comando per Logic non valido"
        }
        let value = String(command.dropFirst(2))
        var action: () -> Void
        var description: String
        if command.hasPrefix("K "), let chord = Chord(value) {
            action = chord.press
            description = "tasti \(chord.keys.map { Int($0) }) modificatori \(chord.mods.map { Int($0.key) })"
        } else if command.hasPrefix("C "), let usage = Int(value, radix: 16), let code = mediaTable[usage] {
            action = { pressMedia(code) }
            description = "multimediale \(code)"
        } else {
            return "ERR tasto non disponibile sul Mac"
        }
        if dryRun { print(description); fflush(stdout); return "OK" }
        guard AXIsProcessTrusted() else { return "ERR manca il permesso Accessibilita sul Mac" }
        beforeKeys()
        action()
        return "OK"
    }
}

// MARK: Barra dei menu

/// Chiede a GitHub qual e' l'ultima versione: solo un avviso, l'app non si sostituisce da sola.
enum News {
    static let page = URL(string: "https://github.com/iz0bec/becockpit/releases/latest")!

    static func numbers(_ text: String) -> [Int]? {
        let parts = (text.hasPrefix("v") ? String(text.dropFirst()) : text).split(separator: ".", omittingEmptySubsequences: false).map { Int($0) }
        guard (2...3).contains(parts.count), parts.allSatisfy({ $0 != nil && $0! >= 0 }) else { return nil }
        return parts.map { $0! } + (parts.count == 2 ? [0] : [])
    }

    static func newer(_ tag: String, than own: String) -> String? {
        guard let new = numbers(tag), let now = numbers(own), now.lexicographicallyPrecedes(new) else { return nil }
        return tag.hasPrefix("v") ? String(tag.dropFirst()) : tag
    }

    static func check(_ done: @escaping (String?) -> Void) {
        struct Release: Decodable { let tag_name: String }
        var request = URLRequest(url: URL(string: "https://api.github.com/repos/iz0bec/becockpit/releases/latest")!, timeoutInterval: 20)
        request.setValue("BeCockpit", forHTTPHeaderField: "User-Agent")
        URLSession(configuration: .ephemeral).dataTask(with: request) { data, reply, _ in
            guard (reply as? HTTPURLResponse)?.statusCode == 200, let data, let release = try? JSONDecoder().decode(Release.self, from: data) else { return }
            let own = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
            DispatchQueue.main.async { done(newer(release.tag_name, than: own)) }
        }.resume()
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    lazy var configurator = Configurator(receiver)
    lazy var cockpit = Cockpit(receiver)
    let receiver: Receiver, url: URL
    var item: NSStatusItem!
    var window: NSWindow?
    let status = NSTextField(wrappingLabelWithString: "")
    var latest: String?  // versione piu' nuova di questa
    lazy var updateButton = NSButton(title: "", target: self, action: #selector(openUpdate))

    init(_ receiver: Receiver, _ url: URL) { self.receiver = receiver; self.url = url }

    func applicationDidFinishLaunching(_ notification: Notification) {
        // La prima volta l'icona nasce verso destra: a sinistra finirebbe sotto la tacca o tra quelle nascoste (Hidden Bar e simili).
        let place = "NSStatusItem Preferred Position BeCockpit"
        if UserDefaults.standard.object(forKey: place) == nil { UserDefaults.standard.set(300, forKey: place) }
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        item.autosaveName = "BeCockpit"  // resta dove l'utente la sposta
        item.menu = NSMenu()
        item.menu!.delegate = self
        receiver.onChange = { [weak self] in self?.updateIcon() }
        updateIcon()
        receiver.start()
        if !receiver.dryRun {
            if receiver.config.dock != false { NSApp.setActivationPolicy(.regular) }
            // All'accesso parte in silenzio, se non c'e' niente da sistemare.
            let event = NSAppleEventManager.shared().currentAppleEvent
            let atLogin = event?.eventID == kAEOpenApplication && event?.paramDescriptor(forKeyword: keyAEPropData)?.enumCodeValue == keyAELaunchedAsLogInItem
            cockpit.pinned = receiver.config.puntina == true
            cockpit.onPin = { [weak self] in
                guard let self else { return }
                self.receiver.config.puntina = $0 ? true : nil
                try? self.receiver.config.save(self.url)
            }
            cockpit.choices = { [weak self] in self?.cockpitMenu() ?? NSMenu() }
            cockpit.onOpen = { [weak self] in self?.remember(open: $0) }
            receiver.beforeKeys = { [weak self] in guard let cockpit = self?.cockpit else { return }; let held = cockpit.release(), ours = cockpit.giveBack(); if held || ours { usleep(100_000) } }
            if receiver.config.token.isEmpty || !AXIsProcessTrusted() { showWindow() }
            else if !atLogin || receiver.config.finestra == true { cockpit.show() }
            receiver.onAddress = { [weak self] in if let self { try? self.receiver.config.save(self.url) } }
            Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.updateStatus(); self?.configurator.copyFromRaspberry(); self?.receiver.learnNames(); self?.cockpit.check() }
            NSApp.mainMenu = editMenu()
            DispatchQueue.main.asyncAfter(deadline: .now() + 30) { [weak self] in self?.checkNews() }
            Timer.scheduledTimer(withTimeInterval: 24 * 3600, repeats: true) { [weak self] _ in self?.checkNews() }
        }
    }

    // Riaprendo l'app dal Finder si rivede la finestra, anche se l'icona nella barra e' nascosta.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if receiver.config.token.isEmpty || !AXIsProcessTrusted() { showWindow() } else { cockpit.show() }
        return false
    }

    func applicationWillTerminate(_ notification: Notification) { cockpit.onOpen = { _ in } }  // uscendo resta "aperta"

    private func remember(open: Bool) {
        guard receiver.config.finestra != open else { return }
        receiver.config.finestra = open
        try? receiver.config.save(url)
    }

    @objc func pinCockpit() { cockpit.togglePin() }

    @objc func openCockpit() { cockpit.show() }

    @objc func chooseCockpit(_ sender: NSMenuItem) {
        receiver.config.cockpit = sender.representedObject as? String
        try? receiver.config.save(url)
        if cockpit.panel != nil { cockpit.load() }
        cockpit.show()
    }

    /// Elenco dei Cockpit: lo stesso nella finestra, nel Dock e nella barra dei menu.
    func cockpitMenu() -> NSMenu {
        let list = NSMenu(), chosen = receiver.config.cockpit, here = receiver.cockpits
        func add(_ title: String, _ host: String?) {
            let entry = NSMenuItem(title: title, action: #selector(chooseCockpit), keyEquivalent: "")
            entry.target = self
            entry.representedObject = host
            entry.state = host == chosen ? .on : .off
            list.addItem(entry)
        }
        add("Automatico: quello acceso", nil)
        list.addItem(.separator())
        for host in Set(here + Array((receiver.config.nomi ?? [:]).keys) + [receiver.shown]).sorted(by: { receiver.name($0) < receiver.name($1) }) {
            add(receiver.name(host) + (here.contains(host) ? "" : " (non collegato)"), host)
        }
        return list
    }

    func checkNews() {
        guard receiver.config.novita != false else { return }
        News.check { [weak self] in
            self?.latest = $0
            self?.showNews()
        }
    }

    func showNews() {
        updateButton.isHidden = latest == nil
        updateButton.title = "Scarica la versione \(latest ?? "")…"
        if let window, let size = window.contentView?.fittingSize { window.setContentSize(size) }
    }

    @objc func openUpdate() { NSWorkspace.shared.open(News.page) }

    @objc func toggleNews() {
        var config = receiver.config
        config.novita = config.novita == false ? nil : false
        do { try config.save(url) } catch { return show("Non salvato: \(error.localizedDescription)") }
        receiver.config = config
        latest = nil
        showNews()
        checkNews()
    }

    var statusText: String {
        !receiver.problem.isEmpty ? "Errore: \(receiver.problem)"
            : receiver.config.token.isEmpty ? "Token da impostare"
            : receiver.online ? "BeCockpit collegato" : "In attesa di BeCockpit"
    }

    func updateStatus() {
        guard window?.isVisible == true else { return }
        status.stringValue = """
            \(statusText)
            Permesso di premere i tasti: \(AXIsProcessTrusted() ? "concesso" : "DA CONCEDERE")
            Indirizzo: \(ProcessInfo.processInfo.hostName), porta \(receiver.config.porta)

            Chiudendo la finestra BeCockpit resta in ascolto: la riapri dalla sua icona nel Dock o nella barra dei menu.
            """
    }

    @objc func showWindow() {
        if window == nil {
            let buttons = NSStackView(views: [
                NSButton(title: "Apri il Cockpit", target: self, action: #selector(openCockpit)),
                NSButton(title: "Profili…", target: self, action: #selector(openProfiles)),
                NSButton(title: "Impostazioni (nel browser)…", target: self, action: #selector(openConfigurator)),
                NSButton(title: "Consenti di premere i tasti…", target: self, action: #selector(openAccessibility)),
                NSButton(title: "Imposta token…", target: self, action: #selector(askToken)),
                NSButton(title: "Tieni in background", target: self, action: #selector(hideWindow)),
                NSButton(title: "Esci", target: self, action: #selector(quit)),
            ])
            let stack = NSStackView(views: [status, updateButton, buttons])
            stack.orientation = .vertical
            stack.alignment = .leading
            stack.spacing = 16
            stack.edgeInsets = NSEdgeInsets(top: 20, left: 20, bottom: 20, right: 20)
            let created = NSWindow(contentRect: .zero, styleMask: [.titled, .closable], backing: .buffered, defer: false)
            created.title = "BeCockpit"
            created.isReleasedWhenClosed = false
            created.contentView = stack
            window = created
            showNews()
        }
        window!.orderFront(nil)
        updateStatus()
        window!.setContentSize(window!.contentView!.fittingSize)
        window!.center()
        NSApp.activate(ignoringOtherApps: true)
        window!.makeKeyAndOrderFront(nil)
    }

    /// Tasto destro sull'icona nel Dock: le stesse voci della barra dei menu.
    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? {
        let menu = NSMenu()
        for (title, action) in [("Apri il Cockpit", #selector(openCockpit)), ("Profili…", #selector(openProfiles)),
                                ("Impostazioni (nel browser)…", #selector(openConfigurator)), ("Stato dell'app", #selector(showWindow))] {
            menu.addItem(withTitle: title, action: action, keyEquivalent: "").target = self
        }
        menu.insertItem(withTitle: "Cockpit da mostrare", action: nil, keyEquivalent: "", at: 1).submenu = cockpitMenu()
        return menu
    }

    @objc func toggleDock() {
        var config = receiver.config
        config.dock = config.dock == false ? nil : false
        do { try config.save(url) } catch { return show("Non salvato: \(error.localizedDescription)") }
        receiver.config = config
        NSApp.setActivationPolicy(config.dock == false ? .accessory : .regular)
        showWindow()
    }

    @objc func about() {
        NSApp.activate(ignoringOtherApps: true)
        NSApp.orderFrontStandardAboutPanel(nil)
    }

    @objc func hideWindow() { window?.orderOut(nil) }

    /// Sei tasti, come la pulsantiera: pieni se e' collegata, vuoti se no.
    func updateIcon() {
        let name = receiver.online ? "square.grid.3x2.fill" : "square.grid.3x2"
        item.button?.toolTip = "BeCockpit: " + statusText
        item.button?.image = NSImage(systemSymbolName: name, accessibilityDescription: "BeCockpit")
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        func add(_ title: String, _ action: Selector? = nil) -> NSMenuItem {
            let entry = NSMenuItem(title: title, action: action, keyEquivalent: "")
            entry.target = self
            menu.addItem(entry)
            return entry
        }
        _ = add(statusText)
        if let latest { _ = add("Scarica la versione \(latest)…", #selector(openUpdate)) }
        _ = add("Apri il Cockpit", #selector(openCockpit))
        add("Cockpit sempre in primo piano", #selector(pinCockpit)).state = cockpit.pinned ? .on : .off
        add("Cockpit da mostrare").submenu = cockpitMenu()
        _ = add("Profili…", #selector(openProfiles))
        _ = add("Impostazioni (nel browser)…", #selector(openConfigurator))
        _ = add("Stato dell'app", #selector(showWindow))
        _ = add("Indirizzo: \(ProcessInfo.processInfo.hostName), porta \(receiver.config.porta)")
        _ = add("Bluetooth: \(receiver.bluetooth?.status ?? "disattivato")")
        if !AXIsProcessTrusted() { _ = add("Consenti di premere i tasti…", #selector(openAccessibility)) }
        menu.addItem(.separator())
        _ = add("Imposta token…", #selector(askToken))
        if !receiver.config.token.isEmpty { _ = add("Copia il token per un altro Mac", #selector(copyToken)) }
        add("Mostra nel Dock", #selector(toggleDock)).state = receiver.config.dock == false ? .off : .on
        add("Apri all'accesso", #selector(toggleLogin)).state = SMAppService.mainApp.status == .enabled ? .on : .off
        add("Avvisa delle nuove versioni", #selector(toggleNews)).state = receiver.config.novita == false ? .off : .on
        menu.addItem(.separator())
        _ = add("Informazioni su BeCockpit", #selector(about))
        _ = add("Esci (la pulsantiera non funzionerà)", #selector(quit))
    }

    @objc func openProfiles() { configurator.show() }

    @objc func openConfigurator() {
        guard let link = receiver.configuratorURL() else { return show("Prima imposta il token.") }
        NSWorkspace.shared.open(link)
    }

    @objc func openAccessibility() {
        // Aggiunge l'app all'elenco delle Impostazioni, poi apre la pagina giusta.
        AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!)
    }

    /// Per comandare un altro Mac serve la' lo stesso token. Le app che ricordano gli appunti non lo conservano.
    @objc func copyToken() {
        let board = NSPasteboard.general
        board.clearContents()
        board.setString(receiver.config.token, forType: .string)
        board.setString("", forType: NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType"))
        show("Token copiato. Sull'altro Mac apri BeCockpit, premi Imposta token… e incollalo. È come una password: non mandarlo ad altri.")
    }

    @objc func askToken() {
        let alert = NSAlert()
        alert.messageText = "Token di BeCockpit"
        alert.informativeText = "È quello della pulsantiera: lo mostra install.sh sul Raspberry, oppure il comando per Docker nel manuale."
        let field = NSSecureTextField(frame: NSRect(x: 0, y: 0, width: 300, height: 24))
        alert.accessoryView = field
        alert.addButton(withTitle: "Salva")
        alert.addButton(withTitle: "Annulla")
        alert.window.initialFirstResponder = field
        NSApp.activate(ignoringOtherApps: true)
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        let token = field.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard token.count >= 32 else { return show("Token troppo corto: servono almeno 32 caratteri.") }
        var config = receiver.config
        config.token = token
        do { try config.save(url) } catch { return show("Token non salvato: \(error.localizedDescription)") }
        receiver.config = config
        receiver.dropAll()
    }

    /// Senza questo menu, Copia e Incolla non funzionano nei campi del configuratore.
    private func editMenu() -> NSMenu {
        let main = NSMenu(), edit = NSMenu(title: "Modifica")
        let own = NSMenuItem(), ownMenu = NSMenu()  // il primo e' il menu dell'app: le stesse voci dell'icona
        ownMenu.delegate = self
        own.submenu = ownMenu
        main.addItem(own)
        for (title, action, key) in [("Annulla", "undo:", "z"), ("Taglia", "cut:", "x"), ("Copia", "copy:", "c"), ("Incolla", "paste:", "v"),
                                     ("Seleziona tutto", "selectAll:", "a"), ("Chiudi finestra", "performClose:", "w")] {
            edit.addItem(NSMenuItem(title: title, action: Selector((action)), keyEquivalent: key))
        }
        let entry = NSMenuItem()
        entry.submenu = edit
        main.addItem(entry)
        return main
    }

    @objc func toggleLogin() {
        let service = SMAppService.mainApp
        do { if service.status == .enabled { try service.unregister() } else { try service.register() } }
        catch { show(error.localizedDescription) }
    }

    @objc func quit() { NSApp.terminate(nil) }

    func show(_ text: String) {
        let alert = NSAlert()
        alert.messageText = text
        alert.runModal()
    }
}

// MARK: Avvio

let arguments = CommandLine.arguments
if arguments.contains("--mappa") {
    while let line = readLine() { print(Chord(line)?.character() ?? "(non disponibile)") }
    exit(0)
}
var url = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
    .appendingPathComponent("BeCockpit/config.json")
if let i = arguments.firstIndex(of: "--config"), i + 1 < arguments.count { url = URL(fileURLWithPath: arguments[i + 1]) }
let config: Config
do { config = try Config.load(url) } catch {
    FileHandle.standardError.write(Data("Configurazione non valida: \(url.path)\n".utf8))
    exit(1)
}
let receiver = Receiver(config, dryRun: arguments.contains("--prova"))
if arguments.contains("--collegamento") { print(receiver.configuratorURL()?.absoluteString ?? ""); exit(0) }  // per i test
receiver.folder = url.deletingLastPathComponent()
if arguments.contains("--canale") {  // solo per i test: il formato del Bluetooth su stdin e stdout
    let channel = SecureChannel(receiver) { FileHandle.standardOutput.write($0) }
    while true {
        let data = FileHandle.standardInput.availableData
        if data.isEmpty || !channel.receive(data) { exit(0) }
    }
}
if let i = arguments.firstIndex(of: "--pagina"), i + 1 < arguments.count {  // per i test: apre il configuratore senza finestra ed esegue un file JS
    let test = Configurator(receiver), script = try! String(contentsOfFile: arguments[i + 1], encoding: .utf8)
    test.port = Int(ProcessInfo.processInfo.environment["PORTA_WEB"] ?? "") ?? 8080
    test.load()
    DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) {
        test.view!.callAsyncJavaScript(script, in: nil, in: .page) { result in
            print(result)
            guard let photo = ProcessInfo.processInfo.environment["FOTO"] else { exit(0) }
            test.view!.takeSnapshot(with: nil) { image, _ in
                if let data = image?.tiffRepresentation { try? NSBitmapImageRep(data: data)?.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: photo)) }
                exit(0)
            }
        }
    }
    NSApplication.shared.setActivationPolicy(.prohibited)
    NSApplication.shared.run()
}
let delegate = AppDelegate(receiver, url)
NSApplication.shared.setActivationPolicy(.accessory)
NSApplication.shared.delegate = delegate
NSApplication.shared.run()
