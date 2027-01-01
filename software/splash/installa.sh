#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Schermata d'avvio BeCockpit sul Raspberry Pi
# e sessione con la sola pulsantiera, senza desktop.
# Uso: ./installa.sh             installa tutto
#      ./installa.sh --desktop   al prossimo avvio torna il desktop (la schermata d'avvio resta)
#      ./installa.sh --togli     rimette tutto come prima
set -euo pipefail
cd "$(dirname "$0")"
THEME=/usr/share/plymouth/themes/becockpit
SAVE=/var/lib/becockpit-splash
[ "$(id -u)" -ne 0 ] || { echo "Eseguire senza sudo"; exit 1; }
export PATH="$PATH:/usr/sbin:/sbin"
for tool in plymouth-set-default-theme update-initramfs; do
  command -v "$tool" >/dev/null || { echo "Manca $tool: schermata non modificata"; exit 1; }
done
# I file d'avvio si riscrivono: servono spazio e un'alimentazione stabile.
[ "$(df --output=avail -m /boot/firmware | tail -1)" -ge 100 ] || { echo "Poco spazio in /boot/firmware"; exit 1; }
if command -v vcgencmd >/dev/null && [ "$(vcgencmd get_throttled | cut -d= -f2)" != "0x0" ]; then
  echo "Ci sono stati cali di tensione: sistemare l'alimentatore, riavviare e riprovare"; exit 1
fi

CMDLINE=/boot/firmware/cmdline.txt
LIGHTDM=/etc/lightdm/lightdm.conf
EXTRA="vt.global_cursor_default=0 logo.nologo loglevel=3"

session() {  # sessione aperta da sola all'avvio
  sudo sed -i "s/^autologin-session=.*/autologin-session=$1/" "$LIGHTDM"
}

kernel_line() {  # cmdline.txt deve restare una riga sola con root=
  local new; new="$(mktemp)"
  sed "$1" "$CMDLINE" | head -1 > "$new"
  grep -q ' root=' "$new" && grep -q rootwait "$new" || { echo "cmdline.txt non modificato"; rm -f "$new"; return; }
  sudo cp "$new" "$CMDLINE.nuovo" && sudo mv "$CMDLINE.nuovo" "$CMDLINE"; rm -f "$new"; sync
}

rebuild() {  # solo il kernel in uso: gli altri restano avviabili
  sudo update-initramfs -u -k "$(uname -r)"
  sync
}

if [ "${1:-}" = "--desktop" ]; then
  session "$(cat "$SAVE/sessione" 2>/dev/null || echo rpd-labwc)"
  echo "Al prossimo riavvio torna il desktop. Per la pulsantiera: ./installa.sh"
  exit 0
fi
if [ "${1:-}" = "--togli" ]; then
  session "$(cat "$SAVE/sessione" 2>/dev/null || echo rpd-labwc)"
  kernel_line "s/ $EXTRA//"
  sudo rm -rf /usr/local/bin/becockpit-sessione /usr/local/share/becockpit /usr/share/wayland-sessions/becockpit.desktop
  OLD="$(cat "$SAVE/tema" 2>/dev/null || echo pix)"
  sudo plymouth-set-default-theme "$OLD"
  rebuild
  echo "Rimessa la schermata di prima: $OLD"
  exit 0
fi

OLD="$(sudo plymouth-set-default-theme)"
sudo mkdir -p "$SAVE"
if [ "$OLD" != becockpit ]; then echo "$OLD" | sudo tee "$SAVE/tema" >/dev/null; fi
# Copie dei file d'avvio, solo la prima volta
for f in "$CMDLINE" "$LIGHTDM" /boot/firmware/initramfs_2712; do
  if [ -f "$f" ] && ! sudo test -e "$SAVE/$(basename "$f")"; then sudo cp -p "$f" "$SAVE/"; fi
done
sudo install -d -m 755 "$THEME"
sudo install -m 644 becockpit/* "$THEME/"
sudo plymouth-set-default-theme becockpit
if ! rebuild || ! lsinitramfs "/boot/initrd.img-$(uname -r)" | grep "plymouth/themes/becockpit/logo.png" >/dev/null; then
  echo "Qualcosa non va: rimetto la schermata di prima"
  sudo plymouth-set-default-theme "$(cat "$SAVE/tema")"
  rebuild
  exit 1
fi
grep -qw splash /boot/firmware/cmdline.txt || echo "In /boot/firmware/cmdline.txt manca la parola splash: la schermata non si vedra'"
grep -q vt.global_cursor_default "$CMDLINE" || kernel_line "s/\$/ $EXTRA/"

# Sessione con la sola pulsantiera
if command -v labwc >/dev/null && command -v swaybg >/dev/null && grep -q '^autologin-session=' "$LIGHTDM"; then
  sudo install -d -m 755 /usr/local/share/becockpit
  sudo install -m 644 sessione/autostart sessione/sfondo.png /usr/local/share/becockpit/
  sudo install -m 755 sessione/becockpit-sessione /usr/local/bin/
  sudo install -m 644 sessione/becockpit.desktop /usr/share/wayland-sessions/
  NOW="$(sed -n 's/^autologin-session=//p' "$LIGHTDM" | head -1)"
  if [ "$NOW" != becockpit ]; then echo "$NOW" | sudo tee "$SAVE/sessione" >/dev/null; fi
  session becockpit
else
  echo "Sessione dedicata non installata: serve Raspberry Pi OS con labwc e accesso automatico"
fi
echo "Fatto. Si vede al prossimo riavvio."
