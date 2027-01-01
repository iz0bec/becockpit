#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Crea lo zip dell'app da allegare alla release: per chip Apple e Intel, senza certificati personali.
# Uso: app/distribuisci.sh CARTELLA-DI-DESTINAZIONE
set -euo pipefail
[ $# -eq 1 ] && [ -d "$1" ] || { echo "Uso: $0 CARTELLA-DI-DESTINAZIONE"; exit 1; }
out=$(cd "$1" && pwd)
cd "$(dirname "$0")/.."
# Si compila in una cartella neutra: nell'app non resta il percorso di questo Mac.
work=$(mktemp -d /private/tmp/becockpit.XXXXXX); trap 'rm -rf "$work"' EXIT
mkdir -p "$work/software/app" "$work/software/server" "$work/software/tests"
cp app/*.swift app/build.sh "$work/software/app/"
cp -R server/web "$work/software/server/"
cp -R blender "$work/software/"
cp tests/finto_logic.swift "$work/software/tests/"
find "$work" \( -name .DS_Store -o -name __pycache__ \) -prune -exec rm -rf {} +
env -u SIGN_ID ARCHS="arm64 x86_64" "$work/software/app/build.sh" < /dev/null
app="$work/software/app/build/BeCockpit.app"
cp ../LICENSE "$app/Contents/Resources/LICENSE"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
# Dati personali: nome utente, indirizzi di posta e di rete, token di questo Mac (mai mostrati).
config="$HOME/Library/Application Support/BeCockpit/config.json"
[ -f "$config" ] || { echo "Fermo: manca la configurazione dell'app, non posso controllare il token."; exit 1; }
python3 -I -c 'import json,sys; t=json.load(open(sys.argv[1])).get("token",""); len(t) >= 16 or sys.exit("token non valido"); print(t)' "$config" > "$work/token"
if grep -r -a -l -F -f "$work/token" "$app" || grep -r -a -l -E "$(id -un)|/Users/[a-z]|192\.168\.[0-9]+\.[0-9]+|[A-Za-z0-9._-]+@(gmail|icloud|me)\." "$app"; then
  echo "Fermo: nei file qui sopra ci sono dati personali."; exit 1
fi
version=$(/usr/libexec/PlistBuddy -c "Print CFBundleShortVersionString" "$app/Contents/Info.plist")
zip="$out/BeCockpit-$version-Mac.zip"
rm -f "$zip"
ditto -c -k --norsrc --keepParent "$app" "$zip"
cp "$work/software/app/build/becockpit-blender.zip" "$out/"
echo "Creata: $zip"
shasum -a 256 "$zip"
