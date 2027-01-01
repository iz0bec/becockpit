# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Terminale nella pagina web: solo i comandi "becockpit" di questo elenco, mai una shell.
Il testo scritto non arriva mai al sistema: si confronta con l'elenco e si lancia cli.py con parole gia' note."""
import asyncio
import os
import re
import sys
from pathlib import Path

# Comando: domanda da confermare prima, oppure "". Token, PIN e Wi-Fi nuovo restano solo in ssh.
ALLOWED = {
    "stato": "", "wifi": "", "wifi elenco": "", "computer": "", "bluetooth": "", "bluetooth cerca": "", "bluetooth abbina": "", "bluetooth conferma": "", "bluetooth annulla": "",
    "bluetooth dimentica": "Dimenticare l'abbinamento Bluetooth con il Mac?",
    "collegamento": "", "collegamento auto": "", "collegamento rete": "", "collegamento bluetooth": "Usare solo il Bluetooth verso il Mac?",
    "c3": "", "c3 accendi": "", "c3 spegni": "", "c3 abbina": "", "c3 dimentica": "Dimenticare tutti i computer abbinati al C3?",
    "schermo": "", "schermo accendi": "", "schermo spegni": "Fermare la pagina sul display? Per riaverla serve un altro dispositivo, o un riavvio.",
    "disco": "", "ssd": "", "copie": "", "aggiorna": "", "aggiorna installa": "Installare la versione nuova? Il Cockpit si riavvia.", "log": "",
    "sistema": "", "sistema controlla": "", "sistema installa": "Aggiornare il sistema? Non togliere la corrente finché non ha finito.",
    "riavvia": "Riavviare il programma? Torna in pochi secondi.", "riavvia raspberry": "Riavviare il Raspberry?",
    "spegni": "Spegnere il Raspberry? Per riaccenderlo dovrai andare al dispositivo.",
}
ONLY_SSH = ("token", "pin", "wifi collega", "disco prova", "ssd prova", "copie salva", "log segui", "bash")
CLEAN = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[^\n\t\x20-\x7e\u00a0-\uffff]")
LIMIT, PATIENCE = 40_000, 75
busy = asyncio.Lock()


def find(line):
    """Parole da lanciare e domanda da fare. Solleva ValueError se il comando non e' nell'elenco."""
    words = str(line).lower().split()
    if words[:1] == ["becockpit"]:
        words = words[1:]
    text = " ".join(words)
    if text in ("", "aiuto", "help"):
        return [], ""
    if text in ALLOWED:
        return words, ALLOWED[text]
    if re.fullmatch(r"copie ripristina \d{8}-\d{6}b*", text):
        return words, "Rimettere i profili di questa copia?"
    named = re.fullmatch(r"(computer|bluetooth (?:cerca|abbina|dimentica)) ([\w .'-]{1,12})", text)
    if named:  # il nome di un computer: cli.py lo cerca nell'elenco
        return words, ALLOWED[named[1]]
    if text.startswith(ONLY_SSH):
        raise ValueError("Questo si fa solo in ssh")
    raise ValueError("Comando non disponibile qui. Scrivi  aiuto")


async def run(words, port, data):
    if not words:
        return "Comandi: " + ", ".join(ALLOWED) + ", copie ripristina NOME\nCon più computer: computer NOME, bluetooth abbina NOME\nSolo in ssh: " + ", ".join(ONLY_SSH)
    if busy.locked():
        raise ValueError("Un altro comando è in corso: aspetta che finisca")
    async with busy:
        env = {**os.environ, "BECOCKPIT_YES": "1", "BECOCKPIT_PORT": str(port), "BECOCKPIT_DATA": str(data), "PYTHONIOENCODING": "utf-8"}
        process = await asyncio.create_subprocess_exec(sys.executable, "-B", str(Path(__file__).with_name("cli.py")), *words, env=env,
                                                       stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(process.communicate(), PATIENCE)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            if process.returncode is None:
                process.kill()
                await process.wait()
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise ValueError("Ci mette troppo: fermato") from None
    return CLEAN.sub("", out.decode("utf-8", "replace"))[-LIMIT:].strip("\n")
