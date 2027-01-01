# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Aggiornamenti dalle release pubbliche di GitHub: avviso, e sul Raspberry installazione con ritorno automatico.

Alla richiesta a GitHub non si allega nulla della pulsantiera. Non si installa mai senza un tocco dell'utente.
Lanciato come programma (guard) sostituisce la cartella server, prova la versione nuova e, se non parte, rimette la vecchia.
"""
import asyncio
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

REPO = "iz0bec/becockpit"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
PAGE = f"https://github.com/{REPO}/releases/latest"
SERVER = Path(__file__).resolve().parent
MAX_ZIP, MAX_FILES, MAX_SIZE = 20 << 20, 500, 60 << 20
DAY = 24 * 3600


def parse(text):
    """"v1.5" -> (1, 5, 0). None se non e' un numero di versione."""
    match = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?", str(text).strip())
    return tuple(int(n or 0) for n in match.groups()) if match else None


def current():
    return (SERVER / "version.txt").read_text("utf-8").strip()


class Updates:
    def __init__(self, data, changed):
        self.work, self.changed = Path(data).resolve() / "update", changed
        self.found = None     # {"version", "url", "sha256"}
        self.busy = self.message = ""
        self.task = None
        self.ready = False    # cartella nuova pronta: alla chiusura passa la mano a guard
        result = self.work / "result.json"
        if result.exists():
            self.message = json.loads(result.read_text("utf-8")).get("message", "")
            result.unlink()

    def state(self, can):
        return {"current": current(), "latest": self.found["version"] if self.found else "", "can": bool(can and self.found and self.found["url"]),
                "busy": self.busy, "message": self.message, "page": PAGE}

    async def check(self):
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=20)
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "BeCockpit", "Accept": "application/vnd.github+json"}) as web:
            async with web.get(LATEST) as reply:
                if reply.status != 200:
                    raise ConnectionError(f"GitHub risponde {reply.status}")
                text = bytearray()
                async for part in reply.content.iter_chunked(1 << 16):  # arriva a pezzi: serve tutta
                    text += part
                    if len(text) > 1 << 20:
                        raise ConnectionError("risposta troppo lunga")
                self.read(json.loads(text))
        await self.changed()

    def read(self, release):
        version = str(release["tag_name"]).removeprefix("v")
        new, now = parse(version), parse(current())
        if not new or new <= now or release.get("draft") or release.get("prerelease"):
            self.found = None
            return
        self.found = {"version": version, "url": "", "sha256": ""}
        for asset in release.get("assets", []):
            url, digest = str(asset.get("browser_download_url")), str(asset.get("digest"))
            if asset.get("name") == f"BeCockpit-{version}-Raspberry.zip" and url.startswith(DOWNLOADS) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                self.found.update(url=url, sha256=digest[7:])

    async def watch(self, enabled):
        await asyncio.sleep(60)
        while True:
            wait = DAY
            if enabled():
                try:
                    await self.check()
                except Exception as exc:  # senza Internet si riprova piu' tardi, senza disturbare
                    print("Aggiornamenti:", type(exc).__name__)
                    wait = DAY / 4
            await asyncio.sleep(wait)

    async def install(self):
        """Scarica, controlla e prepara. Poi chiude il server: il resto lo fa guard."""
        import aiohttp
        found = dict(self.found)
        self.message, self.busy = "", f"Scarico la versione {found['version']}…"
        await self.changed()
        try:
            data = bytearray()
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=300), headers={"User-Agent": "BeCockpit"}) as web:
                async with web.get(found["url"]) as reply:
                    if reply.status != 200:
                        raise ValueError("scaricamento non riuscito")
                    async for chunk in reply.content.iter_chunked(1 << 16):
                        data += chunk
                        if len(data) > MAX_ZIP:
                            raise ValueError("file troppo grande")
            self.busy = "Controllo e installo…"
            await self.changed()
            await asyncio.get_running_loop().run_in_executor(None, prepare, bytes(data), found, self.work)
        except Exception as exc:
            self.busy, self.message = "", f"Aggiornamento non riuscito: {exc if isinstance(exc, ValueError) else 'controlla Internet e riprova'}. Non è cambiato nulla."
            print("Aggiornamento:", type(exc).__name__, exc)
            await self.changed()
            return
        self.ready = True
        signal.raise_signal(signal.SIGTERM)  # chiusura ordinata; poi hand_over

    def hand_over(self, port, data):
        """Stesso processo per systemd: cambia solo il programma. I file aperti (GPIO compresi) si chiudono."""
        script = self.work / "guard.py"
        shutil.copyfile(__file__, script)
        sys.stdout.flush()
        os.closerange(3, 4096)
        os.execv(sys.executable, [sys.executable, str(script), str(SERVER), str(self.work), str(port), str(data)])


