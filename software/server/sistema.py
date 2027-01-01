# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stato degli aggiornamenti di Raspberry Pi OS, scritto da sistema/becockpit-sistema. Qui si legge soltanto."""
import json
from pathlib import Path

FILE, BOOT = Path("/var/lib/becockpit-sistema/stato.json"), Path("/proc/sys/kernel/random/boot_id")
PROGRAM = Path("/usr/local/sbin/becockpit-sistema")
UNITS = {"check": "becockpit-sistema@controlla.service", "install": "becockpit-sistema@installa.service"}


def read():
    """Ultimo stato; {} se non si e' mai controllato, None se il pulsante non e' installato."""
    if not PROGRAM.exists():
        return None
    try:
        data = json.loads(FILE.read_text("utf-8"))
        boot = BOOT.read_text().strip()
    except (OSError, ValueError):
        return {}
    same = data.pop("boot", "") == boot
    if data["running"] and not same:  # la corrente e' mancata a meta'
        data.update(running=False, ok=False, text="Interrotto da uno spegnimento. Riprova: riparte da dove era rimasto.")
    if not same:
        data["reboot"] = False
    return data


def busy():
    """Sta installando: non e' il momento di riavviare o spegnere."""
    data = read() or {}
    return bool(data.get("running")) and data["action"] == "installa"
