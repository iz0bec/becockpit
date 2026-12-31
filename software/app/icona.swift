// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Disegna l'icona dell'app: sei tasti e una rotella. Uso: icona CARTELLA.iconset
import AppKit
let folder = URL(fileURLWithPath: CommandLine.arguments[1])
try! FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
func color(_ hex: Int) -> NSColor { NSColor(srgbRed: CGFloat(hex >> 16) / 255, green: CGFloat(hex >> 8 & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: 1) }
for size in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let side = size * scale, u = CGFloat(side) / 1024
        let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: side, pixelsHigh: side, bitsPerSample: 8, samplesPerPixel: 4,
                                      hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
        func box(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ r: CGFloat, _ c: NSColor) {
            c.setFill()
            NSBezierPath(roundedRect: NSRect(x: x * u, y: y * u, width: w * u, height: h * u), xRadius: r * u, yRadius: r * u).fill()
        }
        box(100, 100, 824, 824, 185, color(0x141824))
        let keys = [0x2563EB, 0x15803D, 0xB45309, 0x7E22CE, 0xDC2626]
        for (i, key) in keys.enumerated() { box(190 + CGFloat(i % 3) * 226, i < 3 ? 530 : 304, 192, 192, 44, color(key)) }
        box(642, 304, 192, 192, 96, color(0xDFE4F0))  // rotella
        box(728, 420, 20, 62, 10, color(0x141824))
        NSGraphicsContext.restoreGraphicsState()
        try! bitmap.representation(using: .png, properties: [:])!.write(to: folder.appendingPathComponent("icon_\(size)x\(size)\(scale == 2 ? "@2x" : "").png"))
    }
}
