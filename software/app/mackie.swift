// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Logic Pro vede BeCockpit come una superficie Mackie Control: due porte MIDI virtuali, una per verso.
// Qui si tiene l'ultimo stato ricevuto da Logic; il Raspberry lo chiede con "L <revisione>".
import CoreMIDI
import Foundation

final class Mackie {
    private struct State: Encodable {
        var on = false
        var rev = 0
        var f = [Int](repeating: 0, count: 9)      // fader 0-16383, l'ultimo e' il Master
        var r = [Int](repeating: 0, count: 8)      // anelli delle rotelle, come inviati da Logic
        var leds: [Int] = []                       // pulsanti accesi
        var t = ""                                 // posizione
        var l1 = "", l2 = ""                       // le due righe del display, 7 caratteri per traccia
    }

    private var state = State()
    private var lcd = [UInt8](repeating: 0x20, count: 112)
    private var digits = [UInt8](repeating: 0x20, count: 10)
    private var client = MIDIClientRef(), source = MIDIEndpointRef(), destination = MIDIEndpointRef()
    private var status: UInt8 = 0, data: [UInt8] = [], sysex: [UInt8]?
    private let serial: [UInt8] = Array("BECOCKP".utf8)
    private(set) var problem = ""

    init(name: String, fixedID: Bool) {
        var error = MIDIClientCreateWithBlock(name as CFString, &client, nil)
        if error == noErr { error = MIDISourceCreate(client, name as CFString, &source) }
        if error == noErr {
            error = MIDIDestinationCreateWithBlock(client, name as CFString, &destination) { [weak self] list, _ in
                var bytes: [UInt8] = []
                for packet in list.unsafeSequence() {
                    let start = UnsafeRawPointer(packet).advanced(by: MemoryLayout<MIDIPacket>.offset(of: \.data)!)
                    bytes += UnsafeRawBufferPointer(start: start, count: Int(packet.pointee.length))
                }
                DispatchQueue.main.async { self?.feed(bytes) }
            }
        }
        guard error == noErr else { problem = "porte MIDI non create (\(error))"; return }
        if fixedID {  // sempre gli stessi: Logic riconosce le porte anche dopo un riavvio
            MIDIObjectSetIntegerProperty(source, kMIDIPropertyUniqueID, 0x42434B01)
            MIDIObjectSetIntegerProperty(destination, kMIDIPropertyUniqueID, 0x42434B02)
        }
        // Se Logic e' gia' aperto, si presenta e riceve lo stato completo.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) { [weak self] in self?.hello() }
    }

    // MARK: Da Logic

    private func feed(_ bytes: [UInt8]) {
        for byte in bytes {
            if byte >= 0xF8 { continue }
            if byte == 0xF0 { sysex = []; continue }
            if sysex != nil {
                if byte < 0x80 { if sysex!.count < 2000 { sysex!.append(byte) }; continue }
                let message = sysex!
                sysex = nil
                if byte == 0xF7 { system(message); continue }
            }
            if byte >= 0x80 { status = byte; data = []; continue }
            data.append(byte)
            let kind = status & 0xF0
            if data.count == (kind == 0xC0 || kind == 0xD0 ? 1 : 2) { channel(kind, Int(status & 0x0F)); data = [] }
        }
    }

    private func system(_ m: [UInt8]) {
        guard m.count >= 5, Array(m[0..<4]) == [0x00, 0x00, 0x66, 0x14] else { return }
        let body = Array(m[5...])
        switch m[4] {
        case 0x00: hello()
        case 0x02: send([0xF0, 0x00, 0x00, 0x66, 0x14, 0x03] + serial + [0xF7])
        case 0x13: send([0xF0, 0x00, 0x00, 0x66, 0x14, 0x14] + Array("V3.0 ".utf8) + [0xF7])
        case 0x12:
            guard let offset = body.first.map(Int.init) else { return }
            for (i, byte) in body.dropFirst().enumerated() where offset + i < lcd.count { lcd[offset + i] = byte }
            changed()
        case 0x61: state.f = [Int](repeating: 0, count: 9); changed()
        case 0x62: state.leds = []; changed()
        case 0x63:
            state = State(on: false, rev: state.rev)
            lcd = [UInt8](repeating: 0x20, count: 112); digits = [UInt8](repeating: 0x20, count: 10)
            changed(online: false)
        default: break
        }
    }

