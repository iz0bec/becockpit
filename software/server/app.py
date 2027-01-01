# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""BeCockpit: server web per il Raspberry Pi."""
import argparse
import asyncio
import contextlib
import functools
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import time
from pathlib import Path

from aiohttp import WSMsgType, web

import computers
import gpio
import sistema
import terminal
from device import Link
from keymap import MEDIA, parse_shortcut, text_to_chords
from obs import Obs
try:
    import shell
except ImportError:  # Windows: niente terminali Unix
    shell = None
from store import BAR_SLOTS, MODELS, SCREEN_SLOTS, TEMPLATES, WIRECAST_KEYS, Store, model_profile, profile_app, ready_for, ready_profiles, save
from updates import Updates

WEB = Path(__file__).parent / "web"
LOCAL = {"127.0.0.1", "::1"}
SESSION_DAYS = 90
# Icone del nostro set e colori per il dock (niente loghi delle app).
PROFILE_ICONS = {  # una diversa per profilo; si cambia nel configuratore ("icon" del profilo)
    "base": "casa", "photoshop": "pennello", "illustrator": "penna", "premiere": "montaggio", "aftereffects": "chiavi", "lightroom": "regola",
    "indesign": "impaginato", "finalcut": "ciak", "davinci": "tavolozza", "logic": "piano", "blender": "cubo", "bambu": "stampa3d", "obs": "rec",
    "wirecast": "trasmetti", "iterm": "terminale", "solidcraft": "estrudi", "mitcad": "ingranaggio", "cadcraft": "compasso", "vectorcraft": "curva",
    "photocraft": "immagine", "vlc": "riproduttore", "iina": "finestravideo", "spotify": "disco", "music": "musica", "photos": "foto",
    "zoom": "webcam", "meet": "persone", "streamyard": "regia", "finder": "cartella", "kodi": "telecomando", "firefox": "globo",
    "safari": "paginaweb", "chrome": "schede", "opera": "bussolaweb", "powerpoint": "presentazione", "keynote": "leggio", "word": "doctesto",
    "excel": "tabella", "pages": "scrivipagina", "numbers": "barre",
    "deckcraft": "torta", "wordcraft": "titolo", "gridcraft": "somma", "designcraft": "griglia", "figcraft": "forma", "filmcraft": "trim",
    "effectcraft": "stella", "lightcraft": "lumsu", "anicraft": "pellicola", "soundcraft": "onda", "pdfcraft": "documento",
    "texturecraft": "secchiello", "materialcraft": "render", "stencilcraft": "timbro", "mailcraft": "busta", "shapecraft": "solido",
    "pcbcraft": "chip", "constructcraft": "squadra", "vorssaint": "chiaveinglese", "raycast": "razzo"}
APP_ICONS = {  # programmi comuni senza un profilo pronto
    "com.apple.TextEdit": "righetesto", "com.apple.mail": "busta", "com.apple.iCal": "calendario", "com.apple.Notes": "appunto",
    "com.apple.reminders": "elenco", "com.apple.MobileSMS": "commento", "com.apple.Preview": "occhio", "com.apple.calculator": "calcolatrice",
    "com.apple.systempreferences": "ingranaggio", "com.apple.Terminal": "terminale", "com.apple.AddressBook": "persona", "com.apple.FaceTime": "video",
    "com.apple.TV": "televisore", "com.apple.podcasts": "cuffie", "com.apple.dt.Xcode": "codice", "com.microsoft.VSCode": "codice",
    "com.microsoft.Outlook": "busta", "com.microsoft.teams2": "persone", "ru.keepcoder.Telegram": "messaggi", "net.whatsapp.WhatsApp": "telefono",
    "com.tinyspeck.slackmacgap": "messaggi", **{t["app"]: PROFILE_ICONS[pid] for pid, t in TEMPLATES.items() if "app" in t}}


# Programmi con il loro logo (web/logos.js); gli altri hanno un disegno del progetto.
LOGOS = set("davinci blender bambu obs iterm vlc spotify music zoom meet kodi firefox safari chrome opera telegram".split())
LOGO_APPS = {"ru.keepcoder.Telegram": "telegram", **{t["app"]: pid for pid, t in TEMPLATES.items() if "app" in t and pid in LOGOS}}


def profile_icon(pid, profile):
    """Icona pronta del profilo: la sua, altrimenti quella del programma collegato. "" = si mostrano le iniziali."""
    logo = pid if pid in LOGOS else LOGO_APPS.get(profile_app(pid, profile) or "")
    if logo:
        return "logo:" + logo
    name = PROFILE_ICONS.get(pid) or APP_ICONS.get(profile_app(pid, profile) or "")
    return "svg:" + name if name else ""


# Meet e StreamYard stanno in una scheda: i tasti partono solo con un browser davanti (nel Finder Cmd+E espelle un disco).
BROWSERS = ["com.google.Chrome", "org.mozilla.firefox", "com.apple.Safari", "com.microsoft.edgemac", "com.brave.Browser",
            "com.operasoftware.Opera"]
# Pannelli di Logic (Mackie Control, tramite l'app per Mac) e comandi ammessi dal display.
LOGIC_PANELS = [("Mixer", "mixer", "logic-mixer"), ("Trasporto", "play", "logic-transport"), ("Traccia", "livelli", "logic-track")]
LOGIC_COMMAND = re.compile(r"F [0-8] \d{1,5}|T [0-8] [01]|N \d{1,3}|V [0-7] -?\d{1,2}|J -?\d{1,2}")
BLENDER_PANELS = [("Modella", "trasforma", "blender-model"), ("Scolpisci", "pennello", "blender-sculpt"), ("Vista", "schermo", "blender-view"), ("Anima", "chiavi", "blender-anim")]
WIRECAST_COMMAND = re.compile(r"go|auto|mute|(rec|live) [01]|speed (slowest|slow|normal|fast|fastest)|shot \d{1,2} \d{1,9}")
BLENDER_COMMAND = re.compile(r"(mode|sel|toggle|shading|view|do) [A-Za-z_]{2,12}|frame -?\d{1,3}|goto \d{1,7}"
                             r"|drag (move|rotate|scale|view|zoom|pan) [nxyzm] -?\d{1,4} -?\d{1,4}"
                             r"|brush [a-z]{3,10}|set (size|strength) \d{1,4}|step (size|strength) -?\d{1,2}"
                             r"|nudge (move|rotate|scale|view) [nxyzm] -?\d{1,2}")
# Cambia quando si aggiorna la pagina: i display aperti si ricaricano da soli.
VERSION = str(max(int(f.stat().st_mtime) for f in WEB.iterdir()))


@functools.lru_cache(maxsize=None)
def ready_shortcuts(pid, source):
    """Scorciatoie di un profilo pronto: valore sul primo computer -> tasto, con la versione per l'altro."""
    template, found = TEMPLATES.get(pid, {}), {}
    for item in [*template.get("keys", []), *(i for p in template.get("pages", []) for i in [*p["keys"], *p.get("hard", {}).values()])]:
        if source in item and item.get("type", "shortcut") == "shortcut":
            found.setdefault(item[source], item)
    return found


def translate(pid, value, source, dest):
    """(scorciatoia per l'altro computer, vero se e' solo convertita). ValueError se non esiste."""
    if source == dest:
        return value, False
    only = "esiste solo su " + ("Mac" if source == "mac" else "Windows")
    item = ready_shortcuts(pid, source).get(value)
    if item:
        if dest not in item:
            raise ValueError("Questo tasto " + only)
        return item[dest], False
    parts = [p.strip().lower() for p in value.split("+")]
    if {"cmd", "ctrl"} <= set(parts):
        raise ValueError("Questa scorciatoia " + only)
    swap = {"cmd": "ctrl"} if source == "mac" else {"ctrl": "cmd"}
    return "+".join(swap.get(p, p) for p in parts), True


def check_dest(pid, key, source, dest, generic=False):
    """Il tasto puo' andare su un computer senza app? ValueError = no; vero = con una scorciatoia solo convertita."""
    kind, value = key["type"], key.get("value", "")
    if kind == "macro":
        return any([check_dest(pid, step, source, dest) for step in key["steps"]])
    if kind == "app":
        raise ValueError("I programmi si aprono solo sul Mac")
    if kind == "wirecast":
        if value not in WIRECAST_KEYS:
            raise ValueError("Questo tasto esiste solo su Mac")
        return False
    if kind not in ("shortcut", "text"):
        return False  # volume, OBS, cambio di profilo: valgono ovunque
    if source != dest and not generic and TEMPLATES.get(pid, {}).get("pc") is False:
        raise ValueError("Questo profilo è solo per Mac")
    return kind == "shortcut" and translate(pid, value, source, dest)[1]


def allowed_host(host):
    """Accetta solo IP, localhost, nome del Pi: blocca il DNS rebinding."""
    name = host.rsplit(":", 1)[0].strip("[]").lower()
    own = socket.gethostname().lower()
    # In un container il nome del computer e' un altro: si indica con BECOCKPIT_NAMES (es. "mio-mac.local").
    extra = f'{os.environ.get("BECOCKPIT_NAMES", "")} {os.environ.get("BECOCKPIT_HTTPS", "")}'.lower().replace(",", " ").split()
    if name in ("localhost", own, own + ".local", *extra):
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


