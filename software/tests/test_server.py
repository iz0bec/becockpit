# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""python3 -m unittest discover -s software/tests"""
import asyncio
import hmac
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))
from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

import app as deck_app  # noqa: E402
from device import sign  # noqa: E402
from keymap import parse_shortcut, text_to_chords  # noqa: E402
from store import Store, common_profile, default_profiles, validate  # noqa: E402


class Keys(unittest.TestCase):
    def test_shortcuts(self):
        self.assertEqual(parse_shortcut("cmd+shift+t"), [0xE3, 0xE1, 0x17])
        self.assertEqual(parse_shortcut("ctrl+-", "it"), [0xE0, 0x38])
        self.assertEqual(parse_shortcut("ctrl+-", "us"), [0xE0, 0x2D])
        self.assertEqual(text_to_chords("@", "it"), [[0xE6, 0x33]])
        with self.assertRaises(ValueError):
            parse_shortcut("ctrl++")

    def test_library_and_defaults(self):
        lib = json.loads((Path(deck_app.__file__).parent / "library.json").read_text("utf-8"))
        for items in lib.values():
            for item in items:
                for platform in (p for p in ("mac", "win") if p in item):
                    parse_shortcut(item[platform], "it")
                    parse_shortcut(item[platform], "us")
        from store import TEMPLATES
        icons = (Path(deck_app.__file__).parent / "web" / "icons.js").read_text("utf-8")
        for template in TEMPLATES.values():
            for item in template["keys"] + [i for p in template.get("pages", []) for i in [*p["keys"], *p.get("hard", {}).values()]]:
                self.assertIn(f'"{item["icon"][4:]}":', icons)
                for platform in (p for p in ("mac", "win") if p in item):
                    for layout in (("it", "us") if "type" not in item else ()):
                        parse_shortcut(item[platform], layout)
        for platform in ("mac", "win"):
            for layout in ("it", "us"):
                validate(default_profiles(platform), layout)
        self.assertIn("logic", default_profiles("mac")["profiles"])
        self.assertNotIn("logic", default_profiles("win")["profiles"])


