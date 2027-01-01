#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Abbinamento permanente tra il Raspberry e il Mac, da eseguire sul Raspberry con un terminale.
Sul Mac tenere aperto Impostazioni di Sistema > Bluetooth: solo cosi' e' visibile.
  becockpit bluetooth abbina
  becockpit bluetooth cerca     controlla soltanto se il Mac si vede"""
import json
import os
import pty
import re
import select
import subprocess
import sys
import time
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\x01\x02\r]")


class Control:
    """bluetoothctl con un terminale finto: serve a ricevere la domanda sul numero."""
    def __init__(self):
        self.master, slave = pty.openpty()
        self.process = subprocess.Popen(["bluetoothctl", "--agent", "DisplayYesNo"], stdin=slave, stdout=slave, stderr=slave, close_fds=True)
        os.close(slave)
        self.text = ""

    def send(self, line):
        os.write(self.master, (line + "\n").encode())

    def wait(self, pattern, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            found = re.search(pattern, self.text)
            if found:
                self.text = self.text[found.end():]
                return found
            if select.select([self.master], [], [], 0.3)[0]:
                self.text += ANSI.sub("", os.read(self.master, 4096).decode(errors="replace"))
        return None


def info(address):
    return subprocess.run(["bluetoothctl", "info", address], capture_output=True, text=True, timeout=10).stdout


def main():
    config = json.loads((Path(__file__).resolve().parent.parent / "data/config.json").read_text("utf-8"))
    address = config.get("bt_address", "")
    if not re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", address):
        return print("L'indirizzo Bluetooth del Mac non è ancora noto: collega prima Raspberry e Mac in rete, con l'app aperta.")
    if "Bonded: yes" in info(address):
        return print("Il Mac è già abbinato in modo permanente.")
    control = Control()
    try:
        control.wait(r"Agent registered", 5)
        control.send("pairable on")
        control.send("scan bredr")
        print("Cerco il Mac... (sul Mac tieni aperto Impostazioni di Sistema > Bluetooth)", flush=True)
        if not control.wait(re.escape(address), 40):
            return print("Il Mac non si vede. Apri le impostazioni Bluetooth sul Mac e riprova.")
        print("Mac trovato.", flush=True)
        if "--cerca" in sys.argv:
            return None
        control.send("scan off")
        time.sleep(1)
        control.text = ""
        control.send("pair " + address)
        question = control.wait(r"Confirm passkey (\d{6})|Failed to pair: (\S+)|Pairing successful", 40)
        if question and question[1]:
            print(f"\n   Numero sul Raspberry:  {question[1]}\n")
            same = input("Sul Mac c'è lo stesso numero? Conferma anche lì. [si/no] ").strip().lower() in ("si", "sì", "s")
            control.send("yes" if same else "no")
            if not same:
                return print("Annullato: nessun abbinamento.")
            question = control.wait(r"Failed to pair: (\S+)|Pairing successful", 40)
        time.sleep(2)
        if "Bonded: yes" not in info(address):
            return print("Abbinamento non riuscito. Riprova.", question[0] if question else "")
        control.send("trust " + address)
        control.wait(r"trust succeeded", 5)
        print("Fatto: abbinamento permanente.")
    finally:
        for line in ("scan off", "pairable off", "quit"):
            control.send(line)
        time.sleep(1)
        control.process.terminate()


if __name__ == "__main__":
    main()
