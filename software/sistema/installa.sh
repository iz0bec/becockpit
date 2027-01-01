#!/bin/bash
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# Pulsante "Aggiorna il sistema": programma di root, due comandi permessi e un controllo a settimana, che non installa nulla.
# Uso: ./installa.sh   oppure   ./installa.sh --togli
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -ne 0 ] || { echo "Eseguire senza sudo"; exit 1; }
if [ "${1:-}" = --togli ]; then
  sudo systemctl disable --now becockpit-sistema.timer 2>/dev/null || true
  sudo rm -f /etc/sudoers.d/becockpit-sistema /etc/systemd/system/becockpit-sistema@.service /etc/systemd/system/becockpit-sistema.timer /usr/local/sbin/becockpit-sistema
  sudo systemctl daemon-reload; echo "Tolto."; exit 0
fi
DATA="$(realpath ../data)"
sudo install -m 755 -o root -g root becockpit-sistema /usr/local/sbin/becockpit-sistema
sudo tee /etc/systemd/system/becockpit-sistema@.service > /dev/null <<UNIT
[Unit]
Description=BeCockpit: %i gli aggiornamenti del sistema
After=network-online.target

[Service]
Type=oneshot
Environment="BECOCKPIT_DATA=$DATA"
ExecStart=/usr/local/sbin/becockpit-sistema %i
Nice=10
IOSchedulingClass=idle
UNIT
sudo tee /etc/systemd/system/becockpit-sistema.timer > /dev/null <<'UNIT'
[Unit]
Description=BeCockpit: cerca gli aggiornamenti del sistema una volta a settimana

[Timer]
OnCalendar=Mon 04:30
RandomizedDelaySec=1h
Persistent=true
Unit=becockpit-sistema@controlla.service

[Install]
WantedBy=timers.target
UNIT
RULES="$(mktemp)"
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl --no-block start becockpit-sistema@controlla.service, /usr/bin/systemctl --no-block start becockpit-sistema@installa.service" > "$RULES"
if sudo visudo -cqf "$RULES"; then sudo install -m 440 -o root -g root "$RULES" /etc/sudoers.d/becockpit-sistema; fi
rm -f "$RULES"
sudo systemctl daemon-reload
sudo systemctl enable --now becockpit-sistema.timer
echo "Aggiornamento del sistema pronto: dalla configurazione, oppure  becockpit sistema"
