# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Client minimo per obs-websocket 5 (integrato in OBS 28 e successivi)."""
import asyncio
import base64
import hashlib
import json
import uuid

import aiohttp


def auth_string(password, salt, challenge):
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


class Obs:
    def __init__(self, get_config, on_change, on_error=lambda text: None, on_thumb=None, on_level=None):
        self.get_config = get_config
        self.on_change = on_change
        self.on_error = on_error
        self.on_thumb = on_thumb
        self.on_level = on_level
        self.ws = None
        self.state = {"online": False, "scene": "", "preview": "", "scenes": [], "muted": {}, "volumes": {}, "recording": False, "streaming": False}
        self.pending = {}

    async def restart(self):
        if self.ws:
            await self.ws.close()

    async def run(self):
        # Risolutore di sistema: quello predefinito (aiodns) non trova i nomi .local.
        connector = aiohttp.TCPConnector(resolver=aiohttp.ThreadedResolver())
        async with aiohttp.ClientSession(connector=connector) as session:
            while True:
                cfg = self.get_config()
                if cfg.get("obs_host"):
                    try:
                        await self._session(session, cfg)
                    except Exception as exc:  # OBS spento o password errata
                        print(f"OBS: {exc}", flush=True)
                    self.ws = None
                    if self.state["online"]:
                        self.state.update(online=False, recording=False, streaming=False, preview="", muted={}, volumes={})
                        await self.on_change()
                await asyncio.sleep(3)

    async def _session(self, session, cfg):
        url = f"ws://{cfg['obs_host']}:{cfg['obs_port']}"
        async with session.ws_connect(url, heartbeat=20) as ws:
            hello = (await ws.receive_json(timeout=5))["d"]
            identify = {"rpcVersion": 1}
            if "authentication" in hello:
                identify["authentication"] = auth_string(cfg.get("obs_password", ""), **hello["authentication"])
            await ws.send_json({"op": 1, "d": identify})
            if (await ws.receive_json(timeout=5)).get("op") != 2:
                raise ConnectionError("accesso rifiutato")
            self.ws = ws
            self.state["online"] = True
            for request in ("GetSceneList", "GetRecordStatus", "GetStreamStatus", "GetInputList"):
                await self.request(request)
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    break
                await self._handle(json.loads(msg.data))

    async def _handle(self, msg):
        data = msg.get("d", {})
        if msg.get("op") == 7:
            kind, out = data.get("requestType"), data.get("responseData") or {}
            status = data.get("requestStatus", {})
            if not status.get("result", True):
                if kind.startswith("Get"):  # es. GetInputMute su una sorgente senza audio
                    return
                self.on_error(f"OBS: {status.get('comment') or 'comando rifiutato'}")
            elif kind == "GetSceneList":
                self.state["scene"] = out.get("currentProgramSceneName", "")
                self.state["preview"] = out.get("currentPreviewSceneName") or ""  # solo in modalita' Studio
                self.state["scenes"] = [s["sceneName"] for s in out.get("scenes", [])][::-1]
            elif kind == "GetSourceScreenshot":
                image = out.get("imageData", "")
                if self.on_thumb and image.startswith("data:image/"):
                    await self.on_thumb(data["requestId"].removeprefix("thumb:"), image)
                return
            elif kind == "GetInputList":
                names = {item["inputName"] for item in out.get("inputs", [])}
                for known in ("muted", "volumes"):
                    self.state[known] = {n: v for n, v in self.state[known].items() if n in names}
                for item in out.get("inputs", []):
                    name = item["inputName"]
                    await self.request("GetInputMute", {"inputName": name}, "mute:" + name)
            elif kind == "GetInputMute":
                name = data["requestId"].removeprefix("mute:")
                self.state["muted"][name] = out.get("inputMuted", False)
                await self.request("GetInputVolume", {"inputName": name}, "vol:" + name)
            elif kind == "GetInputVolume":
                await self._level(data["requestId"].removeprefix("vol:"), out)
                return
            elif kind == "GetRecordStatus":
                self.state["recording"] = out.get("outputActive", False)
            elif kind == "GetStreamStatus":
                self.state["streaming"] = out.get("outputActive", False)
        elif msg.get("op") == 5:
            kind, out = data.get("eventType"), data.get("eventData") or {}
            if kind == "CurrentProgramSceneChanged":
                self.state["scene"] = out["sceneName"]
                if self.state["preview"]:  # dopo "Manda in onda" OBS puo' scambiare l'anteprima
                    await self.request("GetSceneList")
            elif kind == "RecordStateChanged":
                self.state["recording"] = out["outputActive"]
            elif kind == "StreamStateChanged":
                self.state["streaming"] = out["outputActive"]
            elif kind == "CurrentPreviewSceneChanged":
                self.state["preview"] = out["sceneName"]
            elif kind == "InputVolumeChanged":
                await self._level(out["inputName"], out)
                return
            elif kind == "InputMuteStateChanged":
                self.state["muted"][out["inputName"]] = out["inputMuted"]
            elif kind in ("InputCreated", "InputRemoved", "InputNameChanged"):
                await self.request("GetInputList")
                return
            elif kind in ("StudioModeStateChanged", "SceneListChanged", "SceneNameChanged", "CurrentSceneCollectionChanged"):
                await self.request("GetSceneList")  # la risposta aggiorna i tasti delle scene
                return
            else:
                return
        else:
            return
        await self.on_change()

    async def _level(self, name, out):
        db = out.get("inputVolumeDb")
        self.state["volumes"][name] = -100.0 if db is None else max(-100.0, round(db, 1))
        if self.on_level:
            await self.on_level(name, self.state["volumes"][name])

    async def set_volume(self, name, db):
        """Volume in dB: da -60 in giu' e' silenzio, massimo 0 (OBS arriva a +26, qui no)."""
        if name not in self.state["volumes"]:
            raise ValueError(f"audio non trovato in OBS: {name}")
        db = -100.0 if db <= -60 else min(0.0, round(db, 1))
        await self.request("SetInputVolume", {"inputName": name, "inputVolumeDb": db})
        self.state["volumes"][name] = db

    async def step_volume(self, name, step):
        current = self.state["volumes"].get(name, 0.0)
        if step < 0 or current < 0:  # un volume oltre 0 dB impostato in OBS non viene abbassato da un "su"
            await self.set_volume(name, max(current, -60.0) + step)

    async def thumb(self, scene):
        """Chiede una miniatura (circa 16 KB); la risposta arriva a on_thumb."""
        await self.request("GetSourceScreenshot", {"sourceName": scene, "imageFormat": "jpg", "imageWidth": 400,
                                                   "imageCompressionQuality": 60}, "thumb:" + scene)

    async def request(self, kind, data=None, request_id=None):
        if not self.ws or self.ws.closed:
            raise ConnectionError("OBS non collegato")
        await self.ws.send_json({"op": 6, "d": {"requestType": kind, "requestId": request_id or str(uuid.uuid4()),
                                                "requestData": data or {}}})
