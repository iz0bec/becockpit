# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Avvio in Docker: il programma gira da una copia in /data, che si puo' aggiornare senza toccare Docker.
Un'immagine ricostruita piu' nuova vince sulla copia; una copia mancante o rovinata si rifa' dall'immagine."""
import os
import shutil
import sys
from pathlib import Path

from updates import parse


def version(server):
    try:
        return parse((server / "version.txt").read_text("utf-8")) if (server / "app.py").exists() else None
    except (OSError, UnicodeDecodeError):
        return None


def ready(image, data):
    server = data / "program/server"
    if (version(server) or (0,)) < version(image):
        fresh = data / "program/fresh"
        shutil.rmtree(fresh, ignore_errors=True)
        shutil.copytree(image, fresh, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.rmtree(server, ignore_errors=True)
        os.rename(fresh, server)
    return server


if __name__ == "__main__":
    home = Path(sys.argv[1] if len(sys.argv) > 1 else "/data")
    os.execv(sys.executable, [sys.executable, str(ready(Path(__file__).resolve().parent, home) / "app.py"), "--data", str(home)])