class Server(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.received, self.front, self.running, self.logic = [], None, "", None

        async def fake_s3(reader, writer):
            writer.write(b"HELLO abc\n")
            while line := (await reader.readline()).decode().strip():
                seq, rest = line.split(" ", 1)
                command, mac = rest.rsplit(" ", 1)
                ok = mac == sign(self.deck.store.config["device_token"], "abc", int(seq), command)
                if ok and command[0] == "A":  # self.front = None: si comporta come la S3
                    reply = f"OK APP {self.front} {self.running}" if self.front else "ERR comando"
                    writer.write(reply.encode() + b"\n")
                    continue
                if ok and command[0] == "L":
                    text = json.dumps(self.logic) if self.logic and command != "L 7" else ""
                    writer.write(f"OK LOGIC {text}\n".encode())
                    continue
                if ok and command != "PING":
                    if not re.fullmatch(r"[LBY] -?\d+", command):  # letture periodiche dello stato: arrivano quando capita
                        self.received.append(command)
                writer.write(b"OK\n" if ok else b"ERR firma\n")
            writer.close()

        self.s3 = await asyncio.start_server(fake_s3, "127.0.0.1", 0)
        self.tmp = tempfile.TemporaryDirectory()
        application = deck_app.make_app(self.tmp.name)
        self.deck = application["deck"]
        self.deck.store.config.update(device_host="127.0.0.1", device_port=self.s3.sockets[0].getsockname()[1])
        self.client = TestClient(TestServer(application))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.s3.close()
        self.tmp.cleanup()

    async def test_press_reaches_device(self):
        res = await self.client.post("/api/press", json={"slot": "0"})
        self.assertEqual((await res.json())["error"], "")
        await self.client.post("/api/press", json={"slot": "5"})
        self.assertEqual(self.received, ["K E3,06", "C 00CD"])

    async def test_profile_program(self):
        ps, obs = "com.adobe.Photoshop", "com.obsproject.obs-studio"
        deck, doc = self.deck, self.deck.store.doc
        deck.store.set_profiles({**doc, "active": "photoshop"})
        # Con la S3 il programma attivo non e' noto: i tasti partono come sempre.
        await self.client.post("/api/press", json={"slot": "0"})
        self.assertEqual((len(self.received), deck.apps["status"]), (1, "none"))
        # Photoshop chiuso, OBS davanti: niente scorciatoia, compare la domanda.
        self.front, self.running, deck.no_apps = obs, obs, None
        await self.client.post("/api/press", json={"slot": "0"})
        state = await (await self.client.get("/api/state")).json()
        self.assertEqual((len(self.received), state["ask"], state["apps"]["front"]), (1, True, obs))
        self.assertEqual(state["doc"]["active"], "photoshop")  # mai cambio automatico
        # I tasti fisici generici e i multimediali restano attivi.
        await self.client.post("/api/press", json={"slot": "k1"})
        await self.client.post("/api/press", json={"slot": "enc_push"})
        self.assertEqual(self.received[1:], ["K E3,06", "C 00E2"])
        await self.client.post("/api/app", json={"open": False})
        self.assertEqual((len(self.received), deck.ask), (3, False))
        await self.client.post("/api/app", json={"open": True})
        self.assertEqual(self.received[3:], ["O " + ps])
        # Photoshop davanti: la scorciatoia parte.
        self.front, self.running = ps, f"{obs},{ps}"
        await self.client.post("/api/press", json={"slot": "0"})
        self.assertEqual((len(self.received), deck.ask), (5, False))

    async def test_obs(self):
        scenes, preview, sent, sockets = ["Uno", "Due: bis"], [None], [], []

        async def fake_obs(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            sockets.append(ws)
            await ws.send_json({"op": 0, "d": {}})
            await ws.receive_json()
            await ws.send_json({"op": 2, "d": {}})
            async for msg in ws:
                d = msg.json()["d"]
                kind, ok = d["requestType"], d["requestType"] != "ToggleInputMute"
                if not kind.startswith("Get"):
                    sent.append((kind, d["requestData"]))
                out = {"currentProgramSceneName": scenes[0], "currentPreviewSceneName": preview[0],
                       "scenes": [{"sceneName": s} for s in scenes[::-1]]}
                if kind == "GetInputList":
                    out = {"inputs": [{"inputName": "Mic"}, {"inputName": "Video"}]}
                if kind == "GetInputVolume":
                    out = {"inputVolumeDb": -6.0}
                if kind == "GetSourceScreenshot":
                    out = {"imageData": "data:image/jpg;base64,AA=="}
                if kind == "GetInputMute":  # "Video" non ha audio: OBS risponde con un errore
                    ok, out = d["requestData"]["inputName"] == "Mic", {"inputMuted": True}
                await ws.send_json({"op": 7, "d": {"requestType": kind, "requestId": d["requestId"], "requestStatus": {"result": ok, "comment": "manca"},
                                                   "responseData": out if kind.startswith("Get") else {}}})
            return ws

        async def until(check):
            for _ in range(100):
                if check():
                    return
                await asyncio.sleep(0.05)
            self.fail("tempo scaduto")

        async def press(slot):
            await self.client.post("/api/press", json={"slot": slot})

        application = web.Application()
        application.add_routes([web.get("/", fake_obs)])
        obs = TestServer(application)
        await obs.start_server()
        self.addAsyncCleanup(obs.close)
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "obs"})
        await press("1")  # OBS spento: errore subito, nessuna domanda
        self.assertEqual((deck.error, deck.confirm), ("OBS non collegato", ""))
        deck.store.config.update(obs_host="127.0.0.1", obs_port=obs.port)
        await until(lambda: deck.obs.state["scenes"])

        def labels():
            pages, sheets = deck.view()
            return [{s: k["label"] for s, k in sheet.items() if k["value"].startswith(("scene:", "transition"))} for sheet in sheets]

        self.assertEqual(labels(), [{"3": "Uno", "4": "Due: bis"}])
        await until(lambda: [p["name"] for p in deck.view()[0]] == ["Scene", "Diretta", "Mixer"])
        await press("4")
        await press("1")  # la diretta chiede conferma
        self.assertEqual(deck.confirm, "StartStream")
        await self.client.post("/api/stream", json={"yes": False})
        await press("1")
        await self.client.post("/api/stream", json={"yes": True})
        await self.client.post("/api/stream", json={"yes": True})  # secondo Si': nessun effetto
        await press("2")
        await until(lambda: len(sent) == 3 and deck.error)
        self.assertEqual(sent, [("SetCurrentProgramScene", {"sceneName": "Due: bis"}), ("StartStream", {}),
                                ("ToggleInputMute", {"inputName": "Mic/Aux"})])
        self.assertEqual(deck.error, "OBS: manca")
        # Microfono muto all'avvio, poi riattivato da OBS; anteprima solo in modalita' Studio.
        self.assertEqual((deck.obs.state["muted"], deck.obs.state["preview"]), ({"Mic": True}, ""))
        preview[0] = "Uno"
        for event, data in (("InputMuteStateChanged", {"inputName": "Mic", "inputMuted": False}),
                            ("StudioModeStateChanged", {"studioModeEnabled": True})):
            await sockets[-1].send_json({"op": 5, "d": {"eventType": event, "eventData": data}})
        await until(lambda: deck.obs.state["preview"] == "Uno")
        self.assertEqual(deck.obs.state["muted"], {"Mic": False})
        await sockets[-1].send_json({"op": 5, "d": {"eventType": "CurrentPreviewSceneChanged", "eventData": {"sceneName": "Due: bis"}}})
        await until(lambda: deck.obs.state["preview"] == "Due: bis")
        # Modalita' Studio: il tocco va in anteprima, "Manda in onda" e' accanto a ☰.
        self.assertEqual(labels(), [{"3": "Uno", "4": "Due: bis", "14": "Manda in onda"}])
        await press("3")
        await press("14")
        await until(lambda: len(sent) == 5)
        self.assertEqual(sent[3:], [("SetCurrentPreviewScene", {"sceneName": "Uno"}), ("TriggerStudioModeTransition", {})])
        ws = await self.client.ws_connect("/ws")
        while "thumb" not in (message := await ws.receive_json(timeout=5)):
            pass
        self.assertEqual(message["image"], "data:image/jpg;base64,AA==")
        await ws.close()
        # Mixer: slider dal display, rotary sullo slider scelto, dissolvenza a mano.
        await self.client.post("/api/page", json={"page": 2})
        self.assertEqual(deck.page, 2)
        self.assertEqual(deck.obs.state["volumes"], {"Mic": -6.0})
        ws = await self.client.ws_connect("/ws")
        for message in ({"level": "Mic", "db": -10}, {"level": "Mic", "db": 20}, {"level": "Mic", "db": -80}, {"knob": "Mic"}):
            await ws.send_json(message)
        await ws.send_str("non json")
        await until(lambda: deck.knob == "Mic" and len(sent) == 8)
        for slot in ("enc_right", "enc_left", "enc_push"):
            await press(slot)
        await ws.send_json({"tbar": 0.5, "release": False})
        await ws.send_json({"knob": "tbar"})
        await until(lambda: deck.knob == "tbar")
        await press("enc_right")
        await ws.send_json({"tbar": 1, "release": True})
        await until(lambda: len(sent) == 14)
        self.assertEqual([d.get("inputVolumeDb") for k, d in sent[5:10]], [-10.0, 0.0, -100.0, -59.0, -100.0])
        self.assertEqual([(k, d.get("position"), d.get("release")) for k, d in sent[10:]],
                         [("ToggleInputMute", None, None), ("SetTBarPosition", 0.5, False),
                          ("SetTBarPosition", 0.55, True), ("SetTBarPosition", 1.0, True)])
        await until(lambda: deck.tbar == 0)
        await ws.close()
        await until(lambda: deck.knob is None)  # display chiuso: il rotary torna normale
        # Tante scene: la prima pagina si sfoglia, "Manda in onda" resta sempre allo stesso posto.
        await self.client.post("/api/page", json={"page": 0})
        scenes[:] = [f"S{i}" for i in range(30)]
        await sockets[-1].send_json({"op": 5, "d": {"eventType": "SceneListChanged", "eventData": {}}})
        await until(lambda: len(labels()) == 3)
        self.assertEqual([len(x) for x in labels()], [12, 15, 6])
        self.assertTrue(all(x["14"] == "Manda in onda" for x in labels()))
        await self.client.post("/api/page", json={"page": 0, "sheet": 1})
        count = len(sent)
        await self.client.post("/api/press", json={"slot": "0", "at": ["obs", 0, 0]})  # schermata gia' cambiata: ignorato
        await self.client.post("/api/press", json={"slot": "0", "at": ["obs", 0, 1]})
        await until(lambda: len(sent) > count)
        self.assertEqual(sent[count:], [("SetCurrentPreviewScene", {"sceneName": "S11"})])
        preview[0], scenes[:] = None, ["Tre"]
        await sockets[-1].send_json({"op": 5, "d": {"eventType": "SceneNameChanged", "eventData": {}}})
        await until(lambda: labels() == [{"3": "Tre"}])
        self.assertEqual(deck.sheet, 0)

    async def test_pages(self):
        from store import Store
        # Un archivio di prima delle pagine le riceve, senza toccare i tasti e con una copia di sicurezza.
        old = default_profiles("mac")
        for profile in old["profiles"].values():
            for field in ("page", "page_icon", "pages"):
                profile.pop(field, None)
        old["profiles"]["photoshop"]["keys"]["0"]["label"] = "Mio"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profiles.json"
            path.write_text(json.dumps(old))
            doc = Store(folder).doc
            self.assertEqual(doc["profiles"]["photoshop"]["keys"], old["profiles"]["photoshop"]["keys"])
            self.assertEqual([p["name"] for p in doc["profiles"]["photoshop"]["pages"]], ["Pennello", "Livelli", "Selezioni"])
            self.assertEqual(json.loads((Path(folder) / "profiles.prima-delle-pagine.json").read_text()), old)
            validate(doc, "it")
        # Il rotary segue la pagina; dove la pagina non dice nulla valgono le funzioni della prima.
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "photoshop"})
        await self.client.post("/api/press", json={"slot": "enc_left"})
        await self.client.post("/api/page", json={"page": 1})
        await self.client.post("/api/press", json={"slot": "enc_left"})
        await self.client.post("/api/press", json={"slot": "k1"})
        self.assertEqual(self.received, ["C 00EA", "K E6,2F", "K E3,06"])
        await self.client.post("/api/page", json={"page": 99})
        self.assertEqual(deck.page, 0)

    async def test_logic(self):
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "logic"})
        self.assertEqual([p["name"] for p in deck.view()[0]], ["Strumenti", "Mixer", "Trasporto", "Traccia"])
        self.logic = {"on": True, "rev": 7, "f": [8000] * 9, "r": [0] * 8, "leds": [94], "t": "", "l1": "", "l2": ""}
        await self.client.post("/api/page", json={"page": 1})
        ws = await self.client.ws_connect("/ws")
        while "doc" in (message := await ws.receive_json(timeout=5)):
            pass
        self.assertEqual((message["live"], message["state"]), ("logic", self.logic))
        for command in ("T 0 1", "F 0 9000", "N 94", "K E3,04", "F 0 1\nK E3,04"):  # gli ultimi due: rifiutati
            await ws.send_json({"logic": command})
        await ws.send_json({"knob": "logic:F2"})
        for _ in range(100):
            if deck.knob:
                break
            await asyncio.sleep(0.02)
        for slot in ("enc_right", "enc_push"):
            await self.client.post("/api/press", json={"slot": slot})
        self.assertEqual(self.received, ["M T 0 1", "M F 0 9000", "M N 94", "M T 2 1", "M F 2 8164", "M T 2 0", "M N 18"])
        await self.client.post("/api/page", json={"page": 0})
        self.assertIsNone(deck.knob)
        await ws.close()

    async def test_blender(self):
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "blender"})
        self.assertEqual([p["name"] for p in deck.view()[0]], ["Strumenti", "Modella", "Scolpisci", "Vista", "Anima"])
        await self.client.post("/api/page", json={"page": 4})
        ws = await self.client.ws_connect("/ws")
        for command in ("brush clay", "set size 120", "set size -5", "step boh 1", "mode EDIT", "goto 12", "drag move x -30 15", "do play", "import os", "drag boh x 1 1", "do play\nx"):
            await ws.send_json({"blender": command})
        await ws.send_json({"knob": "blender:frame"})
        for _ in range(100):
            if deck.knob:
                break
            await asyncio.sleep(0.02)
        for slot in ("enc_right", "enc_push"):
            await self.client.post("/api/press", json={"slot": slot})
        self.assertEqual(self.received, ["X brush clay", "X set size 120", "X mode EDIT", "X goto 12", "X drag move x -30 15", "X do play", "X frame 1", "X do play"])
        await ws.close()

    async def test_wirecast(self):
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "wirecast"})
        self.assertEqual(deck.view()[0][deck.page]["mixer"], "wirecast-shots")
        ws = await self.client.ws_connect("/ws")
        for command in ("shot 2 13", "go", "shot 2 x", "quit", "live 1"):
            await ws.send_json({"wirecast": command})
        for _ in range(100):
            if deck.confirm:
                break
            await asyncio.sleep(0.02)
        self.assertEqual(self.received, ["Z shot 2 13", "Z go"])  # la diretta aspetta il si'
        await self.client.post("/api/stream", json={"yes": True})
        self.assertEqual(self.received[-1], "Z live 1")
        await ws.close()

    async def test_wirecast_keys(self):
        """Tasti normali con comandi diretti: partono anche con il browser davanti, e la diretta chiede conferma."""
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "wirecast"})
        await deck.go(0)
        layers = [{"name": "Titoli", "live": 0, "pre": 0, "vis": True, "shots": [[5, "Sotto"]]}, {"name": "P", "live": 12, "pre": 13, "vis": True, "shots": [[11, "A"], [12, "B"], [13, "C"]]}]
        sent, running = [], [True]

        async def send(command, query=False):
            if command.startswith("A"):
                return "OK APP - net.telestream.wirecast"  # davanti c'e' altro
            if command.startswith("Y"):
                return "OK WIRECAST " + json.dumps({"on": running[0], "rev": 3, "s": {"layers": layers if running[0] else []}})
            if not query:
                sent.append(command)
            return "OK"
        await asyncio.sleep(0.1)
        deck.device.send = send
        press = lambda slot: self.client.post("/api/press", json={"slot": slot})
        for slot in ("0", "1", "4", "9", "10"):  # Vai, Registra, Shot 2, Muto, Ferma registrazione
            await press(slot)
        self.assertEqual((sent, deck.ask), (["Z go", "Z rec 1", "Z shot 2 12", "Z mute", "Z rec 0"], False))
        answer = await (await press("8")).json()  # Shot 6: non c'e'
        self.assertIn("inquadratura 6", answer["error"])
        await press("2")
        self.assertEqual((deck.confirm, len(sent)), ("wirecast live 1", 5))
        await self.client.post("/api/stream", json={"yes": False})
        self.assertEqual(len(sent), 5)
        running[0] = False
        self.assertIn("non è aperto", (await (await press("3")).json())["error"])

    def test_wirecast_upgrade(self):
        """I profili vecchi passano ai comandi diretti una volta sola; i tasti cambiati dall'utente restano."""
        old = {"label": "Shot 1", "icon": "", "color": "#5b1111", "type": "shortcut", "value": "ctrl+alt+shift+1"}
        mine = {**old, "label": "Ospite"}
        with tempfile.TemporaryDirectory() as folder:
            Store(folder)
            file, config = Path(folder) / "profiles.json", Path(folder) / "config.json"
            doc = json.loads(file.read_text())
            doc["profiles"]["wirecast"]["keys"] = {"0": {**old, "label": "Registra", "value": "ctrl+alt+shift+r"}, "3": old, "4": mine, "11": mine}
            file.write_text(json.dumps(doc))
            cfg = json.loads(config.read_text())
            del cfg["wirecast_direct"]
            config.write_text(json.dumps(cfg))
            keys = Store(folder).doc["profiles"]["wirecast"]["keys"]
            self.assertEqual([(keys[s]["type"], keys[s]["value"]) for s in ("0", "3", "10")], [("wirecast", "rec 1"), ("wirecast", "shot 1"), ("wirecast", "rec 0")])
            self.assertEqual((keys["4"], keys["11"]), (mine, mine))
            self.assertTrue((Path(folder) / "profiles.prima-di-wirecast.json").exists())
            doc["profiles"]["wirecast"]["keys"] = {"3": old}
            file.write_text(json.dumps(doc))
            self.assertEqual(Store(folder).doc["profiles"]["wirecast"]["keys"]["3"], old)
        self.assertEqual(default_profiles("win")["profiles"]["wirecast"]["keys"]["0"]["type"], "shortcut")

    async def test_switch_and_send(self):
        """Scelta "passa al programma e manda il tasto": prima il programma davanti, poi il tasto; altrimenti niente."""
        ps, fox, deck = "com.adobe.Photoshop", "org.mozilla.firefox", self.deck
        mac = {"front": fox, "run": [fox, ps], "obey": True}
        sent = []

        async def send(command, query=False):
            if command.startswith("A"):
                asked = command[2:].split(",")
                return f"OK APP {mac['front'] if mac['front'] in asked else '-'} {','.join(a for a in mac['run'] if a in asked)}"
            if command == "W":
                return f"OK FRONT {mac['front']} X"
            if not query:
                sent.append(command)
            if command.startswith("O ") and mac["obey"]:
                mac["front"] = command[2:]
            return "OK"
        await asyncio.sleep(0.1)
        deck.device.send, deck.no_apps = send, None
        deck.store.set_profiles({**deck.store.doc, "active": "photoshop"})
        press = lambda slot: self.client.post("/api/press", json={"slot": slot})
        await press("0")
        self.assertEqual((sent, deck.ask), ([], True))  # di partenza chiede
        await self.client.post("/api/app", json={"open": True, "always": True})  # "Sempre": vale da subito
        self.assertEqual((sent[0], len(sent), sent[1][0], deck.store.config["away"]), ("O " + ps, 2, "K", "switch"))
        await press("0")
        self.assertEqual((len(sent), sent[2][0]), (3, "K"))  # gia' davanti
        mac.update(front=fox, obey=False)  # il Mac non passa al programma: il tasto non parte
        answer = await (await press("0")).json()
        self.assertEqual((sent[3:], "non è partito" in answer["error"]), (["O " + ps], True))
        mac["obey"] = True
        self.assertTrue(await deck.from_mac("127.0.0.1"))  # indirizzo del collegamento con il Mac
        self.assertFalse(await deck.from_mac("192.0.2.7"))  # la S3 finta non dice i suoi indirizzi
        deck.device.net.addresses = {"192.0.2.7"}  # Mac con Wi-Fi e cavo insieme
        self.assertTrue(await deck.from_mac("192.0.2.7"))
        self.assertFalse(await deck.from_mac(""))

        async def other(client):
            return False

        async def same(client):
            return True
        deck.from_mac = other
        # Copia: da un altro dispositivo vale nel programma davanti; premuta nel browser del Mac va al programma del profilo.
        await press("k1")
        self.assertEqual((len(sent), mac["front"]), (5, fox))
        deck.from_mac = same
        await press("k1")
        self.assertEqual((sent[5], sent[6][0], mac["front"]), ("O " + ps, "K", ps))
        mac.update(front="com.apple.finder")
        await press("k1")  # davanti c'e' il Finder, non il browser: resta li'
        self.assertEqual((len(sent), mac["front"]), (8, "com.apple.finder"))
        mac.update(front=fox, run=[fox])  # chiuso: si chiede sempre
        await press("0")
        self.assertEqual((len(sent), deck.ask), (8, True))

    async def test_bar_position(self):
        for value, expected in (("top", "top"), ("sinistra", "top"), ("bottom", "bottom")):
            await self.client.put("/api/settings", json={"bar": value})
            self.assertEqual(self.deck.state()["settings"]["bar"], expected)

    async def test_backup(self):
        store = self.deck.store
        first = json.loads(json.dumps(store.doc))
        await self.client.put("/api/profiles", json={**first, "active": "obs"})
        self.assertEqual(store.backups(), [])  # cambiare profilo non crea copie
        changed = json.loads(json.dumps(first))
        changed["profiles"]["base"]["name"] = "Mio"
        await self.client.put("/api/profiles", json=changed)
        names = (await (await self.client.get("/api/backups")).json())["backups"]
        self.assertEqual(len(names), 1)
        self.assertEqual((await self.client.post("/api/backups", json={"restore": "../config"})).status, 400)
        self.assertEqual((await self.client.post("/api/backups", json={"restore": names[0]})).status, 200)
        self.assertEqual(store.doc["profiles"], first["profiles"])
        self.assertEqual(len(store.backups()), 2)
        # Il file non contiene segreti; aggiungerlo non tocca gli altri profili.
        text = await (await self.client.get("/api/export")).text()
        for name in ("pin", "device_token"):
            self.assertNotIn(store.config[name], text)
        one = await (await self.client.get("/api/export?profile=base")).json()
        one["profiles"]["base"]["keys"]["0"] = {"label": "Io", "icon": "", "color": "#000000", "type": "profile", "value": "base"}
        self.assertEqual((await self.client.post("/api/backups", json={"file": one})).status, 200)
        new = set(store.doc["profiles"]) - set(first["profiles"])
        self.assertEqual(len(new), 1)
        added = store.doc["profiles"][new.pop()]
        self.assertEqual(added["name"], "Base (2)")
        self.assertIn(added["keys"]["0"]["value"], set(store.doc["profiles"]) - set(first["profiles"]))
        self.assertEqual(store.doc["profiles"]["base"], first["profiles"]["base"])
        before = json.dumps(store.doc)
        for bad in ({}, {"format": "altro"}, {**one, "profiles": {"x": {"name": "", "keys": {}}}}):
            self.assertEqual((await self.client.post("/api/backups", json={"file": bad, "replace": True})).status, 400)
        self.assertEqual(json.dumps(store.doc), before)
        self.assertEqual((await self.client.post("/api/backups", json={"file": json.loads(text), "replace": True})).status, 200)
        self.assertEqual(store.doc["profiles"], first["profiles"])
        for i in range(35):
            store.set_profiles({**store.doc, "profiles": {**store.doc["profiles"], "base": {**first["profiles"]["base"], "name": f"n{i}"}}})
        self.assertEqual(len(store.backups()), 30)

    async def test_broken_profiles_file(self):
        from store import Store
        with tempfile.TemporaryDirectory() as folder:
            store = Store(folder)
            store.set_profiles({**store.doc, "profiles": {**store.doc["profiles"], "mio": {"name": "Mio", "keys": {}}}})
            store.set_profiles({**store.doc, "dock": ["mio"]})  # la copia piu' recente contiene "mio"
            store.profiles_path.write_text('{"active": "ba')
            again = Store(folder)
            self.assertIn("mio", again.doc["profiles"])
            self.assertTrue((Path(folder) / "profiles.rovinato.json").exists())
            again.doc["profiles"]["mio"]["keys"]["0"] = {"type": "shortcut", "value": "tasto-inesistente"}
            again.profiles_path.write_text(json.dumps(again.doc))
            self.assertEqual(Store(folder).doc, again.doc)

    async def test_bluetooth_needs_bond(self):
        try:
            import bt
        except ImportError:
            self.skipTest("manca cryptography")
        calls, old = [], (bt.bonded, bt.find_channel)
        bt.bonded, bt.find_channel = lambda address: False, calls.append
        try:
            with self.assertRaisesRegex(ConnectionError, "non sono abbinati"):
                await bt.Radio(lambda: {"bt_address": "00:00:00:00:00:00", "device_token": "x"}).open()
        finally:
            bt.bonded, bt.find_channel = old
        self.assertEqual(calls, [])  # la radio non e' stata toccata

    async def test_second_computer(self):
        got = []

        async def dongle(reader, writer):
            writer.write(b"HELLO pc\n")
            while line := (await reader.readline()).decode().strip():
                command = line.split(" ", 1)[1].rsplit(" ", 1)[0]
                got.append(command)
                writer.write(b"OK\n" if command[0] in "PKC" else b"ERR comando\n")
            writer.close()
        server = await asyncio.start_server(dongle, "127.0.0.1", 0)
        cfg = self.deck.store.config
        self.assertEqual((await self.client.post("/api/computer", json={"target": "pc"})).status, 400)  # non configurato
        cfg.update(pc_link="s3", pc_host="127.0.0.1", pc_port=server.sockets[0].getsockname()[1])
        self.front, self.running = "com.apple.finder", "com.apple.finder"
        await self.deck.check_computers()
        self.assertEqual(self.deck.seen, {"mac": True, "pc": True})
        self.assertEqual(cfg["target"], "mac")
        self.assertEqual((await self.client.post("/api/computer", json={"target": "pc"})).status, 200)
        self.received.clear()
        await self.deck.trigger("k1")  # Copia: cmd+c sul Mac, ctrl+c su Windows
        self.assertEqual((got[-1], self.received), ("K E0,06", []))
        self.assertEqual(self.deck.linked(), {})
        self.assertEqual(self.deck.shortcut("photoshop", "cmd+alt+i"), "ctrl+alt+i")
        with self.assertRaisesRegex(ValueError, "solo su Mac"):
            self.deck.shortcut("base", "cmd+ctrl+q")
        # La chiavetta sparisce: prima un errore, mai il tasto all'altro computer; poi si passa al Mac.
        server.close()
        self.deck.device.pc.close()
        await self.deck.trigger("k1")
        self.assertTrue(self.deck.error)
        await self.deck.check_computers()
        self.assertEqual((cfg["target"], self.received), ("pc", []))
        self.deck.last_seen -= 11
        await self.deck.check_computers()
        self.assertEqual(cfg["target"], "mac")
        await self.client.put("/api/settings", json={"pc_link": ""})
        self.assertIsNone(self.deck.state()["computers"])

    async def test_many_computers(self):
        """Tre computer: due Mac con l'app e un PC. Ogni tasto va solo a quello scelto."""
        got = {"uno": [], "due": [], "pc": []}
        gate = asyncio.Event()
        gate.set()

        def fake(name, mac):
            async def serve(reader, writer):
                writer.write(f"HELLO {name}\n".encode())
                while line := (await reader.readline()).decode().strip():
                    command = line.split(" ", 1)[1].rsplit(" ", 1)[0]
                    if command != "PING":
                        got[name].append(command)
                        await gate.wait()
                    writer.write(f"OK BT AA:AA:AA:AA:AA:{mac}\n".encode() if command == "V" else b"OK\n" if command[0] in "PKC" else b"ERR comando\n")
                writer.close()
            return asyncio.start_server(serve, "127.0.0.1", 0)
        servers = [await fake("uno", "01"), await fake("due", "02"), await fake("pc", "03")]
        cfg = self.deck.store.config
        cfg.update(device_host="127.0.0.1", device_port=servers[0].sockets[0].getsockname()[1])
        shown = self.deck.state()["settings"]["computers"]
        self.assertEqual([(c["id"], c["kind"]) for c in shown], [("mac", "app")])
        wanted = [{**shown[0], "name": "Studio"}, {"name": "Portatile", "kind": "app", "host": "localhost"},
                  {"name": "Ufficio", "kind": "s3", "host": "127.0.0.2", "platform": "win"}]
        for wrong in ([], [{**wanted[0], "name": " "}], [wanted[0], {**wanted[1], "name": "studio"}], [{**wanted[0], "host": "a b"}],
                      [wanted[0], {"name": "x", "kind": "app", "host": "127.0.0.1", "id": "nuovo"}][1:] * 2,
                      [{"name": "a", "kind": "c3"}, {"name": "b", "kind": "c3"}], [{**wanted[0], "kind": "boh"}]):
            self.assertEqual((await self.client.put("/api/settings", json={"computers": wrong})).status, 400, wrong)
        self.assertNotIn("computers", cfg)
        self.assertEqual((await self.client.put("/api/settings", json={"computers": wanted, "pc_link": "", "device_host": "altro"})).status, 200)
        cfg = self.deck.store.config
        one, two, pc = cfg["computers"]
        self.assertEqual((one["id"], cfg["device_host"], self.deck.current()), ("mac", "127.0.0.1", "mac"))
        for item, server in zip((two, pc), servers[1:]):  # nella prova cambiano le porte, non gli indirizzi
            item.update(host="127.0.0.1", port=server.sockets[0].getsockname()[1])
        await self.deck.check_computers()
        self.assertEqual(self.deck.seen, {"mac": True, two["id"]: True, pc["id"]: True})

        def keys():
            found = {name: [c for c in commands if c[0] == "K"] for name, commands in got.items()}
            for commands in got.values():
                commands.clear()
            return found
        nothing = {"uno": [], "due": [], "pc": []}
        for cid, name, sent in (("mac", "uno", "K E3,06"), (two["id"], "due", "K E3,06"), (pc["id"], "pc", "K E0,06"), ("mac", "uno", "K E3,06")):
            self.assertEqual((await self.client.post("/api/computer", json={"target": cid})).status, 200)
            self.assertEqual(self.deck.state()["computers"]["current"], cid)
            keys()
            await self.deck.trigger("k1")
            self.assertEqual(keys(), {**nothing, name: [sent]})
        self.assertEqual((await self.client.post("/api/computer", json={"target": "boh"})).status, 400)
        # Il tasto e' in viaggio verso il primo Mac e si cambia computer: non deve arrivare al secondo.
        gate.clear()
        waiting = [asyncio.create_task(self.deck.device.send("K 04")), asyncio.create_task(self.deck.device.send("K 05"))]
        await asyncio.sleep(0.05)
        await self.deck.use(two["id"])
        gate.set()
        await asyncio.gather(*waiting)
        self.assertEqual(keys(), {**nothing, "uno": ["K 04", "K 05"]})
        # Ogni Mac ha il suo Bluetooth, e quello di un altro non si usa.
        await self.deck.device.net.send("PING")
        await self.deck.device.learn_address()
        self.assertEqual((cfg["bt_address"], two["bt_address"], one.get("bt_address")), ("AA:AA:AA:AA:AA:02", "AA:AA:AA:AA:AA:02", ""))
        await self.deck.use("mac")
        self.assertEqual(cfg["bt_address"], "")

        class Radio:
            address = "AA:AA:AA:AA:AA:02"

        class Ble:
            online, nonce, writer = True, "b", None

            async def send(self, command, query=False):
                raise AssertionError("tasto al Mac sbagliato")

            def close(self):
                pass
        link = self.deck.device
        link.radio, link.ble = Radio(), Ble()
        servers[0].close()
        link.net.close()
        with self.assertRaises(ConnectionError):
            await link.send("K 06")
        link.radio = link.ble = None
        # Quello in uso manca: si passa al primo dell'elenco che risponde. Tolto dall'elenco, non si comanda piu'.
        self.deck.last_seen -= 11
        await self.deck.check_computers()
        self.assertEqual(self.deck.current(), two["id"])
        await self.client.put("/api/settings", json={"computers": [c for c in self.deck.state()["settings"]["computers"] if c["id"] == pc["id"]]})
        self.assertEqual((self.deck.current(), self.deck.state()["computers"], self.deck.state()["computer"]["name"]), (pc["id"], None, "Ufficio"))
        keys()
        await self.deck.trigger("k1")
        self.assertEqual(keys(), {**nothing, "pc": ["K E0,06"]})
        for server in servers:
            server.close()

    async def test_entry(self):
        import time
        self.assertEqual((await (await self.client.get("/api/pin")).json())["pin"], self.deck.store.config["pin"])
        old, deck_app.LOCAL = deck_app.LOCAL, set()  # come da un altro dispositivo
        try:
            self.assertEqual((await self.client.get("/api/state")).status, 401)

            def link(when, once, token=self.deck.store.config["device_token"]):
                sign_ = hmac.new(token.encode(), f"login {when} {once}".encode(), "sha256").hexdigest()
                return f"/entra?t={when}&n={once}&m={sign_}"
            now = int(time.time())
            for bad in (link(now, "a", "altro"), link(now - 500, "b"), "/entra", "/entra?t=x&n=é&m=é"):
                self.assertEqual((await self.client.get(bad)).status, 200)
                self.assertEqual((await self.client.get("/api/state")).status, 401)
            await self.client.get(link(now, "c"))
            self.assertEqual((await self.client.get("/api/state")).status, 200)
            self.assertEqual((await self.client.get("/api/pin")).status, 403)
            self.deck.sessions = self.deck.store.sessions()  # come dopo un riavvio
            self.assertEqual((await self.client.get("/api/state")).status, 200)
            self.client.session.cookie_jar.clear()
            await self.client.get(link(now, "c"))  # gia' usato
            self.assertEqual((await self.client.get("/api/state")).status, 401)
        finally:
            deck_app.LOCAL = old

    async def test_entry_from_display(self):
        old, deck_app.LOCAL = deck_app.LOCAL, set()
        post = lambda path, **body: self.client.post(path, json=body)
        try:
            for yes in (False, True):
                asked = await (await post("/api/entry")).json()
                self.assertEqual((await post("/api/entry", secret="altro")).status, 410)
                self.assertEqual(await (await post("/api/entry", secret=asked["secret"])).json(), {"wait": True})
                seen = self.deck.state()["entry"]
                self.assertEqual(seen["code"], asked["code"])
                self.assertNotIn(asked["secret"], json.dumps(self.deck.state()))
                self.assertIn((await post("/api/entry/answer", **seen, yes=True)).status, (401, 403))  # non si approva da solo
                deck_app.LOCAL = old
                self.assertEqual((await post("/api/entry/answer", code="xx", ip=seen["ip"], yes=True)).status, 400)
                self.assertEqual((await post("/api/entry/answer", **seen, yes=yes)).status, 200)
                deck_app.LOCAL = set()
                self.assertEqual((await post("/api/entry", secret=asked["secret"])).status, 200 if yes else 410)
                self.assertEqual((await self.client.get("/api/state")).status, 200 if yes else 401)
                if not yes:
                    self.assertEqual((await post("/api/entry")).status, 429)
                    self.deck.refused.clear()
            self.assertEqual((await post("/api/entry", secret=asked["secret"])).status, 410)  # vale una volta sola
        finally:
            deck_app.LOCAL = old

    async def test_signed_request(self):
        import hashlib
        import time
        old, deck_app.LOCAL = deck_app.LOCAL, set()

        def header(method, path, body=b"", once="a" * 16, when=None):
            when = when or int(time.time())
            text = f"api {when} {once} {method} {path} {hashlib.sha256(body).hexdigest()}"
            return {"X-BeCockpit": f"{when} {once} " + hmac.new(self.deck.store.config["device_token"].encode(), text.encode(), "sha256").hexdigest()}
        try:
            good = header("GET", "/api/export")
            self.assertEqual((await self.client.get("/api/export", headers=good)).status, 200)
            self.assertEqual((await self.client.get("/api/export", headers=good)).status, 401)  # una volta sola
            self.assertEqual((await self.client.get("/api/state", headers=header("GET", "/api/export", once="b" * 16))).status, 401)
            self.assertEqual((await self.client.get("/api/export", headers=header("GET", "/api/export", once="c" * 16, when=1000))).status, 401)
            body = json.dumps({**self.deck.store.doc, "active": "obs"}).encode()
            head = {**header("PUT", "/api/profiles", body, "d" * 16), "Content-Type": "application/json"}
            self.assertEqual((await self.client.put("/api/profiles", data=body + b" ", headers=head)).status, 401)  # contenuto cambiato
            self.assertEqual((await self.client.put("/api/profiles", data=body, headers=head)).status, 200)
        finally:
            deck_app.LOCAL = old

    async def test_write(self):
        self.received.clear()
        self.assertEqual((await self.client.post("/api/text", json={"text": "aB", "target": "mac"})).status, 200)
        self.assertEqual(self.received, ["K 04", "K E1,05"])
        self.assertEqual((await self.client.post("/api/text", json={"text": "a😀", "target": "mac"})).status, 400)
        self.assertIn("error", await (await self.client.post("/api/text", json={"text": "a", "target": "pc"})).json())
        self.assertEqual(len(self.received), 2)  # niente testi a meta' ne' al computer sbagliato

    async def test_cli(self):
        import contextlib
        import io
        from unittest import mock

        import cli

        async def ask(*words):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = await asyncio.to_thread(cli.main, list(words))
            return code, out.getvalue() + err.getvalue()
        with mock.patch.object(sys, "stdin", io.StringIO()), mock.patch.multiple(cli, PORT=self.client.server.port, DATA=self.deck.store.config_path.parent):
            pin, secret = self.deck.store.config["pin"], self.deck.store.config["device_token"]
            self.assertIn(pin, (await ask("pin"))[1])
            self.assertIn(secret, (await ask("token"))[1])
            code, text = await ask("stato")
            self.assertEqual(code, 0, text)
            self.assertIn("Indirizzo", text)
            self.assertNotIn(pin, text)
            self.assertNotIn(secret, text)
            before = dict(self.deck.store.config)
            self.assertIn("solo rete", (await ask("collegamento", "rete"))[1])
            self.assertEqual({**before, "link": "net"}, self.deck.store.config)
            self.assertEqual(json.loads((await ask("copie", "salva"))[1])["profiles"].keys(), self.deck.store.doc["profiles"].keys())
            for words in (["boh"], ["pin", "x"], ["pin", "a", "b"], ["c3", "K 04"], ["copie", "ripristina", "../x"], ["spegni"], ["collegamento", "x"]):
                self.assertNotEqual((await ask(*words))[0], 0, words)  # senza terminale niente conferme: non si spegne niente
            self.assertIn("becockpit stato", (await ask())[1])

    async def test_terminal(self):
        """Il terminale web lancia solo i comandi del suo elenco, mai altro."""
        from unittest import mock

        import cli
        import terminal
        for line in terminal.ALLOWED:  # ogni comando ammesso esiste davvero
            self.assertIn(line.split()[0], cli.COMMANDS)
        started = []

        async def ask(line, headers=None, **extra):
            r = await self.client.post("/api/terminal", json={"line": line, **extra}, headers=headers)
            return r.status, (await r.json() if r.content_type == "application/json" else {})
        real = asyncio.create_subprocess_exec

        async def spy(*words, **options):
            started.append(words[3:])
            return await real(*words, **options)
        with mock.patch.dict(os.environ, {"BECOCKPIT_CONTAINER": "1"}), mock.patch.object(terminal.asyncio, "create_subprocess_exec", spy):
            status, answer = await ask("  BeCockpit  stato ")
            self.assertEqual(status, 200)
            self.assertIn("Indirizzo", answer["text"])
            for secret in ("pin", "device_token"):
                self.assertNotIn(self.deck.store.config[secret], answer["text"])
            self.assertIn("solo sul Raspberry", (await ask("log"))[1]["text"])
            self.assertEqual(started, [("stato",), ("log",)])
            for line in ("token", "pin", "pin nuovo", "ls", "stato; ls", "stato && reboot", "stato\nls /", "$(id)", "`id`", "stato | sh", "../cli.py", "wifi collega casa",
                         "bluetooth abbina mac;ls", "copie ripristina ../../x", "copie ripristina 20270101-120000;ls", "copie salva", "log segui", "-h", "c3 K 04", ["stato"], None, 5):
                status, answer = await ask(line, yes=True)
                self.assertEqual(status, 400, line)
            for line in ("spegni", "riavvia", "riavvia raspberry", "schermo spegni", "c3 dimentica", "bluetooth dimentica", "aggiorna installa", "copie ripristina 20270101-120000"):
                for extra in ({}, {"yes": "true"}, {"yes": 1}):
                    self.assertIn("ask", (await ask(line, **extra))[1], line)  # senza conferma non parte niente
            self.assertIn("token", (await ask("aiuto"))[1]["text"])
            self.assertEqual(len(started), 2)
            # Da fuori: serve il PIN, e serve HTTPS
            with mock.patch.dict(os.environ, {"BECOCKPIT_HTTPS": "deck.casa.lan"}):
                plain = {"Host": "deck.casa.lan", "X-Forwarded-For": "192.0.2.7"}
                self.assertEqual((await ask("stato", {**plain, "X-Forwarded-Proto": "https"}))[0], 401)
                r = await self.client.post("/api/login", json={"pin": self.deck.store.config["pin"]}, headers={**plain, "X-Forwarded-Proto": "https"})
                secure = {**plain, "X-Forwarded-Proto": "https", "Cookie": r.headers["Set-Cookie"].split(";")[0]}
                r = await self.client.post("/api/login", json={"pin": self.deck.store.config["pin"]}, headers=plain)
                clear = {**plain, "Cookie": r.headers["Set-Cookie"].split(";")[0]}
                self.client.session.cookie_jar.clear()
                self.assertEqual((await ask("aiuto", secure))[0], 200)
                self.assertEqual((await ask("aiuto", clear))[0], 403)
            self.assertEqual((await self.client.put("/api/settings", json={"terminal": False})).status, 200)
            self.assertEqual((await ask("aiuto"))[0], 403)

    async def test_shell(self):
        """Bash web: spenta di partenza, non si accende dalla pagina, e solo con PIN e HTTPS."""
        import contextlib
        from unittest import mock

        import shell
        data, mine = self.deck.store.config_path.parent, str(self.client.make_url("")).rstrip("/")

        async def status(**headers):
            r = await self.client.get("/api/bash", headers={"Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13",
                                                            "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==", **headers})
            r.close()
            return r.status
        self.assertEqual(shell.command()[:2], ["su", "-l"])  # chiede la password Linux
        with mock.patch.object(deck_app, "can_power", lambda: True), mock.patch.object(shell, "command", lambda: ["/bin/sh"]), \
                mock.patch.dict(os.environ, {"BECOCKPIT_HTTPS": "deck.casa.lan"}):
            self.assertEqual(await status(Origin=mine), 404)
            await self.client.put("/api/settings", json={"bash": True, "bash-web-attiva": True})
            self.assertEqual((await self.client.post("/api/terminal", json={"line": "bash attiva", "yes": True})).status, 400)
            self.assertFalse(self.deck.state()["bash"])
            (data / shell.MARK).touch()
            self.assertTrue(self.deck.state()["bash"])
            out = {"Host": "deck.casa.lan", "Origin": "https://deck.casa.lan", "X-Forwarded-For": "192.0.2.7"}
            self.assertEqual(await status(**out, **{"X-Forwarded-Proto": "https"}), 401)
            r = await self.client.post("/api/login", json={"pin": self.deck.store.config["pin"]}, headers={"Host": "deck.casa.lan", "X-Forwarded-For": "192.0.2.7"})
            clear = r.headers["Set-Cookie"].split(";")[0]
            self.client.session.cookie_jar.clear()
            self.assertEqual(await status(**out, Cookie=clear), 403)  # in chiaro no
            self.assertEqual(await status(), 403)
            self.assertEqual(await status(Origin="https://altro.example"), 403)
            with mock.patch.object(deck_app, "can_power", lambda: False):
                self.assertEqual(await status(Origin=mine), 404)
            async with self.client.ws_connect("/api/bash", headers={"Origin": mine}) as ws:
                await ws.send_json({"r": [91, 33]})
                await ws.send_json({"i": "stty size; echo fine-$((40+2))\n"})
                text = b""
                with contextlib.suppress(asyncio.TimeoutError):
                    while b"fine-42" not in text:
                        text += (await ws.receive(timeout=5)).data
                self.assertIn(b"33 91", text)
                self.assertEqual(len(shell.active), 1)
                await ws.send_json({"i": "exit\n"})
                while (await ws.receive(timeout=5)).type.name == "BINARY":
                    pass
            for _ in range(20):
                if not shell.active:
                    break
                await asyncio.sleep(0.05)
            self.assertFalse(shell.active)

    async def test_https_proxy(self):
        """Chi arriva da HTTPS passa da localhost, ma non e' il display."""
        from unittest import mock
        host = "deck.casa.lan"
        via = lambda ip, **extra: {"Host": host, "X-Forwarded-For": ip, "X-Forwarded-Proto": "https", **extra}  # noqa: E731
        self.assertEqual((await self.client.get("/", headers=via("192.0.2.7"))).status, 403)  # nome non dichiarato
        with mock.patch.dict(os.environ, {"BECOCKPIT_HTTPS": host}):
            self.assertEqual((await self.client.get("/", headers=via("192.0.2.7"))).status, 200)
            for ip in ("192.0.2.7", "127.0.0.1", "::1", "", "x", "127.0.0.1, 192.0.2.7", "192.0.2.7, 127.0.0.1"):
                for path in ("/api/state", "/api/pin", "/ws"):
                    self.assertEqual((await self.client.get(path, headers=via(ip))).status, 401, (ip, path))
            self.assertEqual((await (await self.client.get("/api/pin")).json())["address"], "https://" + host)
            pin = self.deck.store.config["pin"]
            for _ in range(5):
                self.assertEqual((await self.client.post("/api/login", json={"pin": "sbagliato"}, headers=via("192.0.2.8"))).status, 401)
            self.assertEqual((await self.client.post("/api/login", json={"pin": pin}, headers=via("192.0.2.8"))).status, 429)
            answer = await self.client.post("/api/login", json={"pin": pin}, headers=via("192.0.2.7", Origin="https://" + host))
            self.assertEqual(answer.status, 200)  # gli errori di un altro non bloccano
            cookie = answer.headers["Set-Cookie"]
            for part in ("__Host-deck=", "Secure", "HttpOnly", "Path=/", "SameSite=Strict"):
                self.assertIn(part, cookie)
            token = cookie.split(";")[0].split("=", 1)[1]
            self.client.session.cookie_jar.clear()
            good = via("192.0.2.7", Cookie="__Host-deck=" + token)
            self.assertEqual((await self.client.get("/api/state", headers=good)).status, 200)
            self.assertEqual((await self.client.get("/api/pin", headers=good)).status, 403)  # il PIN solo sul display
            self.assertEqual((await self.client.get("/api/state", headers=via("192.0.2.7", Cookie="deck=" + token))).status, 401)

    async def test_caller(self):
        """Un indirizzo dichiarato da chi non e' il proxy non conta."""
        from types import SimpleNamespace as Fake
        from unittest import mock

        from app import caller
        ask = lambda remote, **headers: caller(Fake(remote=remote, headers={k.replace("_", "-"): v for k, v in headers.items()}))  # noqa: E731
        forged = {"X_Forwarded_For": "127.0.0.1", "X_Forwarded_Proto": "https"}
        self.assertEqual(await ask("192.0.2.9", **forged), ("192.0.2.9", False))
        self.assertEqual(await ask("127.0.0.1"), ("127.0.0.1", False))
        self.assertEqual(await ask("127.0.0.1", **forged), ("proxy", True))
        with mock.patch.dict(os.environ, {"BECOCKPIT_PROXY": "192.0.2.50"}):
            self.assertEqual(await ask("192.0.2.9", **forged), ("192.0.2.9", False))
            self.assertEqual(await ask("192.0.2.50", X_Forwarded_For="192.0.2.7", X_Forwarded_Proto="https"), ("192.0.2.7", True))

    async def test_c3(self):
        import os
        import pty
        import tty

        import c3
        main, side = pty.openpty()
        tty.setraw(main)
        tty.setraw(side)
        got, loop = [], asyncio.get_running_loop()

        def reply():
            text = os.read(main, 500).decode().strip()
            got.append(text)
            answer = {"PAIR": "PASSKEY 012345", "K 05": "ERR nessun PC collegato"}.get(text, "OK")
            os.write(main, b"E (1) BT_GATT: rumore\n" + answer.encode() + b"\r\n")
        loop.add_reader(main, reply)
        old, c3.PORTS = c3.PORTS, os.ttyname(side)
        try:
            self.deck.store.config.update(target="pc", pc_link="c3")
            await self.deck.device.send("K 04")
            with self.assertRaisesRegex(ConnectionError, "nessun PC collegato"):
                await self.deck.device.send("K 05")
            self.assertEqual(await self.deck.device.send("W", query=True), "ERR il C3 invia solo tasti")
            self.assertNotIn("W", got)
            answer = await self.client.post("/api/c3", json={"action": "pair"})
            self.assertEqual((await answer.json())["reply"], "PASSKEY 012345")
            self.assertEqual((await self.client.post("/api/c3", json={"action": "K 04"})).status, 400)
            for action in ("off", "on"):
                self.assertEqual((await (await self.client.post("/api/c3", json={"action": action})).json())["reply"], "OK")
                self.assertEqual(got[-1], action.upper())
            before = len(got)
            await self.deck.use("mac")
            self.assertNotIn("ON", got[before:])
            await self.deck.use("pc")  # scegliere il PC accende la tastiera
            self.assertIn("ON", got[before:])
            self.deck.device.c3.close()
            c3.PORTS = "/dev/inesistente*"
            with self.assertRaisesRegex(ConnectionError, "C3 non collegato"):
                await self.deck.device.send("K 04")
        finally:
            c3.PORTS = old
            loop.remove_reader(main)
            os.close(main)
            os.close(side)

    async def test_link_fallback(self):
        link, sent = self.deck.device, []

        class Fake:
            online, nonce, writer = True, "b", None

            async def send(self, command, query=False):
                sent.append(command)
                return "OK"

            def close(self):
                pass
        await link.net.send("PING")
        link.ble = Fake()
        await link.send("K 04")
        self.assertEqual((sent, link.via), ([], "rete"))  # la rete c'e': il Bluetooth sta fermo
        self.s3.close()
        link.net.close()
        self.deck.store.config["device_port"] = 1
        await link.send("K 05")
        self.assertEqual((sent, link.via), (["K 05"], "bluetooth"))

        async def lost(command, query=False):
            error = ConnectionError("persa a meta'")
            error.sent = True
            raise error
        link.net.online, link.net.send = True, lost
        with self.assertRaises(ConnectionError):
            await link.send("K 06")
        self.assertEqual(sent, ["K 05"])  # forse gia' partito: non si ripete
        self.deck.store.config["link"], link.ble = "ble", None
        with self.assertRaisesRegex(ConnectionError, "Bluetooth non collegato"):
            await link.send("K 07")

    async def test_new_profile(self):
        deck, replies = self.deck, {"A": "OK APP - ", "W": "OK FRONT com.apple.Preview Anteprima"}

        async def send(command, query=False):
            return replies["A" if command.startswith("A") else command]
        deck.device.send = send
        await asyncio.sleep(0.1)  # finisce la domanda gia' partita verso la S3 finta
        deck.no_apps = None
        await asyncio.sleep(0.2)  # lascia finire il controllo gia' in corso con la finta S3
        deck.no_apps = None
        await deck.refresh_apps()
        self.assertEqual(deck.unknown, {"id": "com.apple.Preview", "name": "Anteprima"})
        wrong = await self.client.post("/api/newprofile", json={"id": "com.altro.app"})
        self.assertEqual(wrong.status, 400)
        made = await self.client.post("/api/newprofile", json={"id": "com.apple.Preview"})
        self.assertEqual((made.status, await made.json()), (200, {"ok": True}))
        profile = deck.store.doc["profiles"][deck.store.doc["active"]]
        self.assertEqual((profile["name"], profile["app"], profile["keys"]["8"]["value"]), ("Anteprima", "com.apple.Preview", "cmd+c"))
        replies["W"] = "OK FRONT com.apple.TextEdit TextEdit"
        await deck.refresh_apps()
        await self.client.post("/api/newprofile", json={"id": "com.apple.TextEdit", "never": True})
        await deck.refresh_apps()
        self.assertEqual(deck.unknown, {})
        replies["W"] = "ERR comando sconosciuto"  # app per Mac non aggiornata
        await deck.refresh_apps()
        self.assertEqual((deck.unknown, deck.apps["status"]), ({}, "ok"))

    async def test_new_templates(self):
        with tempfile.TemporaryDirectory() as folder:
            old = default_profiles("mac")
            for pid in ("vlc", "iterm", "photoshop"):
                old["profiles"].pop(pid)
            (Path(folder) / "profiles.json").write_text(json.dumps(old))
            store = Store(folder)
            self.assertLessEqual({"vlc", "iterm"}, set(store.doc["profiles"]))
            self.assertNotIn("photoshop", store.doc["profiles"])  # cancellato dall'utente: non torna
            store.doc["profiles"].pop("vlc")
            store.set_profiles(store.doc)
            self.assertNotIn("vlc", Store(folder).doc["profiles"])

    async def test_untouched_start_profile(self):
        """Il profilo di partenza intatto diventa quello pronto; se l'utente l'ha modificato resta il suo."""
        for touched in (False, True):
            with tempfile.TemporaryDirectory() as folder:
                Store(folder)
                doc = default_profiles("mac")
                doc["profiles"].pop("firefox")
                doc["profiles"]["app-ff"] = common_profile("Firefox", "org.mozilla.firefox")
                if touched:
                    doc["profiles"]["app-ff"]["keys"]["0"]["label"] = "Mio"
                doc.update(active="app-ff", dock=["app-ff", "base"])
                (Path(folder) / "profiles.json").write_text(json.dumps(doc))
                config = json.loads((Path(folder) / "config.json").read_text())
                config["templates"].remove("firefox")
                (Path(folder) / "config.json").write_text(json.dumps(config))
                kept = "app-ff" if touched else "firefox"
                doc = Store(folder).doc
                self.assertEqual((doc["active"], doc["dock"]), (kept, [kept, "base"]))
                self.assertEqual({"app-ff", "firefox"} & set(doc["profiles"]), {kept})

    async def fake_mac(self, front="com.test.uno"):
        """Un Mac finto: ricorda i comandi e sa quale programma e' davanti."""
        deck, sent = self.deck, []
        self.app, self.sound = front, 30

        async def send(command, query=False):
            if command == "W":
                return f"OK FRONT {self.app} Prova"
            if command[0] == "A":
                return f"OK APP {self.app} {self.app}"
            if command[0] == "U":
                self.sound = int(command[2:] or self.sound)
                return f"OK VOL {self.sound} 0"
            if command != "PING":
                sent.append(command)
            if command.startswith("O "):
                asyncio.get_running_loop().call_later(0.3, setattr, self, "app", command[2:])
            return "OK"
        deck.device.send = send
        # Il controllo riparte da capo: una risposta in ritardo della S3 finta farebbe credere che non ci sia un Mac.
        old = [t for t in asyncio.all_tasks() if t.get_coro().__name__ == "watch_apps"]
        for task in old:
            task.cancel()
        await asyncio.gather(*old, return_exceptions=True)
        deck.no_apps = None
        watch = asyncio.create_task(deck.watch_apps())
        self.addCleanup(watch.cancel)
        await asyncio.sleep(0.1)
        return sent

    async def run_macro(self, steps, slot="0", during=None):
        deck = self.deck
        doc = json.loads(json.dumps(deck.store.doc))
        doc["profiles"]["base"]["keys"][slot] = {"label": "Prova", "type": "macro", "value": "", "steps": steps}
        r = await self.client.put("/api/profiles", json={**doc, "active": "base"})
        self.assertEqual(r.status, 200, await r.text())
        errors, real = [], deck.broadcast

        async def broadcast():
            errors.append(deck.error)
            await real()
        deck.broadcast = broadcast
        await self.client.post("/api/press", json={"slot": slot})
        if during:
            await during()
        await asyncio.wait_for(deck.macro_task, 5)
        self.assertIsNone(deck.macro)
        return next((e for e in reversed(errors) if e), "")

    async def test_macro(self):
        sent = await self.fake_mac()
        steps = [{"type": "shortcut", "value": "cmd+n"}, {"type": "text", "value": "ab"}, {"type": "wait", "value": "100"},
                 {"type": "media", "value": "mute"}, {"type": "app", "value": "com.test.due"}, {"type": "shortcut", "value": "cmd+v"}]
        self.assertEqual(await self.run_macro(steps), "")
        self.assertEqual(sent, ["K E3,11", "K 04", "K 05", "C 00E2", "O com.test.due", "K E3,19"])

    async def test_macro_stops(self):
        """Si ferma se cambia il programma davanti o se si tocca un tasto, senza altri invii."""
        slow = [{"type": "text", "value": "a"}, {"type": "wait", "value": "500"}, {"type": "text", "value": "b"}]
        sent = await self.fake_mac()

        async def other_app():
            await asyncio.sleep(0.15)
            self.app = "com.test.altro"
        self.assertIn("è cambiato il programma", await self.run_macro(slow, during=other_app))
        self.assertEqual(sent, ["K 04"])

        async def touch():
            await asyncio.sleep(0.15)
            await self.client.post("/api/press", json={"slot": "1"})
        sent = await self.fake_mac()
        self.assertEqual(await self.run_macro(slow, slot="b1", during=touch), "Macro fermata al passo 2")
        self.assertEqual(sent, ["K 04"])

    async def test_macro_rules(self):
        ok = {"type": "shortcut", "value": "cmd+c"}
        bad = [[], "x", [ok] * 31, [{"type": "macro", "steps": [ok]}], [{"type": "obs", "value": "stream"}], [{"type": "profile", "value": "base"}],
               [{"type": "wait", "value": "99999"}], [{"type": "wait", "value": "10000"}] * 7, [{"type": "app", "value": "a b,c"}],
               [{"type": "shortcut", "value": "cmd+boh"}], [{"type": "text", "value": "a" * 501}], [{"type": "text", "value": 3}], [None]]
        for steps in bad:
            doc = json.loads(json.dumps(self.deck.store.doc))
            doc["profiles"]["base"]["keys"]["0"] = {"label": "", "type": "macro", "value": "", "steps": steps}
            self.assertEqual((await self.client.put("/api/profiles", json=doc)).status, 400, steps)

    async def test_touch_bar(self):
        deck, sent = self.deck, await self.fake_mac()
        self.assertEqual(len(deck.state()["view"]["strip"]), 10)  # i profili pronti hanno gia' la barra piena
        self.assertEqual(deck.state()["view"]["keys"]["0"]["hint"], "cmd+c")
        doc = json.loads(json.dumps(deck.store.doc))
        keys = doc["profiles"]["base"]["keys"] = {s: k for s, k in doc["profiles"]["base"]["keys"].items() if s[0] != "b"}
        await self.client.put("/api/profiles", json={**doc, "active": "base"})
        self.assertEqual(list(deck.state()["view"]["strip"]), ["k1", "k2", "k3", "k4", "k5"])  # senza tasti rapidi: quelli fisici
        keys["b2"] = {"label": "Salva", "type": "shortcut", "value": "cmd+s"}
        await self.client.put("/api/profiles", json={**doc, "active": "base"})
        self.assertEqual(list(deck.state()["view"]["strip"]), ["b2"])
        self.assertNotIn("hint", deck.store.doc["profiles"]["base"]["keys"]["b2"])  # il promemoria non si salva
        await self.client.post("/api/press", json={"slot": "b2"})
        ws = await self.client.ws_connect("/ws")
        for message in ({"touch": "esc"}, {"touch": "cmd+q"}, {"volume": 45}, {"volume": 101}, {"volume": True}, {"media": "brightup"}, {"media": "boh"}, {"volume": "?"}):
            await ws.send_json(message)
        while "volume" not in (reply := await ws.receive_json(timeout=3)) or "doc" in reply:
            pass
        self.assertEqual((reply, self.sound), ({"volume": 45, "muted": False}, 45))
        self.assertEqual(sent, ["K E3,16", "K 29", "C 006F"])
        await self.client.put("/api/settings", json={"bar_style": "dock", "hints": False})
        self.assertEqual([deck.state()["settings"][k] for k in ("bar_style", "hints")], ["dock", False])
        await ws.send_json({"bar_style": "touch"})
        await ws.send_json({"bar_style": "boh"})
        for _ in range(50):
            await asyncio.sleep(0.02)
            if deck.store.config["bar_style"] == "touch":
                break
        self.assertEqual(json.loads(deck.store.config_path.read_text())["bar_style"], "touch")
        await ws.close()

    async def test_bars(self):
        """Tasti rapidi aggiunti una volta sola, dai comandi del profilo, senza toccare quelli scelti dall'utente."""
        import store
        for profile in store.BARS.values():
            self.assertLessEqual(len(profile), len(store.BAR_SLOTS))
        ready = {**default_profiles("mac")["profiles"], **{pid.removeprefix("pronto-"): p for pid, p in store.ready_profiles().items()}}
        for pid, names in store.BARS.items():
            self.assertEqual([ready[pid]["keys"][s]["label"] for s in store.BAR_SLOTS[:len(names)]], names, pid)
        self.assertFalse(store.has_bar(ready["obs"]) or store.has_bar(ready["wirecast"]))
        with tempfile.TemporaryDirectory() as folder:
            old = default_profiles("mac")
            old["profiles"]["app-uno"] = common_profile("Uno", "com.test.uno")
            old["profiles"]["app-due"] = {**common_profile("Due", "com.test.due"), "keys": {"0": {"label": "A", "type": "text", "value": "a"}}}
            for p in old["profiles"].values():
                p["keys"] = {s: k for s, k in p["keys"].items() if s not in store.BAR_SLOTS}
            mine = old["profiles"]["iterm"]["keys"]["b3"] = {"label": "Mio", "type": "text", "value": "x"}
            old["profiles"]["word"]["keys"]["5"]["value"] = "ctrl+g"  # Grassetto corretto dall'utente
            before = json.loads(json.dumps(old))
            Path(folder, "profiles.json").write_text(json.dumps(old))
            new = Store(folder).doc["profiles"]
            for pid, p in before["profiles"].items():  # i tasti di prima restano identici
                self.assertEqual({s: new[pid]["keys"][s] for s in p["keys"]}, p["keys"], pid)
            bar = lambda pid: [s for s in new[pid]["keys"] if s in store.BAR_SLOTS]
            self.assertEqual((bar("iterm"), new["iterm"]["keys"]["b3"], new["word"]["keys"]["b1"]["value"]), (["b3"], mine, "ctrl+g"))
            self.assertEqual([len(bar(p)) for p in ("app-uno", "app-due", "obs", "base")], [10, 0, 0, 10])
            self.assertTrue(Path(folder, "profiles.prima-della-barra.json").exists())
            doc = json.loads(Path(folder, "profiles.json").read_text())
            doc["profiles"]["word"]["keys"].pop("b1")
            for s in store.BAR_SLOTS:
                doc["profiles"]["word"]["keys"].pop(s, None)
            Path(folder, "profiles.json").write_text(json.dumps(doc))
            self.assertFalse(store.has_bar(Store(folder).doc["profiles"]["word"]))  # tolti dall'utente: non tornano

    async def test_models(self):
        """Profilo per un programma nuovo: modello scelto piu' i comandi comuni; tutti validi con le due tastiere."""
        import store
        for layout in ("it", "us"):
            validate(default_profiles("mac"), layout)
            validate({"active": "cad3d", "profiles": {m: store.model_profile("X", "com.x", m) for m in store.MODELS}}, layout)
        models = await (await self.client.get("/api/models")).json()
        ready = [m for m in models if m.startswith("pronto-")]
        self.assertEqual([m for m in models if m not in ready], list(store.MODELS))
        self.assertEqual(set(ready), set(self.deck.state()["ready"]))
        models = {m: p for m, p in models.items() if m not in ready}
        for name, model in models.items():
            labels = [k["label"] for p in [model, *model.get("pages", [])] for k in p["keys"].values()]
            self.assertLessEqual({"Nuovo", "Apri", "Salva", "Copia", "Incolla", "Annulla", "Stampa", "Esci"}, set(labels), name)

        async def send(command, query=False):
            return "OK APP - " if command.startswith("A") else "OK FRONT com.test.cad Prova"
        await asyncio.sleep(0.1)  # finisce la domanda gia' partita verso la S3 finta
        self.deck.device.send = send
        await asyncio.sleep(0.2)
        self.deck.no_apps = None
        await self.deck.refresh_apps()
        self.assertEqual(self.deck.unknown["id"], "com.test.cad")
        self.assertEqual((await self.client.post("/api/newprofile", json={"id": "com.test.cad", "model": "boh"})).status, 400)
        self.assertEqual((await self.client.post("/api/newprofile", json={"id": "com.test.cad", "model": "cad3d"})).status, 200)
        made = self.deck.store.doc["profiles"]["app-com-test-cad"]
        self.assertEqual((made["name"], made["app"], made["pages"][-1]["name"]), ("Prova", "com.test.cad", "Comuni"))
        old = store.model_profile("Keynote", "com.apple.iWork.Keynote")  # versione precedente: profilo pronto
        self.assertEqual(old["page"], "Crea")
        level = self.deck.state()["windows"]
        self.assertEqual([level[p] for p in ("powerpoint", "word", "excel", "keynote", "pages", "numbers")], ["part"] * 3 + ["no"] * 3)

    async def test_windows_support(self):
        """Quali profili valgono su un PC Windows, e tasti spenti (mai inviati) quando si comanda il PC."""
        deck, cfg = self.deck, self.deck.store.config
        level = deck.state()["windows"]
        self.assertEqual({p: level[p] for p in ("base", "photoshop", "blender", "obs", "spotify", "firefox", "vlc", "finalcut", "iterm", "music")},
                         {"base": "yes", "photoshop": "yes", "blender": "yes", "obs": "yes", "spotify": "part", "firefox": "no", "vlc": "no",
                          "finalcut": "no", "iterm": "no", "music": "no"})
        doc = json.loads(json.dumps(deck.store.doc))
        doc["profiles"]["mio"] = {"name": "Mio", "keys": {"0": {"label": "", "type": "shortcut", "value": "cmd+j"}}}
        doc["profiles"]["firefox"]["keys"]["5"] = {"label": "", "type": "macro", "value": "", "steps": [
            {"type": "text", "value": "a"}, {"type": "app", "value": "com.test.uno"}]}
        self.assertEqual((await self.client.put("/api/profiles", json={**doc, "active": "firefox"})).status, 200)
        self.assertEqual(deck.support("mio"), "maybe")
        sent = await self.fake_mac()
        self.assertFalse(any(k.get("off") for k in deck.state()["view"]["keys"].values()))  # sul Mac tutto acceso
        cfg.update(target="pc", pc_link="c3", pc_platform="win")
        view = deck.state()["view"]
        self.assertTrue(all(k.get("off") for k in view["keys"].values()))
        for slot in ("0", "5"):  # anche la macro: nemmeno il primo passo
            await deck.trigger(slot)
            self.assertIn("solo su", deck.error.replace("solo sul Mac", "solo su"))
        self.assertEqual(sent, [])
        await deck.trigger("k1")  # Copia vale ovunque
        self.assertEqual((sent, deck.error), (["K E0,06"], ""))
        cfg["pc_platform"] = "mac"  # secondo Mac senza app: le scorciatoie valgono, aprire programmi no
        keys = deck.state()["view"]["keys"]
        self.assertEqual([s for s, k in keys.items() if k.get("off")], ["5"])

    async def test_container(self):
        """In un container: nome del Mac accettato solo se indicato, indirizzo dell'app gia' pronto, mai sopra una scelta fatta."""
        import os
        from unittest import mock
        import store
        with mock.patch.dict(os.environ, {"BECOCKPIT_NAMES": "mio-mac.local, altro.local", "BECOCKPIT_MAC": "host.docker.internal"}):
            self.assertTrue(deck_app.allowed_host("Mio-Mac.local:8080"))
            self.assertFalse(deck_app.allowed_host("cattivo.example:8080"))
            with tempfile.TemporaryDirectory() as folder:
                first = store.Store(folder)
                self.assertEqual(first.config["device_host"], "host.docker.internal")
                first.config["device_host"] = "10.0.0.9"
                first.save_config()
                self.assertEqual(store.Store(folder).config["device_host"], "10.0.0.9")
        self.assertFalse(deck_app.allowed_host("mio-mac.local:8080"))

    async def test_library_profiles(self):
        """Profili solo in libreria: non si aggiungono da soli, ma aprendo il programma arriva quello completo."""
        import store
        craft = [pid for pid, t in store.TEMPLATES.items() if not t.get("default", True) and "app" in t]
        self.assertGreaterEqual(len(craft), 18)
        self.assertFalse(set(craft) & set(default_profiles("mac")["profiles"]))
        ready = store.ready_profiles()
        for layout in ("it", "us"):
            validate({"active": "pronto-deckcraft", "profiles": ready}, layout)
        made = store.model_profile("DeckCraft", "ai.storyteller.deckcraft")
        self.assertEqual((made["app"], made["page"], [p["name"] for p in made["pages"]]), ("ai.storyteller.deckcraft", "Crea", ["Presenta", "Altro"]))
        self.assertEqual(deck_app.profile_icon("app-x", made), "svg:torta")
        macro = next(k for p in ready["pronto-raycast"]["pages"] for k in p["keys"].values() if k["label"] == "Cerca file")
        self.assertEqual((macro["type"], [s["type"] for s in macro["steps"]]), ("macro", ["shortcut", "wait", "text", "wait", "shortcut"]))
        sound = ready["pronto-soundcraft"]["keys"]  # scorrendo la touch bar non si deve registrare
        self.assertNotIn("Registra", [sound[s]["label"] for s in store.BAR_SLOTS if s in sound])
        with tempfile.TemporaryDirectory() as folder:
            self.assertFalse(set(craft) & set(Store(folder).doc["profiles"]))

    async def test_system_update(self):
        """Aggiornamento del sistema: due comandi fissi, stato letto dal file, niente riavvii mentre installa."""
        import sistema
        from unittest import mock
        ran, code = [], 0

        async def systemctl(*args):
            ran.append(args)
            return code
        ask = lambda action, path="/api/system": self.client.post(path, json={"action": action})
        with tempfile.TemporaryDirectory() as folder:
            file, boot = Path(folder) / "stato.json", Path(folder) / "boot"
            boot.write_text("uno\n")
            write = lambda **d: file.write_text(json.dumps({"action": "installa", "running": False, "ok": True, "count": 0, "security": 0, "reboot": False, "text": "x", "when": 1, "boot": "uno", **d}))
            with mock.patch.multiple(sistema, FILE=file, BOOT=boot, PROGRAM=Path(folder) / "manca"), mock.patch.object(deck_app, "systemctl", systemctl), \
                    mock.patch.object(deck_app, "can_power", lambda: True):
                self.assertIsNone(self.deck.state()["system"])
                self.assertEqual((await ask("install")).status, 400)  # non preparato
                sistema.PROGRAM = boot
                self.assertEqual(self.deck.state()["system"], {})
                for bad in ("installa", "", None, ["install"], "install; ls"):
                    self.assertEqual((await ask(bad)).status, 400)
                self.assertEqual(ran, [])
                self.assertEqual([(await ask(a)).status for a in ("check", "install")], [200, 200])
                self.assertEqual(ran, [("start", "becockpit-sistema@controlla.service"), ("start", "becockpit-sistema@installa.service")])
                write(running=True)
                self.assertEqual((await ask("reboot", "/api/power")).status, 400)  # a meta' non si riavvia
                write(running=True, boot="prima")  # e' mancata la corrente
                found = (await (await self.client.get("/api/system")).json())["system"]
                self.assertEqual((found["running"], found["ok"]), (False, False))
                self.assertEqual((await ask("reboot", "/api/power")).status, 200)
                code = 1
                self.assertEqual((await ask("check")).status, 400)
        self.assertIsNone(self.deck.state()["system"])  # fuori dal Raspberry

    def test_disk_health(self):
        """Salute del disco: SSD NVMe e SATA dal rapporto di smartctl, errori del kernel riconosciuti."""
        import cli
        nvme = {"smart_status": {"passed": True}, "nvme_smart_health_information_log": {"percentage_used": 3, "media_errors": 0}, "temperature": {"current": 41}, "power_on_time": {"hours": 120}}
        lines, problems = cli.smart_lines(nvme)
        self.assertEqual((dict(lines)["Usura"], problems), ("3% della vita prevista", []))
        sata = {"smart_status": {"passed": False}, "ata_smart_attributes": {"table": [{"id": 231, "value": 7, "raw": {"value": 7}}, {"id": 197, "value": 100, "raw": {"value": 4}}]}}
        lines, problems = cli.smart_lines(sata)
        self.assertEqual((dict(lines)["Usura"], len(problems)), ("93% della vita prevista", 3))
        self.assertEqual(cli.smart_lines({})[1], [])
        for bad in ("blk_update_request: I/O error, dev mmcblk0, sector 1", "EXT4-fs error (device mmcblk0p2): x", "mmc0: Timeout waiting for hardware interrupt", "nvme nvme0: I/O 1 QID 2 timeout, reset controller"):
            self.assertTrue(cli.DISK_ERRORS.search(bad), bad)
        for good in ("mmcblk0: mmc0:0001 SPCC 14.6 GiB", "EXT4-fs (mmcblk0p2): mounted filesystem", "mmc0: new ultra high speed SDR104 SDHC card at address 0001"):
            self.assertFalse(cli.DISK_ERRORS.search(good), good)

    async def test_power(self):
        """Riavvia e spegni: solo tre comandi fissi, solo sul Raspberry, mai senza autorizzazione."""
        ran, code = [], 0

        async def systemctl(*args):
            ran.append(args)
            return code
        old = deck_app.systemctl, deck_app.can_power
        self.addCleanup(lambda: (setattr(deck_app, "systemctl", old[0]), setattr(deck_app, "can_power", old[1])))
        deck_app.systemctl = systemctl
        ask = lambda action: self.client.post("/api/power", json={"action": action})
        self.assertFalse(self.deck.state()["can_power"])
        self.assertEqual((await ask("reboot")).status, 400)  # non e' un Raspberry
        deck_app.can_power = lambda: True
        self.assertTrue(self.deck.state()["can_power"])
        for bad in ("halt", "", None, ["reboot"], "reboot; ls"):
            self.assertEqual((await ask(bad)).status, 400)
        self.assertEqual(ran, [])
        for action in ("restart", "reboot", "poweroff"):
            self.assertEqual((await ask(action)).status, 200)
        self.assertEqual(ran, [("restart", "becockpit"), ("reboot",), ("poweroff",)])
        code = -15  # il riavvio della pulsantiera ferma anche il comando: non e' un errore
        self.assertEqual((await ask("restart")).status, 200)
        code = 1
        self.assertEqual((await ask("reboot")).status, 400)
        real = deck_app.authorized
        self.addCleanup(setattr, deck_app, "authorized", real)
        deck_app.authorized = lambda *a: False
        ran.clear()
        self.assertEqual(((await ask("poweroff")).status, ran), (401, []))

    async def test_profile_icons(self):
        """Ogni profilo pronto ha un'icona sua, presente nel set; l'utente puo' cambiarla."""
        js = (Path(deck_app.__file__).parent / "web" / "icons.js").read_text("utf-8")
        for name in {*deck_app.PROFILE_ICONS.values(), *deck_app.APP_ICONS.values()}:
            self.assertIn(f'"{name}": "M', js)
        ready = self.deck.state()["profile_icons"]
        self.assertEqual(set(ready), set(self.deck.store.doc["profiles"]))
        self.assertEqual(len(set(ready.values())), len(ready))
        self.assertEqual(deck_app.profile_icon("app-x", {"app": "com.apple.TextEdit"}), "svg:righetesto")
        self.assertEqual(deck_app.profile_icon("app-org-xbmc-kodi", {"app": deck_app.TEMPLATES["kodi"]["app"]}), ready["kodi"])
        self.assertEqual(deck_app.profile_icon("p1", {}), "")
        logos = (Path(deck_app.__file__).parent / "web" / "logos.js").read_text("utf-8")
        self.assertEqual(set(re.findall(r'^  "([a-z0-9]+)": \["#[0-9A-F]{6}", "[Mm][^"]+"\],$', logos, re.M)), deck_app.LOGOS)
        self.assertEqual((ready["blender"], ready["word"]), ("logo:blender", "svg:doctesto"))
        self.assertEqual(deck_app.profile_icon("app-ru-keepcoder-telegram", {"app": "ru.keepcoder.Telegram"}), "logo:telegram")
        import store
        self.assertEqual(store.used_icons({"a": {"icon": "png:0123456789abcdef", "keys": {}}}), {"0123456789abcdef"})  # non si cancella se e' di un profilo
        doc = json.loads(json.dumps(self.deck.store.doc))
        for icon, status in (("svg:razzo", 200), (3, 400), ("x" * 31, 400)):
            doc["profiles"]["word"]["icon"] = icon
            self.assertEqual((await self.client.put("/api/profiles", json=doc)).status, status)
        self.assertEqual(self.deck.store.doc["profiles"]["word"]["icon"], "svg:razzo")

    async def test_icons(self):
        """Icone personali: solo PNG vere, tolte solo se inutilizzate, dentro il file esportato."""
        import base64
        import struct
        import zlib

        def png(side=8, tail=b""):
            chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
            rows = zlib.compress(b"".join(b"\0" + b"\xff\0\0\xff" * side for _ in range(side)))
            return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0)) + chunk(b"IDAT", rows) + chunk(b"IEND", b"") + tail

        async def send(body):
            r = await self.client.post("/api/icons", json=body)
            return r.status, (await r.json()).get("icon")
        code = lambda data: base64.b64encode(data).decode()  # noqa: E731
        for bad in (b"<svg onload=alert(1)>", png()[:-5], png(600), png(tail=b"<script>"), b"\x89PNG\r\n\x1a\n"):
            self.assertEqual((await send({"name": "x", "data": code(bad)}))[0], 400)
        self.assertEqual((await send({"name": "x", "data": "non base64!"}))[0], 400)
        status, icon = await send({"name": "Mia", "data": code(png())})
        self.assertEqual((status, self.deck.state()["icons"]), (200, {icon: "Mia"}))
        r = await self.client.get(f"/api/icon/{icon}.png")
        self.assertEqual((r.status, r.content_type, await r.read()), (200, "image/png", png()))
        self.assertIn("immutable", r.headers["Cache-Control"])
        self.assertEqual((await self.client.get("/api/icon/..%2Fconfig.json")).status, 404)
        doc = json.loads(json.dumps(self.deck.store.doc))
        doc["profiles"]["base"]["keys"]["0"]["icon"] = "png:" + icon
        await self.client.put("/api/profiles", json=doc)
        self.assertEqual((await send({"remove": icon}))[0], 400)  # in uso
        file = await (await self.client.get("/api/export?profile=base")).json()
        self.assertEqual(list(file["icons"]), [icon])
        doc["profiles"]["base"]["keys"]["0"]["icon"] = ""
        await self.client.put("/api/profiles", json=doc)
        self.assertEqual((await send({"remove": icon}))[0], 200)
        self.assertEqual((await self.client.get(f"/api/icon/{icon}.png")).status, 400)
        self.assertEqual((await self.client.post("/api/backups", json={"file": file})).status, 200)  # il file riporta l'icona
        self.assertEqual(self.deck.state()["icons"], {icon: "Mia"})

    async def test_web_needs_browser(self):
        deck = self.deck
        deck.store.set_profiles({**deck.store.doc, "active": "meet"})
        for front, sent in (("com.apple.finder", 0), ("org.mozilla.firefox", 1)):
            async def refresh(front=front):
                deck.apps = {"status": "ok", "front": front, "running": []}
            deck.refresh_apps = refresh
            self.received.clear()
            await self.client.post("/api/press", json={"slot": "0"})
            self.assertEqual(len([c for c in self.received if c.startswith("K")]), sent)
            self.assertEqual(bool(deck.error), not sent)
            await refresh()  # il controllo vero, partito all'avvio, puo' finire dopo
            self.assertEqual(deck.state()["in_browser"], bool(sent))

    async def test_dock(self):
        doc = self.deck.store.doc
        for dock, status in ((["base", "obs"], 200), (["base", "base"], 400), (["manca"], 400), ([["base"]], 400)):
            r = await self.client.put("/api/profiles", json={**doc, "dock": dock})
            self.assertEqual(r.status, status, dock)
        self.assertEqual(self.deck.store.doc["dock"], ["base", "obs"])

    async def test_guards(self):
        res = await self.client.post("/api/press", json={"slot": "0"}, headers={"Origin": "http://evil.test"})
        self.assertEqual(res.status, 403)
        res = await self.client.get("/api/state", headers={"Host": "evil.test"})
        self.assertEqual(res.status, 403)
        res = await self.client.post("/api/press", data="slot=0")
        self.assertEqual(res.status, 415)
        res = await self.client.put("/api/profiles", json={"active": "x", "profiles": {}})
        self.assertEqual(res.status, 400)
        deck_app.LOCAL.clear()  # simula un telefono in rete
        try:
            self.assertEqual((await self.client.get("/api/state")).status, 401)
            self.assertEqual((await self.client.post("/api/login", json={"pin": "x"})).status, 401)
            res = await self.client.post("/api/login", json={"pin": self.deck.store.config["pin"]})
            self.assertEqual(res.status, 200)
        finally:
            deck_app.LOCAL.update({"127.0.0.1", "::1"})


if __name__ == "__main__":
    unittest.main()
