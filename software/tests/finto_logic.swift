// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Finto Logic per i test: righe esadecimali da stdin -> BeCockpit; cio' che arriva -> stdout.
import CoreMIDI
import Foundation

let name = CommandLine.arguments[1]
func label(_ e: MIDIEndpointRef) -> String {
    var text: Unmanaged<CFString>?
    MIDIObjectGetStringProperty(e, kMIDIPropertyName, &text)
    return text?.takeRetainedValue() as String? ?? ""
}
var client = MIDIClientRef(), input = MIDIPortRef(), output = MIDIPortRef()
MIDIClientCreateWithBlock("finto logic" as CFString, &client, nil)
MIDIInputPortCreateWithBlock(client, "in" as CFString, &input) { list, _ in
    for packet in list.unsafeSequence() {
        let start = UnsafeRawPointer(packet).advanced(by: MemoryLayout<MIDIPacket>.offset(of: \.data)!)
        let bytes = UnsafeRawBufferPointer(start: start, count: Int(packet.pointee.length))
        print(bytes.map { String(format: "%02X", $0) }.joined(separator: " ")); fflush(stdout)
    }
}
MIDIOutputPortCreate(client, "out" as CFString, &output)
var target: MIDIEndpointRef = 0
for _ in 0..<50 where target == 0 {
    if let s = (0..<MIDIGetNumberOfSources()).map(MIDIGetSource).first(where: { label($0) == name }),
       let d = (0..<MIDIGetNumberOfDestinations()).map(MIDIGetDestination).first(where: { label($0) == name }) {
        MIDIPortConnectSource(input, s, nil); target = d
    } else { usleep(100_000) }
}
print(target == 0 ? "ASSENTE" : "PRONTO"); fflush(stdout)
while let line = readLine() {
    let bytes = line.split(separator: " ").compactMap { UInt8($0, radix: 16) }
    var list = MIDIPacketList()
    let packet = MIDIPacketListInit(&list)
    _ = MIDIPacketListAdd(&list, MemoryLayout<MIDIPacketList>.size, packet, 0, bytes.count, bytes)
    MIDISend(output, target, &list)
}