TOUCH_KEYS = {"esc", "ctrl+up", *(f"f{i}" for i in range(1, 13))}  # tasti di sistema della touch bar
MACRO_GAP = 0.05  # respiro tra un passo e l'altro di una macro
GONE = 10  # secondi senza risposta prima di passare all'altro computer


class Deck:
    def __init__(self, data_dir):
        self.store = Store(data_dir)
        self.device = Link(lambda: self.store.config)
        self.device.save = lambda: self.store.save_config()
        self.obs = Obs(lambda: self.store.config, self.broadcast, lambda text: setattr(self, "error", text),
                       self.send_thumb, lambda name, db: self.send({"level": name, "db": db}))
        self.knob = self.knob_owner = None  # slider che il rotary sta regolando
        self.tbar = 0.0
        self.via = "rete"
        self.unknown = {}  # programma davanti senza profilo: {"id", "name"}
        self.updates = Updates(data_dir, self.broadcast)
        self.pairing = None  # abbinamento Bluetooth con un Mac: solo dove c'e' la radio
        if self.device.radio:
            import abbina
            self.pairing = abbina.Pairing(self.broadcast)
        self.live = {"logic": {"on": False}, "blender": {"on": False}, "wirecast": {"on": False}}
        self.view_pid, self.page, self.sheet = None, 0, 0
        self.library = json.loads((Path(__file__).parent / "library.json").read_text("utf-8"))
        for template in TEMPLATES.values():
            self.library[template["name"]] = template["keys"] + [i for p in template.get("pages", []) for i in p["keys"]]
        self.sessions = self.store.sessions()
        self.entry, self.refused = None, {}  # dispositivo che chiede di entrare; rifiutati da poco
        self.links = {}  # collegamenti dell'app per Mac gia' usati
        self.failures = {}
        self.clients = set()
        self.error = ""
        self.macro = None       # {"label", "step", "total"} della macro in corso
        self.macro_stop = None  # Event: la macro in corso deve fermarsi
        self.confirm = ""       # "StartStream" o "StopStream" in attesa di un Si'
        self.ask = False        # mostra "Aprire il programma?"
        self.waiting = None     # tasto premuto quando e' comparsa la domanda: (ora, posto, schermata vista)
        self.apps = {"status": "none", "front": "", "running": []}
        self.seen, self.last_seen = {}, time.monotonic()  # computer che rispondono
        self.no_apps = None     # collegamento con la S3, che non conosce i programmi

    def asking_entry(self):
        return bool(self.entry) and self.entry["yes"] is None and time.monotonic() < self.entry["until"]

    def on_mac(self):
        """Il computer in uso e' il Mac con l'app? Solo lui conosce programmi, Logic, Blender e Wirecast."""
        return self.store.config["target"] == "mac" and self.store.config["platform"] == "mac"

    def shortcut(self, pid, value):
        """I profili sono scritti per il primo computer: qui la scorciatoia diventa quella del computer in uso."""
        cfg = self.store.config
        return value if cfg["target"] == "mac" else translate(pid, value, cfg["platform"], cfg["pc_platform"])[0]

    def refusal(self, pid, slot, key):
        """Perche' il tasto non puo' funzionare sul computer in uso; "" = puo'. La pulsantiera lo mostra spento."""
        cfg = self.store.config
        if cfg["target"] == "mac":
            return ""
        try:
            check_dest(pid, key, cfg["platform"], cfg["pc_platform"], self.generic(slot, key))
        except ValueError as exc:
            return str(exc)
        return ""

    def support(self, pid):
        """Il profilo su un PC Windows: yes, maybe (scorciatoie solo convertite), part (tasti rifiutati), no."""
        profile, found = self.store.doc["profiles"][pid], []
        if TEMPLATES.get(pid, {}).get("pc") is False:
            return "no"
        for page in [profile, *profile.get("pages", [])]:
            for slot, key in page["keys"].items():
                if pid != "base" and self.generic(slot, key):  # Copia, Incolla...: uguali ovunque, non contano
                    continue
                try:
                    found.append("maybe" if check_dest(pid, key, "mac", "win") and pid != "base" else "yes")
                except ValueError:
                    found.append("no")
        if "no" in found:
            return "part" if set(found) != {"no"} else "no"
        return "maybe" if "maybe" in found or not found else "yes"

    def current(self):
        return computers.current(self.store.config)

    async def use(self, target, error=""):
        """Sceglie il computer da comandare, per identificativo."""
        self.stop_macro()
        computers.choose(self.store.config, target)
        self.store.save_config()
        self.device.chosen()
        self.live = {name: {"on": False} for name in self.live}  # Logic, Blender e Wirecast erano dell'altro
        if self.store.config["target"] == "pc" and self.store.config["pc_link"] == "c3" and self.device.c3:  # chi sceglie il PC vuole la tastiera accesa
            try:
                await self.device.c3.ask("ON")
            except ConnectionError:  # C3 staccato: lo dice gia' il controllo dei computer
                pass
        self.ask, self.confirm, self.no_apps = False, "", None
        self.apps, self.unknown = {"status": "none", "front": "", "running": []}, {}
        self.last_seen, self.error = time.monotonic(), error
        self.view()
        await self.broadcast()
        self.error = ""

    async def check_computers(self):
        """Chi c'e'? Se quello in uso manca da GONE secondi, passa al primo dell'elenco che risponde."""
        names = {c["id"]: c["name"] for c in computers.listed(self.store.config)}
        if len(names) < 2:
            self.seen = {}
            return
        before, target = self.seen, self.current()
        found = await asyncio.gather(*(self.device.present(cid) for cid in names))
        self.seen = dict(zip(names, found))
        if target != self.current() or target not in names:  # cambiato a mano nel frattempo
            return
        if self.seen[target]:
            self.last_seen = time.monotonic()
        other = next((cid for cid, here in self.seen.items() if here and cid != target), None)
        if other and time.monotonic() - self.last_seen > GONE:
            await self.use(other, f"{names[target]} non risponde: ora comandi {names[other]}")
        elif self.seen != before:
            await self.broadcast()

    async def watch_computers(self):
        while True:
            try:
                await self.check_computers()
            except Exception as exc:  # il controllo non deve fermare la pulsantiera
                print("Computer:", repr(exc), flush=True)
            await asyncio.sleep(3)

    def linked(self):
        """Profilo -> programma collegato (per ora solo Mac)."""
        if not self.on_mac():
            return {}
        found = {pid: profile_app(pid, p) for pid, p in self.store.doc["profiles"].items()}
        return {pid: app for pid, app in found.items() if app}

    def is_app(self, pid, name):
        return profile_app(pid, self.store.doc["profiles"][pid]) == TEMPLATES[name]["app"]

    def is_obs(self, pid):
        return self.is_app(pid, "obs")

    def pages(self, pid):
        """Pagine del profilo per la dock. Il mixer esiste solo con OBS collegato."""
        profile = self.store.doc["profiles"][pid]
        pages = [{"name": profile.get("page") or "Pagina 1", "icon": profile.get("page_icon") or "svg:griglia", "keys": profile["keys"]},
                 *({**p, "name": p["name"].strip() or f"Pagina {i}"} for i, p in enumerate(profile.get("pages", []), 2))]
        if self.is_obs(pid) and self.obs.state["muted"]:
            pages.append({"name": "Mixer", "icon": "svg:mixer", "keys": {}, "mixer": "obs"})
        if self.is_app(pid, "logic") and self.on_mac():
            pages += [{"name": n, "icon": "svg:" + i, "keys": {}, "mixer": m} for n, i, m in LOGIC_PANELS]
        if self.is_app(pid, "blender") and self.on_mac():
            pages += [{"name": n, "icon": "svg:" + i, "keys": {}, "mixer": m} for n, i, m in BLENDER_PANELS]
        if self.is_app(pid, "wirecast") and self.on_mac():
            pages.append({"name": "Regia", "icon": "svg:video", "keys": {}, "mixer": "wirecast-shots"})
        return pages

    def sheets(self, pid, index, keys):
        """Schermate di una pagina. Le scene di OBS riempiono gli spazi liberi della prima e poi le successive."""
        screen = {s: k for s, k in keys.items() if s.isdigit()}
        if index or not self.is_obs(pid):
            return [screen]
        fixed = {}
        if self.obs.state["preview"] and "14" not in screen:  # modalita' Studio
            fixed["14"] = {"label": "Manda in onda", "icon": "svg:play", "color": "#991b1b", "type": "obs", "value": "transition"}
        names, out = list(self.obs.state["scenes"]), []
        while names or not out:
            taken = {**fixed, **({} if out else screen)}
            free = [s for s in SCREEN_SLOTS if s not in taken]
            out.append({**taken, **{s: {"label": n, "icon": "svg:schermo", "color": "#1f3b57", "type": "obs", "value": "scene:" + n}
                                    for s, n in zip(free, names)}})
            names = names[len(free):]
        return out

    def view(self):
        """Pagina e schermata correnti, sempre valide: (pagine, schermate)."""
        pid = self.store.doc["active"]
        if self.view_pid != pid:
            self.view_pid, self.page, self.sheet = pid, 0, 0
            if self.is_app(pid, "wirecast"):  # si apre sulle inquadrature
                self.page = len(self.pages(pid)) - 1
        pages = self.pages(pid)
        if not 0 <= self.page < len(pages):
            self.page = self.sheet = 0
        if not pages[self.page].get("mixer"):  # fuori dal mixer il rotary torna alle sue funzioni
            self.knob = self.knob_owner = None
        sheets = self.sheets(pid, self.page, pages[self.page]["keys"])
        self.sheet = max(0, min(self.sheet, len(sheets) - 1))
        return pages, sheets

    async def go(self, page, sheet=0):
        self.view()  # allinea prima il profilo
        self.page, self.sheet, self.error = page, sheet, ""
        self.view()  # corregge pagine o schermate inesistenti
        await self.broadcast()

    async def send_thumb(self, scene, image):
        """Miniatura ai display: solo in memoria."""
        await self.send({"thumb": scene, "image": image})

    async def send(self, message):
        """Messaggio breve ai display, senza rimandare tutto lo stato."""
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except (ConnectionError, RuntimeError):
                self.clients.discard(ws)

    async def set_tbar(self, position, release):
        """Dissolvenza a mano (modalita' Studio). In fondo alla corsa OBS completa il passaggio."""
        if not self.obs.state["preview"]:
            raise ValueError("La dissolvenza a mano richiede la modalità Studio di OBS")
        position = max(0.0, min(1.0, position))
        await self.obs.request("SetTBarPosition", {"position": position, "release": release})
        self.tbar = 0.0 if release and position == 1 else position
        await self.send({"tbar": self.tbar})

    async def write(self, text, target):
        """Testo libero nel programma davanti. target = computer visto da chi scrive: mai all'altro."""
        self.error, cfg = "", self.store.config
        if not isinstance(text, str) or not 0 < len(text) <= 301:
            raise ValueError("testo troppo lungo (massimo 300 caratteri)")
        chords = text_to_chords(text, cfg["layout" if cfg["target"] == "mac" else "pc_layout"])  # prima si controlla tutto
        for chord in chords:
            if self.current() != target:
                raise ConnectionError("Il computer è cambiato: scrittura interrotta")
            await self.device.chord(chord)

    async def volume(self, ws, value):
        """Volume del Mac: "?" lo legge, 0-100 lo imposta. null = il computer in uso non lo permette."""
        if value != "?" and not (type(value) is int and 0 <= value <= 100):
            raise ValueError("volume non valido")
        reply = await self.device.send("U" if value == "?" else f"U {value}", query=True) if self.on_mac() else ""
        found = re.fullmatch(r"OK VOL (\d{1,3}) ([01])", reply)
        if value == "?" or not found:
            await ws.send_json({"volume": int(found[1]) if found else None, "muted": bool(found) and found[2] == "1"})

    async def turn_knob(self, slot):
        """Rotary sullo slider toccato per ultimo nel mixer."""
        step = {"enc_left": -1, "enc_right": 1, "enc_push": 0}[slot]
        if self.knob.startswith("blender:"):  # il nome dello slider e' il comando, a cui si aggiunge il passo
            command = f"{self.knob[8:]} {step}" if step else "do play" if self.knob == "blender:frame" else ""
            if command and BLENDER_COMMAND.fullmatch(command):
                await self.device.send("X " + command)
        elif self.knob.startswith("logic:"):
            kind, number = self.knob[6], int(self.knob[7:] or 0)
            if kind == "J":
                commands = [f"J {step}"] if step else ["N 94"]
            elif kind == "V":
                commands = [f"V {number} {step}"] if step else [f"N {32 + number}"]
            elif step:  # tocco e rilascio servono all'automazione di Logic
                value = max(0, min(16383, self.live["logic"].get("f", [0] * 9)[number] + step * 164))
                self.live["logic"].get("f", [0] * 9)[number] = value
                commands = [f"T {number} 1", f"F {number} {value}", f"T {number} 0"]
            else:
                commands = [f"N {16 + number}"] if number < 8 else []
            for command in commands:
                await self.device.send("M " + command)
        elif self.knob == "tbar":
            if step:
                await self.set_tbar(round(self.tbar + step * 0.05, 2), True)
            else:
                await self.obs.request("TriggerStudioModeTransition")
        elif step:
            await self.obs.step_volume(self.knob, step)
        else:
            await self.obs.request("ToggleInputMute", {"inputName": self.knob})

    async def from_display(self, ws, message):
        """Comandi continui degli slider: arrivano sul WebSocket, in ordine."""
        self.error = ""
        try:
            if "knob" in message:
                name = message["knob"]
                if name:
                    self.knob, self.knob_owner = str(name), ws
                elif self.knob_owner is ws:
                    self.knob = self.knob_owner = None
            elif "level" in message:
                await self.obs.set_volume(str(message["level"]), float(message["db"]))
            elif "logic" in message:
                if not LOGIC_COMMAND.fullmatch(str(message["logic"])):
                    raise ValueError("comando per Logic non valido")
                await self.device.send("M " + message["logic"])
            elif "blender" in message:
                if not BLENDER_COMMAND.fullmatch(str(message["blender"])):
                    raise ValueError("comando per Blender non valido")
                await self.device.send("X " + message["blender"])
            elif "wirecast" in message:
                command = str(message["wirecast"])
                if not WIRECAST_COMMAND.fullmatch(command):
                    raise ValueError("comando per Wirecast non valido")
                if command.startswith("live"):  # la diretta chiede sempre conferma
                    self.confirm = "wirecast " + command
                    await self.broadcast()
                else:
                    await self.device.send("Z " + command)
            elif "media" in message:
                if message["media"] not in MEDIA:
                    raise ValueError("comando multimediale non valido")
                await self.device.media(MEDIA[message["media"]])
            elif "touch" in message:
                if message["touch"] not in TOUCH_KEYS:
                    raise ValueError("tasto della touch bar non valido")
                self.stop_macro()
                await self.device.chord(parse_shortcut(message["touch"]))
            elif "bar_style" in message:  # cambio al volo dal display, senza toccare i collegamenti
                if message["bar_style"] not in ("touch", "dock"):
                    raise ValueError("aspetto della barra non valido")
                self.store.config["bar_style"] = message["bar_style"]
                self.store.save_config()
                await self.broadcast()
            elif message.get("stop") is True:
                self.stop_macro()
            elif "volume" in message:
                await self.volume(ws, message["volume"])
            elif "tbar" in message:
                await self.set_tbar(float(message["tbar"]), message.get("release") is True)
        except (ConnectionError, ValueError, TypeError, KeyError) as exc:
            self.error = str(exc)
            await self.broadcast()

    async def watch_live(self, name, letter):
        """Stato di Logic o Blender, dieci volte al secondo e solo con un suo pannello sul display."""
        rev, prefix, asked = -1, "OK " + name.upper(), ""
        while True:
            await asyncio.sleep(0.3 if self.via == "bluetooth" else 0.1)  # via radio si chiede meno spesso
            try:
                panel = str(self.view()[0][self.page].get("mixer") or "")
                # Con Wirecast lo stato serve anche nelle altre pagine: nomi e luci sui tasti.
                if not (self.clients and (panel.startswith(name) or name == "wirecast" and self.on_mac() and self.is_app(self.store.doc["active"], name))):
                    rev = -1
                    continue
                if asked != self.current():  # computer diverso: si chiede tutto da capo
                    asked, rev = self.current(), -1
                reply = await self.device.send(f"{letter} {rev}", query=True)
                if asked != self.current():
                    continue
                if not reply.startswith(prefix):
                    raise ConnectionError("l'app per Mac va aggiornata")
                text = reply.removeprefix(prefix).strip()
                if text:
                    self.live[name] = json.loads(text)
                    rev = self.live[name]["rev"]
                    await self.send({"live": name, "state": self.live[name]})
            except Exception as exc:  # Mac spento o app chiusa: si riprova con calma
                if self.live[name]["on"]:
                    print(f"{name}:", exc, flush=True)
                    self.live[name] = {"on": False}
                    await self.send({"live": name, "state": self.live[name]})
                rev = -1
                await asyncio.sleep(2)

    async def watch_thumbs(self):
        """In onda ogni secondo, anteprima ogni due; solo con il profilo OBS su un display."""
        turn = 0
        while True:
            await asyncio.sleep(1)
            turn += 1
            obs = self.obs.state
            pages, sheets = self.view()
            shown = {k.get("value") for k in sheets[self.sheet].values()}
            if not (self.clients and obs["online"] and self.store.config["obs_thumbs"]):
                continue
            try:
                if "scene:" + obs["scene"] in shown:
                    await self.obs.thumb(obs["scene"])
                if turn % 2 and obs["preview"] != obs["scene"] and "scene:" + obs["preview"] in shown:
                    await self.obs.thumb(obs["preview"])
            except (ConnectionError, RuntimeError):
                pass  # OBS chiuso: si riprova al prossimo giro

    async def answer_stream(self, yes):
        """Risposta a "Avviare/fermare la diretta?"."""
        command, self.confirm, self.error = self.confirm, "", ""
        if yes and command:
            try:
                if command.startswith("wirecast "):
                    await self.device.send("Z " + command[9:])
                else:
                    await self.obs.request(command)
            except ConnectionError as exc:
                self.error = str(exc)
        await self.broadcast()

    def is_web(self):
        return self.on_mac() and TEMPLATES.get(self.store.doc["active"], {}).get("web", False)

    def in_background(self):
        """Vero se il programma del profilo in uso non e' in primo piano."""
        app = self.linked().get(self.store.doc["active"])
        return bool(app) and self.apps["status"] == "ok" and self.apps["front"] != app

    async def refresh_apps(self):
        """Chiede al Mac quale programma e' in primo piano. Vero se qualcosa e' cambiato."""
        computer = self.current()
        before, asked, unknown = (self.apps, self.ask, self.unknown, self.via), sorted({*self.linked().values(), *(BROWSERS if self.is_web() else [])}), {}
        apps = {"status": "none", "front": "", "running": []}
        if asked:
            try:
                reply = ""
                if self.no_apps is None or self.no_apps != self.device.nonce:
                    # "A" da solo: la S3 risponde ERR e non riceve l'elenco, troppo lungo per lei.
                    reply = await self.device.send("A", query=True)
                    self.no_apps = None if reply.startswith("OK APP") else self.device.nonce
                if self.no_apps is None:
                    reply = await self.device.send("A " + ",".join(asked), query=True)
                    front, _, running = reply.removeprefix("OK APP ").partition(" ")
                    apps = {"status": "ok", "front": "" if front == "-" else front,
                            "running": [r for r in running.split(",") if r]}
                    if front == "-":
                        unknown = await self.ask_front()
            except ConnectionError:
                apps["status"] = "offline" if self.no_apps is None else "none"
        if computer != self.current():  # la risposta e' del computer di prima
            self.no_apps = None
            return False
        self.apps, self.unknown = apps, unknown
        if not self.in_background():
            self.ask = False
        self.via = self.device.via
        return (self.apps, self.ask, self.unknown, self.via) != before

    async def ask_front(self):
        """Programma davanti, quando non e' di nessun profilo e l'utente non ha detto "Mai"."""
        reply = await self.device.send("W", query=True)  # un'app per Mac vecchia risponde ERR
        pid, _, name = reply.removeprefix("OK FRONT ").partition(" ")
        if not reply.startswith("OK FRONT ") or not name.strip() or not re.fullmatch(r"[A-Za-z0-9.-]{3,100}", pid) \
                or pid in self.store.config.get("no_profile", []):
            return {}
        return {"id": pid, "name": name.strip()[:30]}

    async def new_profile(self, app, never, model="comuni"):
        """Risposta a "Creare un profilo per ...?". Vale solo per il programma mostrato."""
        name, self.error = self.unknown.get("name") if self.unknown.get("id") == app else "", ""
        if not name:
            raise ValueError("Il programma davanti è cambiato: riprova")
        if never:
            self.store.config["no_profile"] = [*self.store.config.get("no_profile", []), app][-100:]
            self.store.save_config()
        else:
            doc = self.store.doc
            pid = "app-" + re.sub(r"[^a-z0-9]+", "-", app.lower())
            self.store.set_profiles({**doc, "active": pid, "profiles": {**doc["profiles"], pid: model_profile(name, app, model)}})
            self.apps = {**self.apps, "front": app, "running": [*self.apps["running"], app]}
        self.unknown = {}
        await self.broadcast()

    async def watch_apps(self):
        while True:
            try:
                if await self.refresh_apps():
                    self.error = ""
                    await self.broadcast()
            except Exception as exc:  # il controllo non deve fermare la pulsantiera
                print("Programma attivo:", exc)
            await asyncio.sleep(5 if self.apps["status"] == "offline" else 1)

    async def bring(self, app):
        """Porta davanti un programma gia' aperto e controlla che ci sia arrivato: altrimenti il tasto non parte."""
        await self.device.send("O " + app)
        for _ in range(20):  # fino a 3 secondi
            await asyncio.sleep(0.15)
            if await self.front() == app:
                await asyncio.sleep(0.1)  # il tempo di riprendere la tastiera
                return
        raise ConnectionError("Il programma non è passato davanti: il tasto non è partito")

    async def answer(self, yes, always=False):
        """Risposta a "Aprire il programma?". Con "sempre" da qui in poi passa da solo, e parte il tasto appena premuto."""
        waiting, self.waiting = self.ask and self.waiting, None
        self.ask, self.error = False, ""
        if yes and always:
            self.store.config["away"] = "switch"
            self.store.save_config()
            if waiting and time.monotonic() - waiting[0] < 60:
                return await self.trigger(*waiting[1:])
        app = self.linked().get(self.store.doc["active"])
        if yes and app:
            try:
                await self.device.send("O " + app)
            except ConnectionError as exc:
                self.error = str(exc)
        await self.broadcast()

    def strip(self, pages):
        """Tasti rapidi della touch bar: della pagina, altrimenti della prima, altrimenti i tasti fisici."""
        keys = {s: pages[self.page]["keys"].get(s) or pages[0]["keys"].get(s) for s in BAR_SLOTS}
        keys = {s: k for s, k in keys.items() if k}
        return keys or {s: k for s in ("k1", "k2", "k3", "k4", "k5") if (k := pages[self.page]["keys"].get(s) or pages[0]["keys"].get(s))}

    def hinted(self, keys):
        """Aggiunge a ogni tasto la scorciatoia che partira' davvero; "off" se sul computer in uso non funziona."""
        out = {}
        for slot, key in keys.items():
            out[slot] = key
            if self.refusal(self.store.doc["active"], slot, key):
                out[slot] = {**key, "off": True}
            elif key.get("type") == "shortcut":
                try:
                    out[slot] = {**key, "hint": self.shortcut(self.store.doc["active"], key.get("value", ""))}
                except ValueError:
                    pass  # esiste solo sull'altro computer
        return out

    def state(self):
        cfg = self.store.config
        pages, sheets = self.view()
        return {"doc": self.store.doc, "obs": self.obs.state, "device": self.device.online, "via": self.device.via,
                "error": self.error, "ask": self.ask, "confirm": self.confirm,
                "view": {"pages": [{f: p.get(f) for f in ("name", "icon", "mixer")} for p in pages], "page": self.page,
                         "sheet": self.sheet, "sheets": len(sheets), "keys": self.hinted(sheets[self.sheet]), "strip": self.hinted(self.strip(pages))},
                "macro": self.macro, "icons": self.store.icons,
                "tbar": self.tbar, "live": self.live, "apps": self.apps, "linked": self.linked(),
                "in_browser": self.is_web() and self.apps["front"] in BROWSERS,
                "unknown": {**self.unknown, **({"ready": True} if ready_for(self.unknown.get("id")) else {})}, "app_names": {**{app: self.store.doc["profiles"][pid]["name"] for pid, app in self.linked().items()}, **{t["app"]: t["name"] for t in TEMPLATES.values() if "app" in t}}, "profile_icons": {pid: icon for pid, p in self.store.doc["profiles"].items() if (icon := profile_icon(pid, p))}, "version": VERSION, "library": self.library,
                "settings": {k: cfg[k] for k in ("platform", "layout", "link", "bar", "bar_style", "away", "hints", "updates", "terminal", "device_host", "obs_host", "obs_port", "obs_thumbs",
                                                 "pc_link", "pc_name", "pc_host", "pc_platform", "pc_layout")} | {"computers": [{k: v for k, v in c.items() if k != "bt_address"} for c in computers.listed(cfg)]},
                "entry": {k: self.entry[k] for k in ("code", "ip")} if self.asking_entry() else None,
                "bluetooth": self.pairing.state if self.pairing else None,
                "models": {k: name for k, (name, _) in MODELS.items()}, "ready": {f"pronto-{pid}": t["name"] for pid, t in TEMPLATES.items() if not t.get("default", True)},
                "windows": {pid: self.support(pid) for pid in self.store.doc["profiles"]} if cfg["platform"] == "mac" else {},
                "can_power": can_power(), "system": sistema.read() if can_power() else None, "bash": can_bash(self.store), "update": self.updates.state(can_update()), "computer": {"id": self.current(), "name": computers.find(cfg, self.current())["name"]}, "computers": {"target": cfg["target"], "current": self.current(), "seen": self.seen,
                              "list": [{k: c[k] for k in ("id", "name", "kind", "platform")} for c in computers.listed(cfg)]} if len(computers.listed(cfg)) > 1 else None}

    async def broadcast(self):
        for ws in list(self.clients):
            try:
                await ws.send_json(self.state())
            except (ConnectionError, RuntimeError):
                self.clients.discard(ws)

    def generic(self, slot, key):
        """Tasto fisico o rapido uguale a quello del profilo Base (Copia, Incolla...): vale in ogni programma."""
        base = self.store.doc["profiles"].get("base", {}).get("keys", {})
        like = [base.get(s, {}) for s in (BAR_SLOTS if slot in BAR_SLOTS else [slot])]  # sulla barra il posto cambia
        return not slot.isdigit() and any(all(b.get(f) == key.get(f) for f in ("type", "value", "steps")) for b in like)

    async def from_mac(self, client):
        """Il tocco arriva dal Mac che si comanda? Allora davanti c'e' il browser solo perche' ci si e' cliccato."""
        return await self.device.owns(client)

    async def trigger(self, slot, at=None, client=""):
        """at = [profilo, pagina, schermata] visti da chi preme: se intanto sono cambiati il tocco non vale."""
        if self.stop_macro():  # mentre una macro lavora, qualsiasi tasto la ferma
            return
        pages, sheets = self.view()
        if at and at != [self.store.doc["active"], self.page, self.sheet]:
            return
        if self.knob and slot.startswith("enc_"):
            self.error = ""
            try:
                await self.turn_knob(slot)
            except (ConnectionError, ValueError) as exc:
                self.error = str(exc)
                await self.broadcast()
            return
        doc = self.store.doc
        key = sheets[self.sheet].get(slot) if slot.isdigit() else \
            pages[self.page]["keys"].get(slot) or pages[0]["keys"].get(slot)
        if not key:
            return
        kind, value, layout = key["type"], key.get("value", ""), self.store.config["layout" if self.store.config["target"] == "mac" else "pc_layout"]
        self.error = self.refusal(doc["active"], slot, key)
        if self.error:  # tasto spento: nessun invio, nemmeno i primi passi di una macro
            await self.broadcast()
            return
        app, switch, computer = self.linked().get(doc["active"]), self.store.config["away"] == "switch", self.current()
        # Copia, Incolla...: valgono nel programma davanti, tranne quando davanti c'e' il browser da cui si preme.
        if kind in ("shortcut", "text", "macro") and app and (not self.generic(slot, key) or switch and await self.from_mac(client)):
            await self.refresh_apps()
            if self.in_background():  # la scorciatoia finirebbe nel programma sbagliato
                generic = self.generic(slot, key)
                if switch and app in self.apps["running"] and not (generic and await self.front() not in BROWSERS):
                    try:
                        await self.bring(app)
                    except ConnectionError as exc:
                        self.error = str(exc)
                        return await self.broadcast()
                    if self.store.doc["active"] != doc["active"]:
                        return  # nell'attesa e' cambiato tutto
                elif not generic:
                    self.ask, self.waiting = True, (time.monotonic(), slot, at)
                    await self.broadcast()
                    return
        if kind in ("shortcut", "text", "macro") and not self.generic(slot, key) and self.is_web():
            await self.refresh_apps()
            if self.apps["status"] == "ok" and self.apps["front"] not in BROWSERS:
                self.error = "Porta davanti il browser con la riunione"
                await self.broadcast()
                return
        if computer != self.current():  # cambiato durante i controlli: il tasto era per l'altro
            return
        try:
            if kind == "macro" and self.macro:
                pass  # due tocchi insieme: ne parte una sola
            elif kind == "macro":
                self.start_macro(key)
            else:
                await self.perform(kind, value, layout)
        except (ConnectionError, ValueError) as exc:
            self.error = str(exc)
        await self.broadcast()

    async def front(self):
        """Programma davanti sul Mac, oppure None se non si puo' sapere (S3, C3, app vecchia)."""
        if not self.on_mac() or self.no_apps is not None:
            return None
        reply = await self.device.send("W", query=True)
        return reply.removeprefix("OK FRONT ").partition(" ")[0] if reply.startswith("OK FRONT ") else None

    def start_macro(self, key):
        self.macro_stop = asyncio.Event()
        self.macro = {"label": key.get("label") or "Macro", "step": 0, "total": len(key["steps"])}
        self.macro_task = asyncio.create_task(self.play_macro(key["steps"], self.macro_stop))

    def stop_macro(self):
        """Vero se c'era una macro in corso: si ferma prima del passo successivo."""
        if self.macro:
            self.macro_stop.set()
        return bool(self.macro)

    async def pause(self, stop, seconds):
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop.wait(), seconds)
            raise InterruptedError("Macro fermata")

    async def play_macro(self, steps, stop):
        """Un passo alla volta. Prima di ogni tasto controlla che davanti ci sia ancora il programma giusto."""
        number, pid, target = 0, self.store.doc["active"], self.current()
        try:
            expected = await self.front()
            for number, step in enumerate(steps, 1):
                kind, value = step["type"], step.get("value", "")
                self.macro["step"] = number
                await self.broadcast()
                if number > 1:
                    await self.pause(stop, MACRO_GAP)
                if self.current() != target:
                    raise ConnectionError("è cambiato il computer")
                if kind == "wait":
                    await self.pause(stop, int(value) / 1000)
                elif kind == "app":
                    if not self.on_mac():
                        raise ValueError("i programmi si aprono solo sul Mac")
                    await self.device.send("O " + value)
                    for _ in range(50):  # fino a 10 secondi
                        await self.pause(stop, 0.2)
                        expected = await self.front()
                        if expected in (value, None):
                            break
                    else:
                        raise ConnectionError("il programma non si è aperto")
                elif kind in ("shortcut", "text"):
                    layout = self.store.config["layout" if self.store.config["target"] == "mac" else "pc_layout"]
                    chords = [parse_shortcut(self.shortcut(pid, value), layout)] if kind == "shortcut" else text_to_chords(value, layout)
                    for i, chord in enumerate(chords):
                        if stop.is_set():
                            raise InterruptedError("Macro fermata")
                        if i % 20 == 0 and expected and await self.front() not in (expected, None):
                            raise ConnectionError("è cambiato il programma davanti")
                        await self.device.chord(chord)
                else:
                    await self.perform(kind, value, "")
            self.error = ""
        except InterruptedError as exc:
            self.error = f"{exc} al passo {number}"
        except (ConnectionError, ValueError) as exc:
            self.error = f"Macro interrotta al passo {number}: {exc}"
        finally:
            self.macro = None
            await self.broadcast()
            self.error = ""

    async def wirecast_shot(self, number):
        """Inquadratura numero N del livello che ne ha di piu', lo stesso con cui si apre la Regia."""
        state = {}
        for turn in range(8):  # la prima domanda fa rileggere Wirecast all'app, se nessuno lo stava guardando
            reply = await self.device.send("Y -1", query=True)
            state = json.loads(reply.removeprefix("OK WIRECAST").strip() or "{}") if reply.startswith("OK WIRECAST") else {}
            if state.get("s", {}).get("layers") and (turn > 1 or self.live["wirecast"].get("rev") == state.get("rev")):
                break
            await asyncio.sleep(0.3)
        if not state.get("on"):
            raise ConnectionError("Wirecast non è aperto")
        layers = state.get("s", {}).get("layers") or []
        if not layers:
            raise ConnectionError(state.get("s", {}).get("err") or "Wirecast non ha documenti aperti")
        best = max(range(len(layers)), key=lambda i: len(layers[i]["shots"]))  # a parita' il primo
        if number > len(layers[best]["shots"]):
            raise ValueError(f"In Wirecast non c'è l'inquadratura {number}")
        return f"shot {best + 1} {layers[best]['shots'][number - 1][0]}"

    async def perform(self, kind, value, layout):
        """Esegue un'azione semplice: la usano i tasti e i passi delle macro."""
        doc, pages = self.store.doc, self.view()[0]
        if kind == "shortcut":
            await self.device.chord(parse_shortcut(self.shortcut(doc["active"], value), layout))
        elif kind == "text":
            for chord in text_to_chords(value, layout):
                await self.device.chord(chord)
        elif kind == "media":
            await self.device.media(MEDIA[value])
        elif kind == "profile":
            self.store.set_profiles({**doc, "active": value})
        elif kind == "wirecast" and not self.on_mac():
            await self.device.chord(parse_shortcut(WIRECAST_KEYS[value], layout))
        elif kind == "wirecast":
            if value.startswith("live"):  # la diretta chiede sempre conferma
                self.confirm = "wirecast " + value
            else:
                await self.device.send("Z " + (await self.wirecast_shot(int(value[5:])) if value.startswith("shot") else value))
        elif kind == "obs":
            action, _, target = value.partition(":")
            if action == "scene":
                # In modalita' Studio il tocco prepara l'anteprima, "Manda in onda" fa il passaggio.
                kind = "SetCurrentPreviewScene" if self.obs.state["preview"] else "SetCurrentProgramScene"
                await self.obs.request(kind, {"sceneName": target})
            elif action == "transition":
                await self.obs.request("TriggerStudioModeTransition")
            elif action == "mixer":
                found = [i for i, p in enumerate(pages) if p.get("mixer") in ("obs", "logic-mixer")]
                if not found:
                    raise ValueError("Il mixer è disponibile nei profili OBS (collegato) e Logic")
                self.page, self.sheet = found[0], 0
            elif action == "pause":
                await self.obs.request("ToggleRecordPause")
            elif action == "studio":
                await self.obs.request("SetStudioModeEnabled", {"studioModeEnabled": not self.obs.state["preview"]})
            elif action in ("volup", "voldown"):
                await self.obs.step_volume(target, 2 if action == "volup" else -2)
            elif action == "record":
                await self.obs.request("ToggleRecord")
            elif action == "stream":
                if not self.obs.state["online"]:
                    raise ConnectionError("OBS non collegato")
                # Comando esplicito: se intanto la diretta cambia stato, il Si' non fa il contrario.
                self.confirm = "StopStream" if self.obs.state["streaming"] else "StartStream"
            elif action == "mute":
                await self.obs.request("ToggleInputMute", {"inputName": target})


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def enter(deck, request, response):
    """Ricorda questo browser. Su disco va solo l'impronta del cookie."""
    token = secrets.token_urlsafe(32)
    deck.sessions[digest(token)] = time.time() + SESSION_DAYS * 86400
    deck.sessions = dict(sorted(deck.sessions.items(), key=lambda s: -s[1])[:20])
    save(deck.store.sessions_path, deck.sessions)
    response.set_cookie(cookie_name(request), token, httponly=True, secure=request["https"], samesite="Strict", max_age=SESSION_DAYS * 86400)
    return response


