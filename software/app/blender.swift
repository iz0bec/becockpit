// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Collegamento con il componente per Blender: socket locale nella cartella privata dell'app, mai in rete.
// Blender invia una riga JSON quando qualcosa cambia; i comandi vanno nell'altro verso.
import Foundation

final class BlenderLink {
    private let path: String
    private var listener: Int32 = -1, peer: Int32 = -1
    private var accepting: DispatchSourceRead?, reading: DispatchSourceRead?
    private var buffer = Data()
    private var state = "{}"
    private var rev = 0

    init(path: String) {
        self.path = path
        var address = sockaddr_un()
        address.sun_family = sa_family_t(AF_UNIX)
        let bytes = Array(path.utf8)
        guard bytes.count < MemoryLayout.size(ofValue: address.sun_path) else { return }
        withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: bytes) }
        listener = socket(AF_UNIX, SOCK_STREAM, 0)
        unlink(path)
        let size = socklen_t(MemoryLayout<sockaddr_un>.size)
        let bound = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(listener, $0, size) }
        }
        guard bound == 0, chmod(path, 0o600) == 0, listen(listener, 2) == 0 else {
            Darwin.close(listener); listener = -1
            return
        }
        let source = DispatchSource.makeReadSource(fileDescriptor: listener, queue: .main)
        source.setEventHandler { [weak self] in self?.accept() }
        source.resume()
        accepting = source
    }

    private func accept() {
        let fd = Darwin.accept(listener, nil, nil)
        guard fd >= 0 else { return }
        drop()  // vale l'ultimo Blender che si collega
        var on: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
        _ = fcntl(fd, F_SETFL, O_NONBLOCK)
        peer = fd
        let source = DispatchSource.makeReadSource(fileDescriptor: fd, queue: .main)
        source.setEventHandler { [weak self] in self?.read(fd) }
        source.setCancelHandler { Darwin.close(fd) }
        source.resume()
        reading = source
    }

    private func drop() {
        reading?.cancel()
        reading = nil
        peer = -1
        buffer = Data()
        state = "{}"
        rev += 1
    }

    private func read(_ fd: Int32) {
        guard fd == peer else { return }
        var chunk = [UInt8](repeating: 0, count: 8192)
        let count = recv(fd, &chunk, chunk.count, 0)
        if count < 0 && errno == EAGAIN { return }
        guard count > 0, buffer.count < 65536 else { return drop() }
        buffer.append(contentsOf: chunk[0..<count])
        while let end = buffer.firstIndex(of: 10) {
            let line = Data(buffer[..<end])
            buffer = Data(buffer[(end + 1)...])
            guard line.count < 4000, (try? JSONSerialization.jsonObject(with: line)) is [String: Any] else { continue }
            state = String(decoding: line, as: UTF8.self)
            rev += 1
        }
    }

    func snapshot(since known: Int) -> String {
        known == rev ? "" : "{\"on\":\(peer >= 0 && state != "{}"),\"rev\":\(rev),\"s\":\(state)}"
    }

    func command(_ text: String) -> String {
        guard peer >= 0 else { return "ERR Blender non collegato" }
        guard text.count <= 60, text.range(of: "^[A-Za-z0-9_ -]+$", options: .regularExpression) != nil else {
            return "ERR comando per Blender non valido"
        }
        let line = Array((text + "\n").utf8)
        return Darwin.send(peer, line, line.count, 0) == line.count ? "OK" : "ERR Blender occupato"
    }
}
