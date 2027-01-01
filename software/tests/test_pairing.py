# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Abbinamento Bluetooth con un Mac, con un finto bluetoothctl: dalla pagina e dal terminale della pagina."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import abbina
import app as deck_app
import terminal

MAC = "AA:BB:CC:DD:EE:01"
FAKE = """#!%s -u
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
bond, log = os.path.join(here, "bond"), open(os.path.join(here, "log"), "a")
if sys.argv[1] == "info":
    print("Bonded: " + ("yes" if os.path.exists(bond) else "no")); sys.exit()
if sys.argv[1] == "remove":
    os.path.exists(bond) and os.remove(bond); sys.exit()
print("Agent registered")
for line in sys.stdin:
    line = line.strip(); print(line, file=log, flush=True)
    if line == "scan bredr" and not os.path.exists(os.path.join(here, "hidden")): print("[NEW] Device %s Mac")
    if line.startswith("pair "): print("\\x1b[0;94m[agent]\\x1b[0m Confirm passkey 042817 (yes/no):")
    if line == "yes": open(bond, "w").close(); print("Pairing successful")
    if line == "no": print("Failed to pair: org.bluez.Error.AuthenticationRejected")
    if line.startswith("trust "): print("trust succeeded")
    if line == "quit": break
""" % (sys.executable, MAC)


@unittest.skipIf(os.name == "nt", "serve un terminale Unix")
class Pairing(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        (self.bin / "bluetoothctl").write_text(FAKE)
        (self.bin / "bluetoothctl").chmod(0o755)
        patch = mock.patch.dict(os.environ, {"PATH": f"{self.bin}:{os.environ['PATH']}"})
        patch.start()
        self.addCleanup(patch.stop)
        application = deck_app.make_app(Path(tmp.name) / "data")
        self.deck, self.sent, self.reply = application["deck"], [], f"OK BT {MAC}"
        self.deck.store.config.update(updates=False, device_host="127.0.0.1", device_port=9)
        self.deck.pairing = abbina.Pairing(self.deck.broadcast)
        self.deck.device.radio, self.deck.device.ble = SimpleNamespace(address=None), None

        async def send(command, query=False):
            self.sent.append(command)
            if self.reply is None:
                raise ConnectionError("Mac spento")
            return self.reply if command == "V" else "OK"
        self.deck.device.device = lambda cid: SimpleNamespace(send=send)
        deck_app.background, self.real = None, deck_app.background
        application.cleanup_ctx.clear()  # niente radio ne' rete: qui si prova solo l'abbinamento
        self.client = TestClient(TestServer(application))
        await self.client.start_server()

    async def asyncTearDown(self):
        deck_app.background = self.real
        self.deck.pairing.cancel()
        if self.deck.pairing.task:
            await self.deck.pairing.task
        await self.client.close()

    async def ask(self, **body):
        r = await self.client.post("/api/bluetooth", json=body)
        return r.status, await r.json()

    async def until(self, *steps):
        for _ in range(200):
            state = (await (await self.client.get("/api/state")).json())["bluetooth"]
            if state.get("step") in steps:
                return state
            await asyncio.sleep(0.05)
        self.fail(f"passo mai arrivato: {state}")

    def log(self):
        return (self.bin / "log").read_text().split("\n")

    async def test_same_number(self):
        self.assertFalse((await self.ask(action="status"))[1]["bonds"]["mac"])
        self.assertEqual((await self.ask(action="pair", id="mac"))[0], 200)
        self.assertEqual(self.sent, ["V", "S"])  # indirizzo, poi le impostazioni Bluetooth aperte sul Mac
        self.assertEqual((await self.ask(action="pair", id="mac"))[0], 400)  # uno alla volta
        self.assertEqual((await self.until("ask"))["code"], "042817")
        self.assertNotIn("yes", self.log())  # senza la conferma non si accetta niente
        self.assertEqual((await self.ask(action="answer", yes=True))[0], 200)
        self.assertEqual((await self.until("done", "failed"))["step"], "done")
        self.assertIn("trust " + MAC, self.log())
        self.assertIn("pairable off", self.log())
        self.assertTrue((await self.ask(action="status"))[1]["bonds"]["mac"])
        self.assertEqual(self.deck.store.config["bt_address"], MAC)
        self.assertIn("già abbinato", (await self.ask(action="pair", id="mac"))[1]["error"])
        await self.ask(action="close")
        self.assertEqual((await self.ask(action="status"))[1]["state"], {})

    async def test_not_paired(self):
        """Numero diverso, risposta che non arriva, annullamento, Mac che non si vede o spento: mai un abbinamento."""
        await self.ask(action="pair", id="mac")
        await self.until("ask")
        for wrong in ("true", 1, None):
            self.deck.pairing.answered.clear()
            await self.ask(action="answer", yes=wrong)
            self.assertFalse(self.deck.pairing.yes)
        self.assertIn("Annullato", (await self.until("failed"))["text"])
        self.assertEqual((await self.ask(action="answer", yes=True))[0], 400)
        with mock.patch.object(abbina.Pairing, "ANSWER", 0.5):
            await self.ask(action="pair", id="mac")
            await self.until("ask")
            await self.until("failed")
        (self.bin / "hidden").touch()
        await self.ask(action="pair", id="mac")
        await self.ask(action="cancel")
        self.assertIn("Annullato", (await self.until("failed"))["text"])
        self.assertNotIn("yes", self.log())
        self.assertFalse((self.bin / "bond").exists())
        self.reply = None
        self.deck.store.config["bt_address"] = ""
        for item in self.deck.store.config.get("computers") or []:
            item.pop("bt_address", None)
        self.assertIn("non risponde", (await self.ask(action="pair", id="mac"))[1]["error"])
        for body in ({"action": "pair", "id": "boh"}, {"action": "pair"}, {"action": "boh", "id": "mac"}, {}):
            self.assertEqual((await self.ask(**body))[0], 400, body)
        self.deck.pairing, kept = None, self.deck.pairing
        self.assertIn("solo sul Raspberry", (await self.ask(action="status"))[1]["error"])  # container
        self.deck.pairing = kept

    async def test_terminal(self):
        async def line(text, **extra):
            r = await self.client.post("/api/terminal", json={"line": text, **extra})
            return await r.json()
        text = (await line("bluetooth abbina mac"))["text"]
        self.assertIn("042817", text)
        self.assertIn("bluetooth conferma", text)
        self.assertIn("042817", (await line("bluetooth"))["text"])
        self.assertIn("Fatto", (await line("bluetooth conferma"))["text"])
        self.assertIn("abbinato", (await line("bluetooth"))["text"])
        self.assertIn("già abbinato", (await line("bluetooth abbina"))["text"])
        self.assertIn("ask", await line("bluetooth dimentica"))
        self.assertTrue((self.bin / "bond").exists())
        self.assertIn("Fatto", (await line("bluetooth dimentica", yes=True))["text"])
        self.assertFalse((self.bin / "bond").exists())
        self.assertIn("si vede", (await line("bluetooth cerca"))["text"])
        self.assertIn("in uso", (await line("computer"))["text"])
        self.assertIn("Nessun computer", (await line("computer boh"))["text"])
        for bad in ("bluetooth abbina mac;ls", "computer $(id)", "bluetooth conferma mac", "computer " + "a" * 40):
            self.assertRaises(ValueError, terminal.find, bad)


if __name__ == "__main__":
    unittest.main()