async def signed(deck, request):
    """Richiesta dell'app per Mac firmata con il token: vale 2 minuti, una volta sola, per quel contenuto."""
    when, once, sign = (request.headers.get("X-BeCockpit", "").split(" ") + ["", "", ""])[:3]
    if not re.fullmatch(r"\d{1,12}", when) or not re.fullmatch(r"[A-Za-z0-9-]{16,64}", once) or abs(time.time() - int(when)) > 120:
        return False
    body = hashlib.sha256(await request.read()).hexdigest()
    text = f"api {when} {once} {request.method} {request.path_qs} {body}"
    expected = hmac.new(deck.store.config["device_token"].encode(), text.encode(), "sha256").hexdigest()
    if not hmac.compare_digest(expected.encode(), sign.encode(errors="replace")) or once in deck.links:
        return False
    deck.links = {**{k: v for k, v in deck.links.items() if v > time.time() - 300}, once: time.time()}
    return True


async def caller(request):
    """Chi chiama, e se il suo tratto di rete e' cifrato. Dietro HTTPS (Caddy) tutti arrivano dallo stesso indirizzo,
    spesso da localhost: chi passa di li' non e' mai il display, o entrerebbe senza PIN."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded is None:
        return request.remote, False
    trusted, proxy = request.remote in LOCAL, os.environ.get("BECOCKPIT_PROXY")
    if not trusted and proxy:  # in Docker il proxy e' un altro container
        try:
            found = await asyncio.get_running_loop().getaddrinfo(proxy, None)
            trusted = request.remote in {address[4][0] for address in found}
        except OSError:
            pass
    if not trusted:
        return request.remote, False
    last = forwarded.split(",")[-1].strip()
    try:
        local = ipaddress.ip_address(last).is_loopback
    except ValueError:
        local = True
    return "proxy" if local else last, request.headers.get("X-Forwarded-Proto") == "https"


def cookie_name(request):
    """Con HTTPS un cookie a parte, che il browser non manda mai in chiaro."""
    return "__Host-deck" if request["https"] else "deck"


def authorized(deck, request):
    return request["client"] in LOCAL or deck.sessions.get(digest(request.cookies.get(cookie_name(request), "")), 0) > time.time()


@web.middleware
async def guard(request, handler):
    deck = request.app["deck"]
    request["client"], request["https"] = await caller(request)
    if not allowed_host(request.host):
        raise web.HTTPForbidden(text="host non ammesso")
    origin = request.headers.get("Origin")
    if origin and origin.split("://", 1)[-1] != request.host:
        raise web.HTTPForbidden(text="origine non ammessa")
    if request.method in ("POST", "PUT") and request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType()
    if request.path in ("/api/login", "/api/entry") and (request.content_length is None or request.content_length > 4096):
        raise web.HTTPRequestEntityTooLarge(max_size=4096, actual_size=request.content_length or 0)
    protected = request.path.startswith("/api/") or request.path == "/ws"
    if protected and request.path not in ("/api/login", "/api/entry") and not authorized(deck, request) and not await signed(deck, request):
        raise web.HTTPUnauthorized(text="serve il PIN")
    try:
        response = await handler(request)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return web.json_response({"error": str(exc)}, status=400)
    if not response.prepared:
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


async def login(request):
    deck = request.app["deck"]
    count, since = deck.failures.get(request["client"], (0, 0))
    if count >= 5 and time.monotonic() - since < 300:
        return web.json_response({"error": "troppi tentativi, riprova fra 5 minuti"}, status=429)
    pin = str((await request.json()).get("pin", ""))
    if not hmac.compare_digest(pin.encode(), deck.store.config["pin"].encode()):
        count = count + 1 if time.monotonic() - since < 300 else 1
        deck.failures[request["client"]] = (count, time.monotonic())
        return web.json_response({"error": "PIN errato"}, status=401)
    deck.failures.pop(request["client"], None)
    return enter(deck, request, web.json_response({"ok": True}))


async def link_login(request):
    """Entrata dall'app per Mac: collegamento firmato con il token, valido 2 minuti e una volta sola."""
    deck, now = request.app["deck"], time.time()
    when, once, sign = (request.query.get(k, "") for k in ("t", "n", "m"))
    expected = hmac.new(deck.store.config["device_token"].encode(), f"login {when} {once}".encode(), "sha256").hexdigest()
    deck.links = {k: v for k, v in deck.links.items() if v > now - 300}
    page = '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/"><title>BeCockpit</title>'
    response = web.Response(text=page, content_type="text/html", headers={"Referrer-Policy": "no-referrer"})
    if not hmac.compare_digest(expected.encode(), sign.encode()) or not when.isdigit() or abs(now - int(when)) > 120 or once in deck.links:
        return response  # non valido: la pagina chiede il PIN
    deck.links[once] = now
    return enter(deck, request, response)


