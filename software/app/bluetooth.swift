// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Riserva via Bluetooth classico (RFCOMM, una porta seriale): gli stessi comandi firmati della rete, dentro un canale cifrato
// (chiunque nelle vicinanze puo' ascoltare la radio). La chiave nasce dal token e da due numeri
// casuali, uno per parte, quindi cambia a ogni collegamento e un vecchio messaggio non si puo' ripetere.
import CryptoKit
import Foundation
import IOBluetooth

/// Messaggi: 2 byte di lunghezza + contenuto. I primi due sono i numeri casuali, in chiaro; poi tutto cifrato.
final class SecureChannel {
    let session = Session(nil)
    private let receiver: Receiver, write: (Data) -> Void
    private var buffer = Data(), keys: (mine: SymmetricKey, theirs: SymmetricKey)?
    private var sent: UInt64 = 0, received: UInt64 = 0

    init(_ receiver: Receiver, write: @escaping (Data) -> Void) {
        self.receiver = receiver
        self.write = write
        send(Self.raw(session.nonce))
    }

    private static func raw(_ hex: String) -> Data {
        let d = Array(hex.utf8)
        return Data(stride(from: 0, to: d.count, by: 2).map { UInt8(String(decoding: d[$0...($0 + 1)], as: UTF8.self), radix: 16)! })
    }

    private func send(_ body: Data) { write(Data([UInt8(body.count >> 8), UInt8(body.count & 255)]) + body) }

    private static func counter(_ n: UInt64) -> ChaChaPoly.Nonce {
        try! ChaChaPoly.Nonce(data: Data(count: 4) + withUnsafeBytes(of: n.bigEndian) { Data($0) })
    }

    /// false = canale da chiudere.
    func receive(_ data: Data) -> Bool {
        buffer.append(data)
        while buffer.count >= 2 {
            let start = buffer.startIndex, size = Int(buffer[start]) << 8 | Int(buffer[start + 1])
            guard size > 0, size <= 2100 else { return false }
            guard buffer.count >= size + 2 else { break }
            let body = Data(buffer[(start + 2)..<(start + 2 + size)])
            buffer = Data(buffer[(start + 2 + size)...])
            guard let keys else {
                guard size == 16, !receiver.config.token.isEmpty else { return false }
                let token = SymmetricKey(data: Data(receiver.config.token.utf8)), salt = Self.raw(session.nonce) + body
                func derive(_ info: String) -> SymmetricKey {
                    HKDF<SHA256>.deriveKey(inputKeyMaterial: token, salt: salt, info: Data(info.utf8), outputByteCount: 32)
                }
                self.keys = (derive("becockpit mac"), derive("becockpit pi"))
                continue
            }
            guard size > 16, let box = try? ChaChaPoly.SealedBox(nonce: Self.counter(received), ciphertext: body.dropLast(16), tag: body.suffix(16)),
                  let plain = try? ChaChaPoly.open(box, using: keys.theirs) else { return false }
            received += 1
            let reply = Data(receiver.handle(String(decoding: plain, as: UTF8.self), session).utf8)
            guard reply.count < 60000, let sealed = try? ChaChaPoly.seal(reply, using: keys.mine, nonce: Self.counter(sent)) else { return false }
            sent += 1
            send(sealed.ciphertext + sealed.tag)
        }
        return true
    }
}

/// Non LE: sul Raspberry Pi 5 il LE cadeva dopo 0,4 s di silenzio radio, soprattutto con il Wi-Fi acceso.
final class BluetoothServer: NSObject, IOBluetoothRFCOMMChannelDelegate {
    private let receiver: Receiver
    private var record: IOBluetoothSDPServiceRecord?, notification: IOBluetoothUserNotification?
    private var links: [ObjectIdentifier: (radio: IOBluetoothRFCOMMChannel, secure: SecureChannel)] = [:]
    private var writing: [NSData] = []  // restano in memoria finche' la radio non li ha spediti
    private var problem = ""

