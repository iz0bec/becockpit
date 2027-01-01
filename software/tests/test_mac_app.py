# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prova l'app per Mac in modalita' --prova: nessun tasto viene premuto. Prima: app/build.sh"""
import asyncio
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "server"))
from device import Device, sign  # noqa: E402
from keymap import parse_shortcut  # noqa: E402

APP = ROOT / "app/build/BeCockpit.app/Contents/MacOS/BeCockpit"
TOKEN = "t" * 48


@unittest.skipUnless(sys.platform == "darwin" and APP.exists(), "app per Mac non compilata")
class MacApp(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.tmp = tempfile.TemporaryDirectory()
        config = Path(self.tmp.name) / "config.json"
        config.write_text(json.dumps({"token": TOKEN, "porta": self.port, "solo_locale": True}))
        shutil.copy2(Path(__file__).with_name("finto_wirecast"), self.tmp.name)
        self.app = subprocess.Popen([APP, "--prova", "--config", config], stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.app.stdout.close)
        self.addCleanup(lambda: self.app.poll() is None and self.app.kill())  # anche se la preparazione fallisce
        for _ in range(100):
            try:
                _, writer = await asyncio.open_connection("127.0.0.1", self.port)
                writer.close()
                break
            except OSError:
                await asyncio.sleep(0.1)
        else:
            self.fail("l'app non risponde")

    async def asyncTearDown(self):
        self.app.terminate()
        self.app.communicate(timeout=5)
        self.tmp.cleanup()

    def device(self, token=TOKEN):
        device = Device(lambda: {"device_host": "127.0.0.1", "device_port": self.port, "device_token": token})
        self.addCleanup(device.close)
        return device

    def test_offline_profiles(self):
        """Configuratore nell'app a Raspberry spento: modifica, copia e nessun invio."""
        state = {"doc": {"active": "base", "profiles": {"base": {"name": "Base", "keys": {}}}}, "settings": {"platform": "mac"},
                 "linked": {}, "app_names": {}, "library": {}, "profile_icons": {}, "obs": {"scenes": [], "muted": {}}}
        script = """edit.profiles.base.name = "Mio"; dirty = true; await saveProfiles(); await sendToRaspberry();
            const file = await api("/api/export?profile=base"); file.profiles.base.name = "Altro";
            await loadProfiles({ file, replace: false });
            return [syncState(), Object.values(sync.local.profiles).map((p) => p.name).join(), (await mac("copies")).length,
                    await mac("read", { name: "../config.json" })].join("|")"""
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "Profili").mkdir()
            (folder / "Profili/stato.json").write_text(json.dumps(state))
            (folder / "config.json").write_text(json.dumps({"token": "x" * 40, "porta": 4210, "solo_locale": True, "raspberry": "127.0.0.1"}))
            (folder / "p.js").write_text(script)
            out = subprocess.run([APP, "--prova", "--config", folder / "config.json", "--pagina", folder / "p.js"],
                                 env={"PORTA_WEB": "9"}, capture_output=True, text=True, timeout=20).stdout
        self.assertIn("off-changed|Mio,Altro|2|", out)
        self.assertNotIn("xxxx", out)

    async def test_keys(self):
        device = self.device()
        await device.send("PING")
        await device.chord(parse_shortcut("cmd+shift+t"))
        await device.chord(parse_shortcut("f5"))
        await device.media(0xCD)
        with self.assertRaisesRegex(ConnectionError, "non disponibile"):
            await device.chord([0x73])  # F24 non esiste sul Mac
        self.app.terminate()
        output = self.app.stdout.read().splitlines()
        self.assertEqual(output, ["tasti [17] modificatori [55, 56]", "tasti [96] modificatori []", "multimediale 16"])

    async def test_programs(self):
        device = self.device()
        self.assertEqual(await device.send("A", query=True), "OK APP -")
        reply = await device.send("A com.apple.finder,it.non.esiste", query=True)
        self.assertRegex(reply, r"^OK APP (-|com\.apple\.finder) com\.apple\.finder$")
        await device.send("O com.apple.finder")
        with self.assertRaisesRegex(ConnectionError, "non trovato"):
            await device.send("O it.non.esiste")
        self.app.terminate()
        self.assertEqual(self.app.stdout.read(), "apri com.apple.finder\n")

    async def test_logic(self):
        """Mackie Control contro un finto Logic (app/build/finto_logic)."""
        fake = await asyncio.create_subprocess_exec(str(APP.parents[3] / "finto_logic"), "BeCockpit prova",
                                                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        self.addCleanup(lambda: fake.returncode is None and fake.kill())

        async def got():
            return (await asyncio.wait_for(fake.stdout.readline(), 5)).decode().strip()

        def give(*lines):
            fake.stdin.write("".join(line + "\n" for line in lines).encode())

        self.assertEqual(await got(), "PRONTO")
        give("F0 00 00 66 14 00 F7")
        while (line := await got()).startswith("F0 00 00 66 14 01"):  # si presenta, anche da sola all'avvio
            break
        self.assertTrue(line.startswith("F0 00 00 66 14 01"), line)
        text = "Voce   Basso  ".ljust(56).encode().hex(" ")
        give(f"F0 00 00 66 14 12 00 {text} F7", "E0 00 60", "90 10 7F 90 5E 7F", "90 10 00", "B0 30 16",
             "B0 49 31", "B0 48 72")
        device, state = self.device(), {}
        for _ in range(50):
            reply = (await device.send(f"L {state.get('rev', -1)}", query=True)).removeprefix("OK LOGIC").strip()
            state = json.loads(reply) if reply else state
            if state.get("t", "").startswith("12."):
                break
            await asyncio.sleep(0.05)
        self.assertEqual((state["on"], state["f"][0], state["leds"], state["r"][0]), (True, 0x60 << 7, [0x5E], 0x16))
        self.assertEqual((state["l1"][:7], state["l1"][7:14]), ("Voce   ", "Basso  "))
        self.assertEqual(await device.send(f"L {state['rev']}", query=True), "OK LOGIC")  # niente di nuovo
        for command in ("T 0 1", "F 0 8192", "T 0 0", "N 94", "V 2 -3", "J 1"):
            await device.send("M " + command)
        lines = []
        while len(lines) < 7:
            line = await got()
            if not line.startswith("F0"):
                lines.append(line)
        self.assertEqual(sorted(lines), sorted(["90 68 7F", "E0 00 40", "90 68 00", "90 5E 7F", "B0 12 43", "B0 3C 01", "90 5E 00"]))
        for wrong in ("F 9 0", "F 0 99999", "N 200", "V 0 0", "X", "F 1"):
            with self.assertRaisesRegex(ConnectionError, "non valido"):
                await device.send("M " + wrong)
        fake.kill()
        await fake.wait()

    async def test_wirecast(self):
        """Finto Wirecast al posto di osascript: quello vero in prova non viene mai chiamato."""
        device = self.device()

        async def state(check):
            for _ in range(80):
                text = (await device.send("Y -1", query=True)).removeprefix("OK WIRECAST")
                found = json.loads(text)
                if found["on"] and check(found["s"]):
                    return found["s"]
                await asyncio.sleep(0.05)
            self.fail(text)
        first = await state(lambda s: s["layers"])
        self.assertEqual([layer["name"] for layer in first["layers"]], ["Titoli", "Principale"])
        self.assertEqual(first["layers"][1]["shots"][2], [13, "Ospite è qui"])
        await device.send("Z shot 2 13")
        await state(lambda s: (s["layers"][1]["live"], s["layers"][1]["pre"]) == (12, 13))
        await device.send("Z go")
        await state(lambda s: s["layers"][1]["live"] == 13)
        for wrong in ("Z shot 2 x", "Z speed ciao", "Z quit", "Z rec 2"):
            with self.assertRaisesRegex(ConnectionError, "non valido"):
                await device.send(wrong)

    async def test_bluetooth_channel(self):
        """Lo stesso formato del Bluetooth, senza radio: Python da una parte, l'app vera dall'altra."""
        try:
            from bt import Channel
        except ImportError:
            self.skipTest("manca cryptography")
        config = Path(self.tmp.name) / "config.json"

        async def talk(token, lines):
            app = await asyncio.create_subprocess_exec(APP, "--prova", "--canale", "--config", config,
                                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            channel, out = Channel(token), []

            async def line():
                while data := await asyncio.wait_for(app.stdout.read(7), 5):  # pezzi piccoli, come via radio
                    got, reply = channel.feed(data)
                    app.stdin.write(reply)
                    if got:
                        return got[0]
                return None
            nonce = (await line()).split()[1]
            for seq, command in lines:
                app.stdin.write(channel.seal(f"{seq} {command} {sign(token, nonce, seq, command)}"))
                out.append(await line())
            app.stdin.close()
            await app.wait()
            return out
        self.assertEqual(await talk(TOKEN, [(1, "PING"), (2, "Z quit"), (2, "PING")]),
                         ["OK", "ERR Wirecast non disponibile", "ERR sequenza"])
        self.assertEqual(await talk("y" * 40, [(1, "PING")]), [None])  # token sbagliato: chiude senza rispondere

    async def test_volume(self):
        device = self.device()
        self.assertRegex(await device.send("N", query=True), r"^OK NET( \d+\.\d+\.\d+\.\d+)*$")
        self.assertEqual(await device.send("S", query=True), "OK")  # impostazioni Bluetooth: in prova non le apre
        self.assertEqual(await device.send("U 45", query=True), "OK VOL 45 0")  # in prova non cambia nulla
        self.assertRegex(await device.send("U", query=True), r"^(OK VOL \d{1,3} [01]|ERR .*)$")
        self.assertTrue((await device.send("U 101", query=True)).startswith("ERR"))

    async def test_front(self):
        self.assertRegex(await self.device().send("W", query=True), r"^OK FRONT (-|[A-Za-z0-9.-]+ .{1,30})$")

    async def test_blender(self):
        device, path = self.device(), Path(self.tmp.name) / "blender.sock"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaisesRegex(ConnectionError, "non collegato"):
            await device.send("X do play")
        reader, writer = await asyncio.open_unix_connection(str(path))
        writer.write('{"mode":"OBJECT","name":"Cubo è"}\nnon json\n'.encode())
        for _ in range(50):
            state = json.loads((await device.send("B -1", query=True)).removeprefix("OK BLENDER"))
            if state["on"]:
                break
            await asyncio.sleep(0.05)
        self.assertEqual(state["s"], {"mode": "OBJECT", "name": "Cubo è"})
        self.assertEqual(await device.send(f"B {state['rev']}", query=True), "OK BLENDER")
        await device.send("X move loc_x 1 -3")
        self.assertEqual(await asyncio.wait_for(reader.readline(), 3), b"move loc_x 1 -3\n")
        with self.assertRaisesRegex(ConnectionError, "non valido"):
            await device.send("X import os;")
        writer.close()
        for _ in range(50):
            if not json.loads((await device.send("B -1", query=True)).removeprefix("OK BLENDER"))["on"]:
                return
            await asyncio.sleep(0.05)
        self.fail("Blender chiuso ma ancora collegato")

    async def test_wrong_token(self):
        with self.assertRaisesRegex(ConnectionError, "ERR firma"):
            await self.device("x" * 48).chord([0x04])

    async def test_replay_and_garbage(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        nonce = (await reader.readline()).decode().split()[1]
        line = f"1 PING {sign(TOKEN, nonce, 1, 'PING')}\n".encode()
        for data, expected in ((line, b"OK\n"), (line, b"ERR sequenza\n"), (b"ciao\n", b"ERR formato\n"),
                               (b"2 K 04 00\n", b"ERR firma\n")):
            writer.write(data)
            self.assertEqual(await reader.readline(), expected)
        writer.write(b"x" * 3000)
        try:  # riga troppo lunga: collegamento chiuso
            self.assertEqual(await asyncio.wait_for(reader.read(), 5), b"")
        except ConnectionResetError:
            pass
        writer.close()


if __name__ == "__main__":
    unittest.main()