async def ask_entry(request):
    """Un dispositivo chiede di entrare: decide chi e' davanti al display. Senza "secret" apre la richiesta, poi la segue."""
    deck, now = request.app["deck"], time.monotonic()
    secret, entry = (await request.json()).get("secret"), deck.entry
    if secret is None:
        if now - deck.refused.get(request["client"], -999) < 60:
            return web.json_response({"error": "Richiesta rifiutata: riprova fra un minuto"}, status=429)
        if deck.asking_entry() and entry["ip"] != request["client"]:
            return web.json_response({"error": "Un altro dispositivo sta già chiedendo: riprova fra poco"}, status=429)
        if deck.asking_entry() and now - entry["until"] + 60 < 5:
            return web.json_response({"error": "Aspetta qualche secondo"}, status=429)
        deck.entry = {"secret": secrets.token_urlsafe(32), "code": f"{secrets.randbelow(100):02d}", "ip": request["client"],
                      "until": now + 60, "yes": None}
        await deck.broadcast()
        loop = asyncio.get_running_loop()
        loop.call_later(60.5, lambda: loop.create_task(deck.broadcast()))  # scaduta: sparisce dal display
        return web.json_response({"secret": deck.entry["secret"], "code": deck.entry["code"]})
    if not entry or not hmac.compare_digest(str(secret).encode(), entry["secret"].encode()):
        return web.json_response({"error": "Richiesta scaduta"}, status=410)
    if deck.asking_entry():
        return web.json_response({"wait": True})
    deck.entry = None
    if entry["yes"]:
        return enter(deck, request, web.json_response({"ok": True}))
    return web.json_response({"error": "Richiesta rifiutata" if entry["yes"] is False else "Nessuna risposta dal display"}, status=410)