    var status: String {
        if !problem.isEmpty { return problem }
        guard let host = IOBluetoothHostController.default(), host.powerState.rawValue == 1 else { return "spento sul Mac" }
        return links.isEmpty ? "pronto" : "collegato"
    }

    /// Indirizzo del Mac, che il Raspberry chiede una volta via rete.
    var address: String? {
        IOBluetoothHostController.default()?.addressAsString()?.replacingOccurrences(of: "-", with: ":").uppercased()
    }

    init(_ receiver: Receiver) {
        self.receiver = receiver
        super.init()
        func uuid(_ hex: String) -> Data { Data(stride(from: 0, to: hex.count, by: 2).map { UInt8(hex.dropFirst($0).prefix(2), radix: 16)! }) }
        let service: [String: Any] = [
            "0001 - ServiceClassIDList": [uuid("7b1f0a105c0e4c7b9a52be0c09170001")],
            "0004 - ProtocolDescriptorList": [[uuid("0100")], [uuid("0003"), ["DataElementType": 1, "DataElementSize": 1, "DataElementValue": 7] as [String: Any]]],
            "0005 - BrowseGroupList": [uuid("1002")],
            "0100 - ServiceName*": "BeCockpit",
        ]
        record = IOBluetoothSDPServiceRecord.publishedServiceRecord(with: service)
        var channel: BluetoothRFCOMMChannelID = 0
        guard let record, record.getRFCOMMChannelID(&channel) == kIOReturnSuccess else { problem = "servizio non pubblicato"; return }
        notification = IOBluetoothRFCOMMChannel.register(forChannelOpenNotifications: self, selector: #selector(opened(_:channel:)),
                                                         withChannelID: channel, direction: kIOBluetoothUserNotificationChannelDirectionIncoming)
        if notification == nil { problem = "canale non disponibile" }
    }

    @objc private func opened(_ note: IOBluetoothUserNotification, channel: IOBluetoothRFCOMMChannel) {
        guard links.count < 4 else { channel.close(); return }
        channel.setDelegate(self)
        if channel.isOpen() { start(channel) }
    }

    func rfcommChannelOpenComplete(_ channel: IOBluetoothRFCOMMChannel!, status error: IOReturn) {
        if error == kIOReturnSuccess { start(channel) }
    }

    private func start(_ channel: IOBluetoothRFCOMMChannel) {
        let id = ObjectIdentifier(channel)
        guard links[id] == nil else { return }
        let secure = SecureChannel(receiver) { [weak self, weak channel] data in
            guard let self, let channel else { return }
            var rest = data
            while !rest.isEmpty {
                let part = NSMutableData(data: rest.prefix(Int(max(channel.getMTU(), 32))))
                rest = Data(rest.dropFirst(part.length))
                self.writing.append(part)
                if channel.writeAsync(part.mutableBytes, length: UInt16(part.length), refcon: nil) != kIOReturnSuccess { self.writing.removeLast() }
            }
        }
        links[id] = (channel, secure)
        secure.session.onClose = { [weak self] in self?.links.removeValue(forKey: id)?.radio.close() }
        receiver.adopt(secure.session)
    }

    func rfcommChannelWriteComplete(_ channel: IOBluetoothRFCOMMChannel!, refcon: UnsafeMutableRawPointer!, status error: IOReturn) {
        if !writing.isEmpty { writing.removeFirst() }
    }

    func rfcommChannelData(_ channel: IOBluetoothRFCOMMChannel!, data: UnsafeMutableRawPointer!, length: Int) {
        guard let link = links[ObjectIdentifier(channel)] else { return }
        if !link.secure.receive(Data(bytes: data, count: length)) { receiver.close(link.secure.session) }
    }

    func rfcommChannelClosed(_ channel: IOBluetoothRFCOMMChannel!) {
        if let link = links[ObjectIdentifier(channel)] { receiver.close(link.secure.session) }
    }
}
