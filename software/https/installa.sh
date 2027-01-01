#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# HTTPS sul Raspberry con una CA di casa (ACME). Uso:
#   ./https/installa.sh becockpit.casa.lan https://ca.casa.lan/acme/acme/directory root.crt
#   ./https/installa.sh --togli
set -euo pipefail
root="$(realpath -- "${3:-.}")"  # prima di cambiare cartella
cd "$(dirname "$0")"
if [ "${1:-}" = --togli ]; then
  sudo systemctl disable --now caddy
  sudo rm -f /etc/systemd/system/becockpit.service.d/https.conf /etc/systemd/system/caddy.service.d/becockpit.conf
  sudo systemctl daemon-reload
  sudo systemctl restart becockpit
  echo "HTTPS tolto: resta http sulla porta 8080."
  exit
fi
[ $# = 3 ] && [ -f "$root" ] || { sed -n '4,6p' installa.sh; exit 1; }
[[ "$1" =~ ^[A-Za-z0-9.-]+$ && "$2" =~ ^https://[A-Za-z0-9.:/_-]+$ ]] || { echo "Nome o indirizzo della CA non valido."; exit 1; }
curl -fsS -m 8 --cacert "$root" -o /dev/null "$2" || { echo "La CA non risponde, o il certificato non e' il suo."; exit 1; }
command -v caddy > /dev/null || { sudo apt-get update -q; sudo apt-get install -y -q caddy; }
[ -e /etc/caddy/Caddyfile.prima-becockpit ] || sudo cp -p /etc/caddy/Caddyfile /etc/caddy/Caddyfile.prima-becockpit
sudo install -m 644 Caddyfile /etc/caddy/Caddyfile
sudo install -m 644 "$root" /etc/caddy/becockpit-root.crt
sudo mkdir -p /etc/systemd/system/caddy.service.d /etc/systemd/system/becockpit.service.d
printf '[Service]\nEnvironment=BECOCKPIT_HTTPS=%s BECOCKPIT_CA=%s BECOCKPIT_SERVER=127.0.0.1:8080\n' "$1" "$2" | sudo tee /etc/systemd/system/caddy.service.d/becockpit.conf > /dev/null
printf '[Service]\nEnvironment=BECOCKPIT_HTTPS=%s\n' "$1" | sudo tee /etc/systemd/system/becockpit.service.d/https.conf > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable -q caddy
sudo systemctl restart becockpit caddy
for _ in $(seq 1 30); do
  curl -fsS -m 2 --cacert "$root" -o /dev/null "https://$1/" 2> /dev/null && { echo "Pronto: https://$1"; exit; }
  sleep 1
done
echo "Il certificato non e' ancora arrivato. Guarda: journalctl -u caddy -n 20"
exit 1