    private func channel(_ kind: UInt8, _ number: Int) {
        let a = Int(data[0]), b = data.count > 1 ? Int(data[1]) : 0
        switch kind {
        case 0xE0 where number < 9: state.f[number] = b << 7 | a
        case 0x90, 0x80:
            state.leds.removeAll { $0 == a }
            if kind == 0x90 && b > 0 { state.leds.append(a); state.leds.sort() }
        case 0xB0 where (48...55).contains(a): state.r[a - 48] = b
        case 0xB0 where (64...73).contains(a): digits[73 - a] = UInt8(b)
        default: return  // livelli audio e altro: non usati
        }
        changed()
    }

    private func changed(online: Bool = true) {
        state.on = online
        state.rev += 1
    }

    /// "" se non e' cambiato nulla dalla revisione indicata.
    func snapshot(since rev: Int, running: Bool) -> String {
        if !running && state.on { changed(online: false) }
        guard rev != state.rev else { return "" }
        func text(_ part: ArraySlice<UInt8>) -> String { String(part.map { (32...126).contains($0) ? Character(UnicodeScalar($0)) : " " }) }
        state.l1 = text(lcd[0..<56])
        state.l2 = text(lcd[56..<112])
        state.t = digits.map { digit in  // cifre a 7 segmenti: 6 bit di carattere, il settimo e' il punto
            let code = digit & 0x3F
            return String(UnicodeScalar(code < 0x20 ? code + 0x40 : code)) + (digit & 0x40 != 0 ? "." : "")
        }.joined()
        return (try? JSONEncoder().encode(state)).map { String(decoding: $0, as: UTF8.self) } ?? ""
    }

    // MARK: Verso Logic

    private func hello() { send([0xF0, 0x00, 0x00, 0x66, 0x14, 0x01] + serial + [0x01, 0x02, 0x03, 0x04, 0xF7]) }

    private func send(_ bytes: [UInt8]) {
        var list = MIDIPacketList()
        let packet = MIDIPacketListInit(&list)
        guard bytes.count <= 200 else { return }
        _ = MIDIPacketListAdd(&list, MemoryLayout<MIDIPacketList>.size, packet, 0, bytes.count, bytes)
        MIDIReceived(source, &list)
    }

    /// "F canale valore" fader, "T canale 0/1" tocco, "N nota" pulsante, "V canale passi" rotella, "J passi" scorrimento.
    func command(_ text: String) -> Bool {
        let parts = text.split(separator: " ")
        let n = parts.dropFirst().compactMap { Int($0) }
        guard let kind = parts.first, n.count == parts.count - 1 else { return false }
        func turn(_ control: UInt8, _ steps: Int) {
            send([0xB0, control, UInt8(min(abs(steps), 15)) | (steps < 0 ? 0x40 : 0)])
        }
        switch (kind, n.count) {
        case ("F", 2) where (0...8).contains(n[0]) && (0...16383).contains(n[1]):
            send([0xE0 | UInt8(n[0]), UInt8(n[1] & 0x7F), UInt8(n[1] >> 7)])
            state.f[n[0]] = n[1]
            state.rev += 1
        case ("T", 2) where (0...8).contains(n[0]) && (0...1).contains(n[1]):
            send([0x90, 0x68 + UInt8(n[0]), n[1] == 1 ? 0x7F : 0])
        case ("N", 1) where (0...101).contains(n[0]):
            send([0x90, UInt8(n[0]), 0x7F])
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.03) { [weak self] in self?.send([0x90, UInt8(n[0]), 0]) }
        case ("V", 2) where (0...7).contains(n[0]) && n[1] != 0: turn(16 + UInt8(n[0]), n[1])
        case ("J", 1) where n[0] != 0: turn(60, n[0])
        default: return false
        }
        return true
    }
}
