# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Aggiornamenti: con un GitHub finto e cartelle provvisorie, mai in rete."""
import asyncio
import hashlib
import io
import json
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "server"))
from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

import app as deck_app  # noqa: E402
import container  # noqa: E402
import updates  # noqa: E402

GOOD = '''import argparse, http.server, pathlib
p = argparse.ArgumentParser(); p.add_argument("--port", type=int); p.add_argument("--data"); a = p.parse_args()
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(pathlib.Path(__file__).with_name("version.txt").read_bytes())
    def log_message(self, *a): pass
if __name__ == "__main__": http.server.HTTPServer(("127.0.0.1", a.port), H).serve_forever()
'''
BAD = '''import sys, pathlib
if __name__ == "__main__":
    pathlib.Path(sys.argv[4], "profiles.json").write_text("rovinato")
    sys.exit(3)
'''


def pack(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return data.getvalue()


class Package(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name) / "update"

    def prepare(self, data, version="9.9", sha=None):
        updates.prepare(data, {"version": version, "sha256": sha or hashlib.sha256(data).hexdigest()}, self.work)

    def test_numbers(self):
        self.assertEqual(updates.parse("v1.10"), (1, 10, 0))
        self.assertGreater(updates.parse("1.10"), updates.parse("v1.9.3"))
        for bad in ("", "1", "1.5-beta", "v1.5; ls", None):
            self.assertIsNone(updates.parse(bad))
        app = re.search(r"ShortVersionString</key><string>([\d.]+)", (ROOT / "app/build.sh").read_text("utf-8"))[1]
        self.assertEqual(updates.current(), app)  # server e app escono insieme

    def test_prepare(self):
        self.prepare(pack({"server/app.py": "", "server/version.txt": "9.9\n"}))
        self.assertTrue((self.work / "new/server/app.py").exists())
        for files in ({"server/../x": ""}, {"/etc/x": ""}, {"altro/app.py": ""}, {"server/app.py": ""}, {"server/app.py": "", "server/version.txt": "9.8"},
                      {"server/app.py": "import modulo_che_non_esiste", "server/version.txt": "9.9"}):
            with self.assertRaises(ValueError, msg=files):
                self.prepare(pack(files))
        with self.assertRaises(ValueError):
            self.prepare(pack({"server/app.py": "", "server/version.txt": "9.9"}), sha="0" * 64)
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            link = zipfile.ZipInfo("server/app.py")
            link.external_attr = 0o120777 << 16
            archive.writestr(link, "/etc/passwd")
        with self.assertRaises(ValueError):
            self.prepare(data.getvalue())

    def test_container(self):
        image, data = Path(self.tmp.name) / "image", Path(self.tmp.name) / "data"
        image.mkdir()
        (image / "app.py").write_text("")
        (image / "version.txt").write_text("1.5")
        server = container.ready(image, data)
        (server / "version.txt").write_text("1.6")  # aggiornata con il pulsante: resta
        self.assertEqual(container.version(container.ready(image, data)), (1, 6, 0))
        (image / "version.txt").write_text("1.7")   # immagine ricostruita: vince
        self.assertEqual(container.version(container.ready(image, data)), (1, 7, 0))
        shutil.rmtree(server)
        self.assertEqual(container.version(container.ready(image, data)), (1, 7, 0))


class Guard(unittest.TestCase):
    def run_guard(self, new, version):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for folder, text, number in ((root / "server", GOOD, "1.0"), (root / "data/update/new/server", new, version)):
            folder.mkdir(parents=True)
            (folder / "app.py").write_text(text)
            (folder / "version.txt").write_text(number)
        (root / "data/profiles.json").write_text("miei")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        run = subprocess.Popen([sys.executable, updates.__file__, str(root / "server"), str(root / "data/update"), str(port), str(root / "data")],
                               stdout=subprocess.PIPE, text=True)
        self.addCleanup(run.stdout.close)
        line = run.stdout.readline()
        limit = time.monotonic() + 10
        while not updates.answers(port) and time.monotonic() < limit:
            time.sleep(0.1)
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as reply:
            serving = reply.read().decode()
        run.send_signal(signal.SIGTERM)
        run.wait(10)
        self.assertFalse(updates.answers(port))  # fermando il servizio si ferma davvero
        return root, line, serving

    def test_good(self):
        root, line, serving = self.run_guard(GOOD, "2.0")
        self.assertIn("Aggiornato", line)
        self.assertEqual((serving, (root / "data/profiles.json").read_text()), ("2.0", "miei"))

    def test_rollback(self):
        root, line, serving = self.run_guard(BAD, "2.0")
        self.assertIn("torno alla precedente", line)
        self.assertEqual((serving, (root / "data/profiles.json").read_text()), ("1.0", "miei"))
        self.assertIn("2.0", json.loads((root / "data/update/result.json").read_text())["message"])


class Api(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.release = {"tag_name": "v9.9", "assets": []}
        self.zip = pack({"server/app.py": "", "server/version.txt": "9.9"})
        github = web.Application()
        github.add_routes([web.get("/latest", self.latest), web.get("/get/x.zip", lambda r: web.Response(body=self.zip))])
        self.github = TestServer(github)
        await self.github.start_server()
        for name, value in (("LATEST", str(self.github.make_url("/latest"))), ("DOWNLOADS", str(self.github.make_url("/get/")))):
            self.addCleanup(setattr, updates, name, getattr(updates, name))
            setattr(updates, name, value)
        self.addCleanup(setattr, deck_app, "can_update", deck_app.can_update)
        self.addCleanup(setattr, updates.signal, "raise_signal", signal.raise_signal)
        self.stopped = []
        updates.signal.raise_signal = self.stopped.append
        app = deck_app.make_app(self.tmp.name)
        self.deck = app["deck"]
        self.deck.store.config.update(device_host="127.0.0.1", device_port=9, link="net")  # nessuna ricerca in rete
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.app = app

    async def asyncTearDown(self):
        await self.client.close()
        await self.github.close()
        self.tmp.cleanup()

    async def latest(self, request):
        """Come GitHub vero: la risposta arriva a pezzi."""
        text = json.dumps(self.release).encode()
        reply = web.StreamResponse()
        await reply.prepare(request)
        for part in (text[:20], text[20:]):
            await reply.write(part)
            await asyncio.sleep(0.05)
        return reply

    def offer(self, **change):
        self.release["assets"] = [{"name": "BeCockpit-9.9-Raspberry.zip", "browser_download_url": str(self.github.make_url("/get/x.zip")),
                                   "digest": "sha256:" + hashlib.sha256(self.zip).hexdigest(), **change}]

    async def ask(self, **body):
        reply = await self.client.post("/api/update", json=body)
        return reply.status

    async def test_notice(self):
        """Senza file adatto, o fuori dal Raspberry e da Docker, c'e' solo l'avviso."""
        self.assertEqual(await self.ask(action="check"), 200)
        self.assertEqual((self.deck.state()["update"]["latest"], self.deck.state()["update"]["can"]), ("9.9", False))
        deck_app.can_update = lambda: True
        for change in ({"digest": None}, {"browser_download_url": "https://example.com/x.zip"}, {"name": "altro.zip"}):
            self.offer(**change)
            await self.ask(action="check")
            self.assertFalse(self.deck.state()["update"]["can"], change)
        self.assertEqual(await self.ask(action="install", version="9.9"), 400)
        self.offer()
        await self.ask(action="check")
        self.assertTrue(self.deck.state()["update"]["can"])
        deck_app.can_update = lambda: False
        self.assertEqual(await self.ask(action="install", version="9.9"), 400)
        self.release["tag_name"] = "v" + updates.current()
        await self.ask(action="check")
        self.assertEqual(self.deck.state()["update"]["latest"], "")

    async def test_install(self):
        deck_app.can_update = lambda: True
        self.offer()
        await self.ask(action="check")
        for body in ({"action": "install", "version": "9.8"}, {"action": "install"}, {"action": "altro"}):
            self.assertEqual(await self.ask(**body), 400)
        self.deck.obs.state["streaming"] = True  # mai durante una diretta
        self.assertEqual(await self.ask(action="install", version="9.9"), 400)
        self.deck.obs.state["streaming"] = False
        real, self.zip = self.zip, b"rovinato"
        self.assertEqual(await self.ask(action="install", version="9.9"), 200)
        await self.deck.updates.task
        self.assertIn("Non è cambiato nulla", self.deck.state()["update"]["message"])
        self.assertEqual((self.deck.updates.ready, self.stopped), (False, []))
        self.zip = real
        self.assertEqual(await self.ask(action="install", version="9.9"), 200)
        self.assertEqual(await self.ask(action="install", version="9.9"), 400)  # gia' in corso
        await self.deck.updates.task
        self.assertEqual((self.deck.updates.ready, self.stopped), (True, [signal.SIGTERM]))

    async def test_authorized(self):
        self.addCleanup(setattr, deck_app, "authorized", deck_app.authorized)
        deck_app.authorized = lambda *a: False
        self.assertEqual(await self.ask(action="check"), 401)


if __name__ == "__main__":
    unittest.main()