async def answer_entry(request):
    """Risposta dal display; "code" evita di accettare una richiesta diversa da quella vista."""
    deck, body = request.app["deck"], await request.json()
    if request["client"] not in LOCAL:
        raise web.HTTPForbidden(text="solo dal display")
    if not deck.asking_entry() or body.get("code") != deck.entry["code"] or body.get("ip") != deck.entry["ip"]:
        raise ValueError("richiesta scaduta")
    deck.entry["yes"] = body.get("yes") is True
    deck.entry["until"] = time.monotonic() + 60
    if not deck.entry["yes"]:
        deck.refused = {**{k: v for k, v in deck.refused.items() if time.monotonic() - v < 60}, deck.entry["ip"]: time.monotonic()}
    await deck.broadcast()
    return web.json_response({"ok": True})


async def show_pin(request):
    """Il PIN si vede solo sul display del Raspberry."""
    if request["client"] not in LOCAL:
        raise web.HTTPForbidden(text="solo dal display")
    secure = os.environ.get("BECOCKPIT_HTTPS")
    address = f"https://{secure}" if secure else f"http://{socket.gethostname()}.local:{request.url.port}"
    return web.json_response({"pin": request.app["deck"].store.config["pin"], "address": address})


async def get_state(request):
    return web.json_response(request.app["deck"].state())


