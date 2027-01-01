#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Compila e, se si indica la porta, carica il firmware S3 o C3.
#   ./compila.sh dongle [porta]   chiavetta LilyGO T-Dongle-S3
#   ./compila.sh s3 [porta]       altre schede ESP32-S3
#   ./compila.sh c3 [porta]       ESP32-C3, tastiera Bluetooth (non ha secrets.h)
# La compilazione contiene Wi-Fi e token: resta in app/build, che non viene versionata.
set -euo pipefail
cd "$(dirname "$0")"
cli=$(command -v arduino-cli || echo "/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli")
board="esp32:esp32:esp32s3:USBMode=default,CDCOnBoot=cdc"
case "${1:-}" in
  dongle) board="$board,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB"; flags="-DT_DONGLE_S3" ;;
  s3) flags="" ;;
  c3) flags=""; board="esp32:esp32:esp32c3:CDCOnBoot=cdc"; SKETCH=becockpit_c3 ;;
  *) sed -n '4,8p' "$0"; exit 1 ;;
esac
sketch="${SKETCH:-becockpit_s3}"
[ "$1" = c3 ] || [ -f "$sketch/secrets.h" ] || { echo "Manca secrets.h: copiare secrets.example.h e compilarlo."; exit 1; }
out="${OUT:-../app/build/firmware-$1}"
"$cli" compile -b "$board" --build-property "compiler.cpp.extra_flags=$flags" --output-dir "$out" "$sketch"
if [ -n "${2:-}" ]; then "$cli" upload -b "$board" -p "$2" --input-dir "$out" "$sketch"; fi
