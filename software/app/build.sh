#!/bin/sh
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Crea app/build/BeCockpit.app. Con SIGN_ID="certificato" il permesso Accessibilita resta
# valido dopo ogni ricompilazione (la scelta e' ricordata in build/sign-id, fuori da git);
# senza, la firma e' locale e il permesso va concesso di nuovo.
set -eu
cd "$(dirname "$0")"
app=build/BeCockpit.app
rm -rf "$app"
mkdir -p "$app/Contents/MacOS"
[ -z "${SIGN_ID:-}" ] || printf '%s\n' "$SIGN_ID" > build/sign-id
[ ! -f build/sign-id ] || SIGN_ID=$(cat build/sign-id)
# ARCHS="arm64 x86_64" crea un'app per tutti i Mac (la usa distribuisci.sh).
parts=""
for arch in ${ARCHS:-$(uname -m)}; do
  swiftc -O -swift-version 5 -target "$arch-apple-macosx13.0" main.swift mackie.swift blender.swift wirecast.swift bluetooth.swift configurator.swift cockpit.swift volume.swift -o "build/BeCockpit-$arch"
  parts="$parts build/BeCockpit-$arch"
done
lipo -create $parts -output "$app/Contents/MacOS/BeCockpit"
rm -f $parts
swiftc -swift-version 5 ../tests/finto_logic.swift -o build/finto_logic  # solo per i test
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.becockpit.mac</string>
<key>CFBundleName</key><string>BeCockpit</string>
<key>CFBundleExecutable</key><string>BeCockpit</string>
<key>CFBundleIconFile</key><string>BeCockpit</string>
<key>NSHumanReadableCopyright</key><string>Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC. Licenza GPL 3.0 o successiva, senza garanzia.</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.7</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>LSUIElement</key><true/>
<key>NSBluetoothAlwaysUsageDescription</key><string>Per ricevere i comandi della pulsantiera quando la rete non c'è.</string>
<key>NSLocalNetworkUsageDescription</key><string>Per leggere e inviare i profili alla pulsantiera.</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
<key>NSAppleEventsUsageDescription</key><string>Per mostrare e scegliere le inquadrature di Wirecast dalla pulsantiera.</string>
</dict></plist>
PLIST
# Pagine del configuratore, le stesse del Raspberry.
mkdir -p "$app/Contents/Resources"
cp -R ../server/web "$app/Contents/Resources/web"
rm -rf build/icona.iconset
swiftc -swift-version 5 icona.swift -o build/icona
build/icona build/icona.iconset
iconutil -c icns build/icona.iconset -o "$app/Contents/Resources/BeCockpit.icns"
# Componente per Blender: si installa trascinando lo zip nella finestra di Blender.
(cd ../blender/becockpit && rm -f ../../app/build/becockpit-blender.zip && zip -q ../../app/build/becockpit-blender.zip __init__.py blender_manifest.toml)
codesign --force --sign "${SIGN_ID:--}" "$app"
echo "Creata: $PWD/$app"