async def press(request):
    deck = request.app["deck"]
    body = await request.json()
    await deck.trigger(str(body["slot"]), body.get("at"), request["client"])
    return web.json_response({"error": deck.error})


async def put_profiles(request):
    deck = request.app["deck"]
    deck.store.set_profiles(await request.json())
    await deck.broadcast()
    return web.json_response({"ok": True})


async def get_icon(request):
    """Il nome dipende dal contenuto: il browser puo' tenerla per sempre."""
    path = request.app["deck"].store.icon_path(request.match_info["icon"])
    return web.Response(body=path.read_bytes(), content_type="image/png",
                        headers={"Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"})


async def get_icons(request):
    return web.json_response({"icons": request.app["deck"].store.icon_data()})


async def change_icons(request):
    """{"name", "data"} aggiunge una PNG in base64; {"remove": icona} la toglie."""
    deck, body = request.app["deck"], await request.json()
    icon = deck.store.remove_icon(body["remove"]) if "remove" in body else deck.store.add_icon(body.get("name", ""), body["data"])
    await deck.broadcast()
    return web.json_response({"icon": icon})


async def get_backups(request):
    return web.json_response({"backups": request.app["deck"].store.backups()})


async def export_profiles(request):
    return web.json_response(request.app["deck"].store.export(request.query.get("profile")))