def prepare(data, found, work):
    if hashlib.sha256(data).hexdigest() != found["sha256"]:
        raise ValueError("il file scaricato non è integro")
    new = work / "new"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        if len(items) > MAX_FILES or sum(i.file_size for i in items) > MAX_SIZE:
            raise ValueError("contenuto troppo grande")
        for item in items:
            parts = item.filename.rstrip("/").split("/")
            kind = item.external_attr >> 28  # 0xA = collegamento simbolico
            if parts[0] != "server" or any(p in {"", ".", ".."} for p in parts) or "\\" in item.filename or kind not in {0, 4, 8}:
                raise ValueError("contenuto non previsto")
        archive.extractall(new)
    server = new / "server"
    if not (server / "version.txt").exists() or (server / "version.txt").read_text("utf-8").strip() != found["version"]:
        raise ValueError("versione diversa da quella annunciata")
    # Una prova a vuoto: se manca qualcosa sul Raspberry lo si scopre adesso, con la pulsantiera ancora in funzione.
    trial = subprocess.run([sys.executable, "-B", "-c", "import app"], cwd=server, capture_output=True, timeout=60)
    if trial.returncode:
        raise ValueError("questa versione va installata a mano, come spiega il manuale")


def answers(port):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/", timeout=2) as reply:
            return reply.status == 200
    except OSError:
        return False


def guard(server, work, port, data, patience=60, steady=5):
    server, work, data = Path(server), Path(work), Path(data)
    old, saved, version = work / "old", work / "data", (work / "new/server/version.txt").read_text("utf-8").strip()
    shutil.rmtree(old, ignore_errors=True)
    shutil.rmtree(saved, ignore_errors=True)
    saved.mkdir(mode=0o700)
    for file in data.glob("*.json"):  # profili e impostazioni: una versione nuova potrebbe convertirli
        shutil.copy2(file, saved)
    os.rename(server, old)
    os.rename(work / "new/server", server)
    os.sync()
    command = [sys.executable, str(server / "app.py"), "--port", str(port), "--data", str(data)]
    child = subprocess.Popen(command)
    signal.signal(signal.SIGTERM, lambda *_: child.terminate())
    limit, good = time.monotonic() + patience, 0.0
    while child.poll() is None and time.monotonic() < limit:
        if not answers(port):
            good = 0.0
        elif not good:
            good = time.monotonic()
        elif time.monotonic() - good >= steady:
            print("Aggiornato alla versione", version, flush=True)
            sys.exit(1 if child.wait() else 0)
        time.sleep(0.3)
    if child.poll() == 0:  # chiusa di proposito (per esempio, si spegne il Raspberry): non e' un guasto
        sys.exit(0)
    print("La versione", version, "non parte: torno alla precedente", flush=True)
    child.terminate()
    try:
        child.wait(10)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
    shutil.rmtree(work / "broken", ignore_errors=True)
    os.rename(server, work / "broken")
    os.rename(old, server)
    for file in saved.glob("*.json"):
        shutil.copy2(file, data)
    (work / "result.json").write_text(json.dumps({"message": f"La versione {version} non è partita: è tornata quella di prima."}), "utf-8")
    os.sync()
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    os.execv(sys.executable, command)


if __name__ == "__main__":
    guard(*sys.argv[1:5])
