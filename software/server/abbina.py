#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Abbinamento Bluetooth permanente tra il Raspberry e un Mac. Lo avvia la pagina delle impostazioni, oppure
"becockpit bluetooth abbina" da ssh o dal terminale della pagina: la procedura e' una sola.
Il Mac si vede solo con Impostazioni di Sistema > Bluetooth aperto: le apre l'app (comando S)."""
import asyncio
import os
import pty
import re
import select
import subprocess
import threading
import time

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\x01\x02\r]")


class Control:
    """bluetoothctl con un terminale finto: serve a ricevere la domanda sul numero."""
    def __init__(self, stop):
        self.stop = stop
        self.master, slave = pty.openpty()
        self.process = subprocess.Popen(["bluetoothctl", "--agent", "DisplayYesNo"], stdin=slave, stdout=slave, stderr=slave, close_fds=True)
        os.close(slave)
        self.text = ""

    def send(self, line):
        os.write(self.master, (line + "\n").encode())

    def wait(self, pattern, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.stop.is_set():
                raise InterruptedError("Annullato: nessun abbinamento.")
            found = re.search(pattern, self.text)
            if found:
                self.text = self.text[found.end():]
                return found
            if select.select([self.master], [], [], 0.3)[0]:
                self.text += ANSI.sub("", os.read(self.master, 4096).decode(errors="replace"))
        return None


def info(address):
    return subprocess.run(["bluetoothctl", "info", address], capture_output=True, text=True, timeout=10).stdout


def forget(address):
    subprocess.run(["bluetoothctl", "remove", address], capture_output=True, timeout=10)


def pair(address, tell, same, stop, look=False):
    """Blocca anche due minuti: va eseguito in un thread. tell(passo, testo) racconta, same(numero) chiede se e' uguale.
    Restituisce la frase finale; ConnectionError se non riesce, InterruptedError se si annulla."""
    control = Control(stop)
    try:
        control.wait(r"Agent registered", 5)
        control.send("pairable on")
        control.send("scan bredr")
        if not control.wait(re.escape(address), 40):
            raise ConnectionError("Il Mac non si vede. Apri Impostazioni di Sistema > Bluetooth sul Mac, lascialo aperto e riprova.")
        if look:
            return "Il Mac si vede."
        tell("wait", "Mac trovato. Chiedo l'abbinamento…")
        control.send("scan off")
        stop.wait(1)
        control.text = ""
        control.send("pair " + address)
        question = control.wait(r"Confirm passkey (\d{6})|Failed to pair: (\S+)|Pairing successful", 40)
        if question and question[1]:
            yes = same(question[1])
            control.send("yes" if yes else "no")
            if not yes:
                raise InterruptedError("Annullato: nessun abbinamento.")
            tell("wait", "Ora conferma anche sul Mac, se non l'hai già fatto.")
            question = control.wait(r"Failed to pair: (\S+)|Pairing successful", 40)
        stop.wait(2)
        if "Bonded: yes" not in info(address):
            raise ConnectionError("Abbinamento non riuscito. Riprova." + (f" ({question[0]})" if question else ""))
        control.send("trust " + address)
        control.wait(r"trust succeeded", 5)
        return "Fatto: Bluetooth abbinato."
    finally:
        try:
            for line in ("scan off", "pairable off", "quit"):
                control.send(line)
            time.sleep(0.5)
        except OSError:
            pass
        control.process.terminate()
        control.process.wait()
        os.close(control.master)


class Pairing:
    """Un abbinamento alla volta. "state" va ai display: id e nome del Mac, passo, testo e numero da confrontare.
    Passi: search, wait, ask (c'e' un numero da confermare), done, failed."""
    ANSWER = 55  # secondi per rispondere: dopo, anche il Mac ha smesso di aspettare

    def __init__(self, notify):
        self.notify, self.state, self.task = notify, {}, None
        self.stop, self.answered, self.yes = threading.Event(), threading.Event(), False

    @property
    def busy(self):
        return self.state.get("step") in ("search", "wait", "ask")

    def _set(self, step, text, code=""):
        self.state = {**self.state, "step": step, "text": text, "code": code}
        asyncio.get_running_loop().create_task(self.notify())

    def start(self, cid, name, address, text, look=False):
        if self.busy:
            raise ValueError("C'è già un abbinamento in corso")
        self.stop, self.answered, self.yes = threading.Event(), threading.Event(), False
        self.state = {"id": cid, "name": name}
        self._set("search", text)
        self.task = asyncio.create_task(self._run(address, look))

    async def _run(self, address, look):
        loop, stop, answered = asyncio.get_running_loop(), self.stop, self.answered

        def tell(step, text, code=""):
            loop.call_soon_threadsafe(self._set, step, text, code)

        def same(code):
            tell("ask", "Sul Mac c'è lo stesso numero? Conferma qui e anche sul Mac.", code)
            end = time.monotonic() + self.ANSWER
            while not answered.wait(0.2):
                if stop.is_set() or time.monotonic() > end:
                    return False
            return self.yes
        try:
            self._set("done", await asyncio.to_thread(pair, address, tell, same, stop, look))
        except (ConnectionError, InterruptedError) as exc:
            self._set("failed", str(exc))
        except (OSError, subprocess.SubprocessError) as exc:
            self._set("failed", f"Abbinamento non riuscito: {exc}")

    def answer(self, yes):
        if self.state.get("step") != "ask":
            raise ValueError("Non c'è nessun numero da confermare")
        self.yes = yes
        self.answered.set()

    def cancel(self):
        self.stop.set()

    def close(self):
        if not self.busy:
            self.state = {}