async def load_backup(request):
    """{"restore": copia} oppure {"file": contenuto, "replace": sì/no}."""
    deck, body = request.app["deck"], await request.json()
    if "restore" in body:
        deck.store.restore(body["restore"])
    else:
        deck.store.load_file(body["file"], body.get("replace") is True)
    await deck.broadcast()
    return web.json_response({"ok": True})


async def put_settings(request):
    deck = request.app["deck"]
    body = await request.json()
    cfg = dict(deck.store.config)
    if cfg.get("computers") or "computers" in body:  # con l'elenco i campi di un computer solo non valgono piu'
        body = {k: v for k, v in body.items() if k not in ("device_host", "layout") and not k.startswith("pc_")}
    if body.get("platform") in ("mac", "win"):
        cfg["platform"] = body["platform"]
    if body.get("layout") in ("it", "us"):
        cfg["layout"] = body["layout"]
    if body.get("pc_link") in ("", "s3", "c3"):
        cfg["pc_link"] = body["pc_link"]
    if body.get("pc_platform") in ("mac", "win"):
        cfg["pc_platform"] = body["pc_platform"]
    if body.get("pc_layout") in ("it", "us"):
        cfg["pc_layout"] = body["pc_layout"]
    if "pc_name" in body:
        cfg["pc_name"] = str(body["pc_name"]).strip()[:8] or "PC"
    if not cfg["pc_link"]:
        cfg["target"] = "mac"
    if "computers" in body:
        used, cfg["computers"] = computers.current(cfg), computers.clean(body["computers"], cfg)
        computers.choose(cfg, used if computers.find(cfg, used) else cfg["computers"][0]["id"])
    for name in ("device_host", "obs_host", "pc_host"):
        if name in body:
            cfg[name] = str(body[name]).strip()[:100]
    if body.get("bar") in ("bottom", "top"):
        cfg["bar"] = body["bar"]
    if body.get("bar_style") in ("touch", "dock"):
        cfg["bar_style"] = body["bar_style"]
    if body.get("away") in ("ask", "switch"):
        cfg["away"] = body["away"]
    if isinstance(body.get("hints"), bool):
        cfg["hints"] = body["hints"]
    if body.get("link") in ("auto", "net", "ble"):
        cfg["link"] = body["link"]
    if isinstance(body.get("terminal"), bool):
        cfg["terminal"] = body["terminal"]
    if isinstance(body.get("updates"), bool):
        cfg["updates"] = body["updates"]
    if isinstance(body.get("obs_thumbs"), bool):
        cfg["obs_thumbs"] = body["obs_thumbs"]
    if "obs_port" in body:
        cfg["obs_port"] = int(body["obs_port"])
    if body.get("obs_password"):
        cfg["obs_password"] = str(body["obs_password"])[:200]
    deck.store.config = cfg
    deck.store.save_config()
    deck.device.close()
    deck.device.chosen()
    deck.seen, deck.last_seen, deck.no_apps = {}, time.monotonic(), None
    await deck.obs.restart()
    await deck.broadcast()
    return web.json_response({"ok": True})


async def write_text(request):
    body = await request.json()
    try:
        await request.app["deck"].write(body.get("text"), body.get("target"))
    except ConnectionError as exc:
        return web.json_response({"error": str(exc)})
    return web.json_response({"ok": True})


async def use_computer(request):
    await request.app["deck"].use((await request.json()).get("target"))
    return web.json_response({"ok": True})


async def test_device(request):
    deck = request.app["deck"]
    try:
        await deck.device.send("PING")
        deck.error = ""
    except ConnectionError as exc:
        deck.error = str(exc)
    await deck.broadcast()
    return web.json_response({"error": deck.error})


async def c3_action(request):
    """Abbinamento della tastiera C3: il codice si mostra sul display e si scrive sul computer."""
    commands = {"status": "STATUS", "pair": "PAIR", "forget": "FORGET", "on": "ON", "off": "OFF"}
    command = commands.get((await request.json()).get("action"))
    if not command:
        raise ValueError("azione non valida")
    try:
        return web.json_response({"reply": await request.app["deck"].device.c3.ask(command)})
    except ConnectionError as exc:
        return web.json_response({"error": str(exc)})


async def bluetooth(request):
    """Abbinamento Bluetooth con un Mac: {"action", "id"}. Il numero da confrontare arriva nello stato, ai display."""
    deck, body = request.app["deck"], await request.json()
    action, pairing, cfg = body.get("action"), deck.pairing, deck.store.config
    if not pairing:
        raise ValueError("Il Bluetooth con i Mac c'è solo sul Raspberry")
    import abbina
    import bt
    macs = {c["id"]: c for c in computers.listed(cfg) if c["kind"] == "app"}
    if action == "answer":
        pairing.answer(body.get("yes") is True)
    elif action == "cancel":
        pairing.cancel()
    elif action == "close":
        pairing.close()
        await deck.broadcast()
    elif action != "status":
        item = macs.get(body.get("id"))
        if not item or action not in ("pair", "find", "forget"):
            raise ValueError("Scegli un Mac con l'app BeCockpit")
        if pairing.busy:
            raise ValueError("C'è già un abbinamento in corso")
        address, opened = item.get("bt_address", ""), False
        if action == "forget":
            if address:
                await asyncio.to_thread(abbina.forget, address)
                if deck.device.radio.address == address:
                    deck.device.ble.close()
                    await deck.device.radio.stop()
        else:
            try:  # l'indirizzo lo dice il Mac, via rete; poi apre le sue impostazioni Bluetooth, o non si farebbe vedere
                link = deck.device.device(item["id"])
                found = re.fullmatch(r"OK BT ((?:[0-9A-F]{2}:){5}[0-9A-F]{2})", await link.send("V", query=True))
                if found:
                    address = found[1]
                    if computers.remember_bluetooth(cfg, item["id"], address):
                        deck.store.save_config()
                if action == "find" or not await asyncio.to_thread(bt.bonded, address):
                    opened = await link.send("S", query=True) == "OK"
            except ConnectionError:
                pass
            if not address:
                raise ValueError(f"{item['name']} non risponde: la prima volta serve la rete, con l'app BeCockpit aperta e il Bluetooth acceso")
            if action == "pair" and await asyncio.to_thread(bt.bonded, address):
                raise ValueError(f"{item['name']} è già abbinato. Se non si collega, dimentica l'abbinamento e rifallo")
            pairing.start(item["id"], item["name"], address, "Cerco il Mac. " + (
                "Ho aperto le sue impostazioni Bluetooth: lasciale aperte." if opened else "Sul Mac apri Impostazioni di Sistema > Bluetooth e lascialo aperto."), action == "find")
    bonds = {cid: bool(c.get("bt_address")) and await asyncio.to_thread(bt.bonded, c["bt_address"]) for cid, c in macs.items()} if action == "status" else {}
    return web.json_response({"bonds": bonds, "state": pairing.state})


async def https_name(request):
    """L'app per Mac chiede se c'e' un indirizzo HTTPS (la sua finestra usa quello, se il Mac lo riconosce) e dove gira il
    programma, per distinguere un Cockpit dall'altro nell'elenco."""
    kind = "raspberry" if can_power() else "docker" if os.environ.get("BECOCKPIT_CONTAINER") else ""
    return web.json_response({"name": os.environ.get("BECOCKPIT_HTTPS", ""), "kind": kind})


async def answer_app(request):
    deck = request.app["deck"]
    body = await request.json()
    await deck.answer(body.get("open") is True, body.get("always") is True)
    return web.json_response({"error": deck.error})


async def new_profile(request):
    deck = request.app["deck"]
    body = await request.json()
    await deck.new_profile(str(body["id"]), body.get("never") is True, str(body.get("model", "comuni")))
    return web.json_response({"ok": True})


async def get_models(request):
    """I modelli completi, per creare un profilo dal configuratore."""
    return web.json_response({**{k: model_profile("Nuovo profilo", "", k) for k in MODELS}, **ready_profiles()})


# Comandi fissi: dal browser arriva solo il nome. In install.sh il permesso vale soltanto per questi tre.
POWER = {"restart": ("restart", "becockpit"), "reboot": ("reboot",), "poweroff": ("poweroff",)}


