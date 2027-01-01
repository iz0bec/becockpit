// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Volume dell'uscita audio in uso, per la touch bar.
import AudioToolbox
import CoreAudio

enum Volume {
    private static func address(_ selector: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope) -> AudioObjectPropertyAddress {
        AudioObjectPropertyAddress(mSelector: selector, mScope: scope, mElement: kAudioObjectPropertyElementMain)
    }

    private static func output() -> AudioObjectID? {
        var where_ = address(kAudioHardwarePropertyDefaultOutputDevice, kAudioObjectPropertyScopeGlobal)
        var id = AudioObjectID(0), size = UInt32(MemoryLayout<AudioObjectID>.size)
        let result = AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &where_, 0, nil, &size, &id)
        return result == noErr && id != 0 ? id : nil
    }

    private static func read<T>(_ id: AudioObjectID, _ selector: AudioObjectPropertySelector, _ start: T) -> T? {
        var where_ = address(selector, kAudioDevicePropertyScopeOutput), value = start, size = UInt32(MemoryLayout<T>.size)
        return AudioObjectGetPropertyData(id, &where_, 0, nil, &size, &value) == noErr ? value : nil
    }

    /// "OK VOL 45 0" (percentuale, muto) oppure ERR: molte uscite HDMI e digitali non hanno un volume regolabile.
    static func status() -> String {
        guard let id = output(), let level = read(id, kAudioHardwareServiceDeviceProperty_VirtualMainVolume, Float32(0)) else {
            return "ERR questa uscita audio non ha un volume regolabile"
        }
        return "OK VOL \(Int((level * 100).rounded())) \(read(id, kAudioDevicePropertyMute, UInt32(0)) == 1 ? 1 : 0)"
    }

    static func set(_ percent: Int) -> String {
        guard let id = output() else { return "ERR nessuna uscita audio" }
        var where_ = address(kAudioHardwareServiceDeviceProperty_VirtualMainVolume, kAudioDevicePropertyScopeOutput)
        var level = Float32(percent) / 100
        guard AudioObjectSetPropertyData(id, &where_, 0, nil, UInt32(MemoryLayout<Float32>.size), &level) == noErr else {
            return "ERR questa uscita audio non ha un volume regolabile"
        }
        if percent > 0, read(id, kAudioDevicePropertyMute, UInt32(0)) == 1 {  // alzando il volume si toglie il muto
            var mute = address(kAudioDevicePropertyMute, kAudioDevicePropertyScopeOutput), off = UInt32(0)
            AudioObjectSetPropertyData(id, &mute, 0, nil, UInt32(MemoryLayout<UInt32>.size), &off)
        }
        return status()
    }
}
