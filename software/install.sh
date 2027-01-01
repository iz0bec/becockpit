#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Installazione sul Raspberry Pi 5 (Raspberry Pi OS con desktop).
# Uso: ./install.sh          dalla cartella software/, come utente normale
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" -ne 0 ] || { echo "Eseguire senza sudo"; exit 1; }

sudo apt-get update
sudo apt-get install -y python3-aiohttp python3-gpiozero python3-lgpio python3-cryptography bluez fonts-noto-color-emoji chromium avahi-daemon

# Il gestore audio non deve usare il Bluetooth: si collegherebbe al Mac come cuffia. L'audio normale resta com'e'.
mkdir -p "$HOME/.config/wireplumber/wireplumber.conf.d"
printf 'wireplumber.profiles = {\n  main = {\n    monitor.bluez = disabled\n    monitor.bluez-midi = disabled\n  }\n}\n' \
  > "$HOME/.config/wireplumber/wireplumber.conf.d/50-becockpit-niente-bluetooth.conf"
systemctl --user restart wireplumber 2>/dev/null || true

sudo tee /etc/systemd/system/becockpit.service >/dev/null <<UNIT
[Unit]
Description=BeCockpit
# Non aspetta la rete: la pulsantiera compare prima, i collegamenti arrivano da soli
After=network.target

[Service]
User=$USER
SupplementaryGroups=gpio
# lgpio crea un file di lavoro nella cartella corrente: deve essere scrivibile
RuntimeDirectory=becockpit
WorkingDirectory=/run/becockpit
ExecStart=/usr/bin/python3 "$DIR/server/app.py"
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
# I pulsanti Riavvia e Spegni del configuratore: permesso solo per questi tre comandi.
RULES="$(mktemp)"
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl --no-block restart becockpit, /usr/bin/systemctl --no-block reboot, /usr/bin/systemctl --no-block poweroff" > "$RULES"
if sudo visudo -cqf "$RULES"; then sudo install -m 440 -o root -g root "$RULES" /etc/sudoers.d/becockpit; fi
rm -f "$RULES"
"$DIR/sistema/installa.sh"
sudo systemctl daemon-reload
sudo systemctl enable becockpit
sudo systemctl restart becockpit

# Pulsantiera a tutto schermo all'avvio del desktop (labwc)
BROWSER="$(command -v chromium || command -v chromium-browser || true)"
AUTOSTART="$HOME/.config/labwc/autostart"
if [ -n "$BROWSER" ]; then
  mkdir -p "$(dirname "$AUTOSTART")"
  grep -q "localhost:8080" "$AUTOSTART" 2>/dev/null || \
    echo "(sleep 5; $BROWSER --kiosk --noerrdialogs --disable-infobars --password-store=basic http://localhost:8080) &" >> "$AUTOSTART"
fi

[ -x "$DIR/splash/installa.sh" ] && echo "Schermata d'avvio BeCockpit, senza desktop (facoltativa): $DIR/splash/installa.sh"
sleep 2
echo
echo "PIN e token (in $DIR/data/config.json):"
grep -E '"(pin|device_token)"' "$DIR/data/config.json"
sudo ln -sf "$DIR/becockpit" /usr/local/bin/becockpit
echo "Da terminale, tutte le informazioni: becockpit"
echo "Da telefono o tablet: http://$(hostname).local:8080"