def can_power():
    """Solo quando gira come servizio sul Raspberry: non in Docker ne' avviato a mano."""
    return bool(os.environ.get("INVOCATION_ID")) and Path("/run/systemd/system").exists()


def can_bash(store):
    return bool(shell) and can_power() and shell.enabled(store.config_path.parent)


def can_update():
    """Sul Raspberry, o in un container avviato da container.py: altrove si vede solo l'avviso."""
    return can_power() or bool(os.environ.get("BECOCKPIT_CONTAINER")) and os.access(Path(__file__).parent.parent, os.W_OK)


async def systemctl(*args):
    """--no-block: il comando resta in coda anche se questo programma viene fermato."""
    run = await asyncio.create_subprocess_exec("sudo", "-n", "/usr/bin/systemctl", "--no-block", *args,
                                               stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    return await asyncio.wait_for(run.wait(), 10)


async def power(request):
    action = (await request.json())["action"]
    if not isinstance(action, str) or action not in POWER:
        raise ValueError("comando sconosciuto")
    if not can_power():
        raise ValueError("Si può fare solo sul Raspberry")
    if sistema.busy():
        raise ValueError("Il sistema si sta aggiornando: aspetta che finisca")
    print("Richiesto:", action)
    if await systemctl(*POWER[action]) > 0:  # negativo = fermato insieme alla pulsantiera: il riavvio e' partito
        raise ValueError("Il Raspberry non lo permette: esegui di nuovo install.sh")
    return web.json_response({"ok": True})


async def get_system(request):
    return web.json_response({"system": sistema.read() if can_power() else None})


async def system(request):
    """Aggiornamenti di Raspberry Pi OS: {"action": "check" | "install"}. Lavora systemd, qui si avvia soltanto."""
    action = (await request.json())["action"]
    if not isinstance(action, str) or action not in sistema.UNITS:
        raise ValueError("comando sconosciuto")
    if not can_power() or sistema.read() is None:
        raise ValueError("Da preparare una volta sola sul Raspberry: software/sistema/installa.sh")
    print("Aggiornamento del sistema:", action, "da", request["client"], flush=True)
    if await systemctl("start", sistema.UNITS[action]) > 0:
        raise ValueError("Il Raspberry non lo permette: esegui di nuovo software/sistema/installa.sh")
    return web.json_response({"ok": True})


async def use_terminal(request):
    """Terminale web: {"line": comando, "yes": confermato}. Solo dal display o con HTTPS, e solo i comandi di terminal.py."""
    deck, body = request.app["deck"], await request.json()
    if not deck.store.config["terminal"]:
        raise web.HTTPForbidden(text="Terminale spento nelle impostazioni")
    if request["client"] not in LOCAL and not request["https"]:
        raise web.HTTPForbidden(text="Il terminale funziona solo dal display o con HTTPS")
    words, question = terminal.find(body.get("line", ""))
    if question and body.get("yes") is not True:
        return web.json_response({"ask": question})
    if words:
        print("Terminale web:", " ".join(words), "da", request["client"], flush=True)
    return web.json_response({"text": await terminal.run(words, request.transport.get_extra_info("sockname")[1], deck.store.config_path.parent)})


async def use_shell(request):
    """Bash completa: solo se accesa dal Raspberry, dal display o con HTTPS, e solo dalla nostra pagina."""
    if not can_bash(request.app["deck"].store):
        raise web.HTTPNotFound()
    if (request["client"] not in LOCAL and not request["https"]) or not request.headers.get("Origin"):
        raise web.HTTPForbidden(text="Solo dal display o con HTTPS")
    print("Bash web aperta da", request["client"], flush=True)
    try:
        return await shell.session(request)
    finally:
        print("Bash web chiusa da", request["client"], flush=True)


async def update(request):
    """Aggiornamenti: "check" cerca adesso, "install" installa la versione mostrata (Raspberry e Docker)."""
    deck = request.app["deck"]
    body = await request.json()
    updates = deck.updates
    if updates.busy:
        raise ValueError("Aggiornamento già in corso")
    if body.get("action") == "check":
        try:
            await updates.check()
        except Exception:
            raise ValueError("GitHub non risponde: controlla Internet e riprova") from None
        return web.json_response({"latest": updates.found["version"] if updates.found else ""})
    if body.get("action") != "install":
        raise ValueError("comando sconosciuto")
    if not updates.state(can_update())["can"] or body.get("version") != updates.found["version"]:
        raise ValueError("Da qui non si può installare")
    if deck.obs.state.get("streaming") or deck.obs.state.get("recording"):
        raise ValueError("OBS sta registrando o trasmettendo: aggiorna dopo")
    print("Richiesto: aggiornamento alla", updates.found["version"])
    updates.busy = "Preparo l'aggiornamento…"
    updates.task = asyncio.create_task(updates.install())
    return web.json_response({"ok": True})


async def go_page(request):
    body = await request.json()
    await request.app["deck"].go(int(body["page"]), int(body.get("sheet", 0)))
    return web.json_response({"ok": True})


async def obs_action(request):
    """Pulsanti del mixer: solo Muto e Manda in onda."""
    deck = request.app["deck"]
    action, _, name = str((await request.json())["value"]).partition(":")
    deck.error = ""
    try:
        if action == "mute":
            await deck.obs.request("ToggleInputMute", {"inputName": name})
        elif action == "transition":
            await deck.obs.request("TriggerStudioModeTransition")
        else:
            raise ValueError("azione non valida")
    except ConnectionError as exc:
        deck.error = str(exc)
    return web.json_response({"error": deck.error})


async def answer_stream(request):
    deck = request.app["deck"]
    await deck.answer_stream((await request.json()).get("yes") is True)
    return web.json_response({"error": deck.error})


async def websocket(request):
    deck = request.app["deck"]
    ws = web.WebSocketResponse(heartbeat=25)
    await ws.prepare(request)
    deck.clients.add(ws)
    await ws.send_json(deck.state())
    async for msg in ws:
        if msg.type == WSMsgType.ERROR:
            break
        try:
            message = json.loads(msg.data)
        except (ValueError, TypeError):
            continue
        if isinstance(message, dict):
            await deck.from_display(ws, message)
    deck.clients.discard(ws)
    if deck.knob_owner is ws:  # display chiuso: il rotary torna alle sue funzioni
        deck.knob = deck.knob_owner = None
    return ws


async def background(app):
    deck = app["deck"]
    tasks = [asyncio.create_task(deck.obs.run()), asyncio.create_task(deck.watch_apps()),
             asyncio.create_task(deck.watch_computers()),
             asyncio.create_task(deck.watch_thumbs()),
             asyncio.create_task(deck.updates.watch(lambda: deck.store.config["updates"])),
             asyncio.create_task(deck.watch_live("logic", "L")),
             asyncio.create_task(deck.watch_live("blender", "B")),
             asyncio.create_task(deck.watch_live("wirecast", "Y")),
             asyncio.create_task(deck.device.watch_net()), asyncio.create_task(deck.device.watch_ble())]
    app["gpio"] = gpio.start(asyncio.get_running_loop(), deck.trigger)
    yield
    for task in tasks:
        task.cancel()
    if deck.pairing:
        deck.pairing.cancel()
    deck.device.close()


def make_app(data_dir):
    app = web.Application(middlewares=[guard], client_max_size=32 * 1024 * 1024)
    app["deck"] = Deck(data_dir)
    app.add_routes([web.post("/api/login", login), web.get("/entra", link_login), web.get("/api/pin", show_pin),
                    web.post("/api/entry", ask_entry), web.post("/api/entry/answer", answer_entry), web.get("/api/state", get_state),
                    web.post("/api/press", press), web.put("/api/profiles", put_profiles),
                    web.put("/api/settings", put_settings), web.post("/api/test", test_device), web.post("/api/c3", c3_action), web.post("/api/bluetooth", bluetooth), web.get("/https", https_name),
                    web.post("/api/computer", use_computer), web.post("/api/text", write_text),
                    web.post("/api/app", answer_app), web.get("/api/backups", get_backups),
                    web.get("/api/icon/{icon:[0-9a-f]{16}}.png", get_icon), web.get("/api/icons", get_icons), web.post("/api/icons", change_icons),
                    web.get("/api/export", export_profiles), web.post("/api/backups", load_backup),
                    web.post("/api/stream", answer_stream), web.post("/api/obs", obs_action),
                    web.post("/api/page", go_page), web.post("/api/power", power), web.get("/api/system", get_system), web.post("/api/system", system), web.post("/api/terminal", use_terminal), web.get("/api/bash", use_shell), web.post("/api/update", update), web.post("/api/newprofile", new_profile), web.get("/api/models", get_models),
                    web.get("/ws", websocket),
                    web.get("/", lambda r: web.FileResponse(WEB / "index.html")),
                    web.static("/static", WEB)])
    app.cleanup_ctx.append(background)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--data", default=str(Path(__file__).parent.parent / "data"))
    args = parser.parse_args()
    main = make_app(args.data)
    web.run_app(main, port=args.port, shutdown_timeout=2)
    if main["deck"].updates.ready:
        main["deck"].updates.hand_over(args.port, args.data)
