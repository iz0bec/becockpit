# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Configurazione e profili su file JSON (in data/, fuori dal codice)."""
import zlib
import hashlib
import base64
import copy
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from keymap import LAYOUTS, MEDIA, parse_shortcut, text_to_chords

SCREEN_SLOTS = [str(i) for i in range(15)]
HARD_SLOTS = [f"k{i}" for i in range(1, 7)] + ["enc_left", "enc_right", "enc_push"]
BAR_SLOTS = [f"b{i}" for i in range(1, 17)]  # tasti rapidi della touch bar
# Comandi che vanno direttamente a Wirecast, anche se davanti c'e' un altro programma. Accanto, la combinazione che li
# sostituisce su un computer senza app (da assegnare dentro Wirecast), usata anche dai profili fino alla 1.6.
WIRECAST_KEYS = {"go": "g", "rec 1": "r", "live 1": "l", "mute": "m", **{f"shot {n}": str(n) for n in range(1, 7)}}
WIRECAST_KEYS = {command: "ctrl+alt+shift+" + key for command, key in WIRECAST_KEYS.items()}
WIRECAST_ACTION = re.compile(r"go|auto|mute|(rec|live) [01]|shot [1-9]\d?")
WIRECAST_STOP = {"10": {"label": "Ferma registr.", "icon": "svg:stop", "color": "#5b1111", "type": "wirecast", "value": "rec 0"},
                 "11": {"label": "Ferma diretta", "icon": "svg:chiudi", "color": "#5b1111", "type": "wirecast", "value": "live 0"}}
OBS_ACTIONS = {"pause", "studio", "mixer", "volup", "voldown", "transition", "scene", "record", "stream", "mute"}

DEFAULT_CONFIG = {"link": "auto", "bar": "bottom", "bar_style": "touch", "away": "ask", "hints": True, "updates": True, "terminal": True, "obs_thumbs": True, "platform": "mac", "layout": "it", "device_host": "becockpit-s3.local",
                  # Secondo computer, senza app: pc_link = "" (nessuno), s3 (chiavetta via Wi-Fi), c3 (Bluetooth).
                  "target": "mac", "pc_link": "", "pc_name": "PC", "pc_host": "becockpit-s3.local", "pc_port": 4210,
                  "pc_platform": "win", "pc_layout": "it",
                  "device_port": 4210, "obs_host": "", "obs_port": 4455, "obs_password": ""}


def save(path, data):
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())  # uno spegnimento improvviso non deve lasciare un file a meta'
    os.replace(tmp, path)


# Profili pronti delle prime versioni, quando la configurazione non li elencava ancora.
FIRST_TEMPLATES = ["photoshop", "illustrator", "premiere", "aftereffects", "lightroom", "finalcut", "logic", "indesign",
                   "davinci", "blender", "bambu", "wirecast", "obs"]
TEMPLATES = json.loads((Path(__file__).parent / "templates.json").read_text("utf-8"))


def profile_app(pid, profile):
    """Identificativo del programma (Mac) collegato al profilo, oppure ""."""
    return profile.get("app", TEMPLATES.get(pid, {}).get("app", ""))


def action_type(item, platform):
    return item.get(platform + "_type", item.get("type", "shortcut"))


def template_pages(pid, platform):
    """Pagine pronte oltre alla prima, piu' nome e icona della prima."""
    template = TEMPLATES.get(pid, {})
    if "pages" not in template:
        return {}

    def key(item):
        return {"label": item["name"], "icon": item["icon"], "color": template["color"],
                "type": action_type(item, platform), "value": item[platform], **({"steps": [dict(s) for s in item["steps"]]} if "steps" in item else {})}

    return {"page": template["page"], "page_icon": template["page_icon"], "pages": [
        {"name": page["name"], "icon": page["icon"],
         "keys": {**{str(i): key(item) for i, item in enumerate(page["keys"]) if platform in item},
                  **{slot: key(item) for slot, item in page.get("hard", {}).items() if platform in item}}} for page in template["pages"]]}


# Tasti rapidi della touch bar, per nome: si prendono dal profilo, altrimenti dai comandi comuni.
# OBS e Wirecast restano fuori: scorrendo la barra non si deve rischiare di registrare o andare in onda.
EDIT = ["Annulla", "Ripeti", "Copia", "Incolla", "Salva"]
WEB = ["Indietro", "Avanti", "Ricarica", "Nuova scheda", "Chiudi scheda", "Riapri scheda", "Indirizzo", "Cerca", "Copia", "Incolla"]
BARS = {
    "base": [*EDIT, "Taglia", "Seleziona tutto", "Cerca", "Nuovo", "Stampa"],
    "photoshop": ["Pennello", "Gomma", "Più piccolo", "Più grande", "Scambia colori", "Trasforma", "Nuovo livello", "Deseleziona", "Annulla", "Salva"],
    "illustrator": ["Selezione", "Sel. diretta", "Penna", "Testo", "Contagocce", "Raggruppa", "Separa", *EDIT],
    "finalcut": ["Play", "Selezione", "Lama", "Taglia qui", "Attacco", "Stacco", "Marcatore", "Aggancio", "Adatta timeline", "Annulla"],
    "logic": ["Play / Stop", "Ciclo", "Metronomo", "Mixer", "Piano roll", "Dividi qui", "Unisci", "Automazione", "Annulla", "Salva"],
    "indesign": ["Selezione", "Sel. diretta", "Testo", "Inserisci file", "Raggruppa", "Anteprima", *EDIT],
    "davinci": ["Play", "Selezione", "Lama", "Taglia qui", "Attacco", "Stacco", "Marcatore", "Pagina Edit", "Pagina Color", "Annulla"],
    "blender": ["Edit mode", "Sposta", "Ruota", "Scala", "Estrudi", "Loop cut", "Duplica", "Play", "Annulla", "Salva"],
    "bambu": ["Importa", "Sposta", "Ruota", "Scala", "Appoggia faccia", "Disponi", "Slice piatto", "3D / Anteprima", "Annulla", "Salva"],
    "iterm": ["Nuova scheda", "Scheda prima", "Scheda dopo", "Dividi verticale", "Ingrandisci", "Cerca", "Copia", "Incolla", "Storia incolla", "Pulisci"],
    "solidcraft": ["Estrudi", "Premi/Tira", "Raccordo", "Foro", "Misura", "Isometrica", "Inquadra", "Annulla", "Ripeti", "Salva"],
    "mitcad": ["Estrudi", "Premi/Tira", "Raccordo", "Foro", "Misura", "Isometrica", "Vista iniziale", "Annulla", "Ripeti", "Salva"],
    "cadcraft": ["Linea", "Polilinea", "Cerchio", "Sposta", "Copia", "Taglia", "Offset", "Conferma", "Annulla", "Salva"],
    "vectorcraft": ["Selezione", "Selez. diretta", "Penna", "Testo", "Contagocce", "Raggruppa", "Separa", *EDIT],
    "photocraft": ["Pennello", "Gomma", "Scambia colori", "Trasforma", "Nuovo livello", "Deseleziona", *EDIT],
    "vlc": ["Precedente", "Play / Pausa", "Successivo", "Indietro corto", "Avanti corto", "Volume VLC -", "Volume VLC +", "Muto VLC", "Sottotitoli", "Traccia audio"],
    "iina": ["Precedente", "Play / Pausa", "Successivo", "Indietro 5 s", "Avanti 5 s", "Volume IINA -", "Volume IINA +", "Muto IINA", "Sottotitoli", "Schermo intero"],
    "spotify": ["Precedente", "Play / Pausa", "Successivo", "Casuale", "Ripeti", "Mi piace", "Cerca", "Coda"],
    "music": ["Precedente", "Play / Pausa", "Successivo", "Volume Musica -", "Volume Musica +", "Brano attuale", "Cerca", "Equalizzatore"],
    "photos": ["Precedente", "Successiva", "Preferita", "Modifica", "Ruota", "Migliora", "Informazioni", "Esporta", "Schermo intero", "Annulla"],
    "zoom": ["Microfono", "Video", "Alza la mano", "Chat", "Partecipanti", "Vista", "Schermo intero"],
    "meet": ["Microfono", "Video", "Alza la mano", "Chat", "Partecipanti", "Sottotitoli"],
    "streamyard": ["Microfono", "Video", "Layout 1", "Layout 2", "Layout 3", "Layout 4"],
    "finder": ["Anteprima", "Nuova cartella", "Nuova scheda", "Cartella su", "Informazioni", "Duplica", "Cerca", "Copia", "Incolla", "Annulla"],
    "kodi": ["Indietro", "Play / Pausa", "Stop", "Info", "Menu", "Sottotitoli", "Torna al video", "Muto"],
    "firefox": WEB, "safari": WEB, "chrome": WEB, "opera": WEB,
    "powerpoint": ["Nuova diapositiva", "Duplica", "Grassetto", "Raggruppa", "Copia formato", "Incolla formato", *EDIT, "Da qui"],
    "keynote": ["Nuova diapositiva", "Duplica", "Grassetto", "Raggruppa", "Copia stile", "Incolla stile", *EDIT, "Presenta"],
    "word": ["Grassetto", "Corsivo", "Sottolineato", "Elenco puntato", "A sinistra", "Al centro", *EDIT, "Cerca"],
    "excel": ["Somma", "Modifica cella", "Ricopia giù", "Filtro", "Formato celle", "Grassetto", *EDIT, "Trova"],
    "pages": ["Grassetto", "Corsivo", "Sottolineato", "Più piccolo", "Più grande", "Copia stile", "Incolla stile", *EDIT],
    "numbers": ["Formula", "Modifica cella", "Riga sotto", "Colonna dopo", "Ordina", "Filtri", *EDIT, "Cerca"],
    **{pid: t["bar"] for pid, t in TEMPLATES.items() if "bar" in t}}


def has_bar(profile):
    return any(slot in BAR_SLOTS for keys in (profile["keys"], *(p["keys"] for p in profile.get("pages", []))) for slot in keys)


def add_bar(pid, profile, platform):
    """Riempie la touch bar di un profilo che non ne ha una, con i comandi che il profilo ha gia'."""
    if pid not in BARS or has_bar(profile):
        return False
    m, known = "cmd" if platform == "mac" else "ctrl", {}
    for label, icon, keys in COMMON:
        known[label] = {"label": label, "icon": "svg:" + icon, "type": "shortcut", "value": f"{m}+{keys}"}
    for keys in reversed([profile["keys"], *(p["keys"] for p in profile.get("pages", []))]):
        for slots in (HARD_SLOTS, SCREEN_SLOTS):  # prima lo schermo, poi i tasti fisici
            known.update({keys[s]["label"]: keys[s] for s in slots if keys.get(s, {}).get("label")})
    found = [known[name] for name in BARS[pid] if name in known]
    profile["keys"].update({slot: {**key, "color": "#2b3a55"} for slot, key in zip(BAR_SLOTS, found)})
    return bool(found)


def default_profiles(platform, only=None):
    """Profili pronti; only = solo questi (per aggiungere i nuovi a un elenco esistente)."""
    m = "cmd" if platform == "mac" else "ctrl"

    def key(label, icon, keys, color="#2b3a55"):
        return {"label": label, "icon": "svg:" + icon, "color": color, "type": "shortcut", "value": keys}

    def media(label, icon, value):
        return {"label": label, "icon": "svg:" + icon, "color": "#3b2f55", "type": "media", "value": value}

    hard = {
        "k1": key("Copia", "copia", f"{m}+c"), "k2": key("Incolla", "incolla", f"{m}+v"),
        "k3": key("Annulla", "annulla", f"{m}+z"), "k4": key("Salva", "salva", f"{m}+s"),
        "k5": key("Cerca", "cerca", f"{m}+f"), "k6": media("Play", "play", "playpause"),
        "enc_left": media("Vol -", "volmeno", "voldown"), "enc_right": media("Vol +", "volpiu", "volup"),
        "enc_push": media("Muto", "muto", "mute")}
    base = {str(i): dict(hard[f"k{i + 1}"]) for i in range(6)}
    profiles = {"base": {"name": "Base", "keys": {**base, **hard}}}
    for pid, template in TEMPLATES.items():
        # Final Cut e Logic esistono solo su Mac: senza tasti "win" il profilo si salta.
        if only is not None and pid not in only:
            continue
        if (only is None and not template.get("default", True)) or any(platform not in item for item in template["keys"]):
            continue
        keys = {str(i): {**key(item["name"], item["icon"][4:], item[platform], template["color"]),
                         "type": action_type(item, platform)} for i, item in enumerate(template["keys"])}
        profiles[pid] = {"name": template["name"], "keys": {**keys, **{s: dict(k) for s, k in hard.items()}},
                         **template_pages(pid, platform)}
        if pid == "wirecast" and platform == "mac":
            profiles[pid]["keys"].update(copy.deepcopy(WIRECAST_STOP))
    for pid, profile in profiles.items():
        add_bar(pid, profile, platform)
    return {"active": "base", "profiles": profiles}


MAX_PROFILES = 100
MACRO_STEPS, MACRO_WAIT = 30, 60_000  # passi al massimo; somma delle pause in millesimi


def check_action(key, profiles, layout, step=False):
    """Controlla l'azione di un tasto o di un passo di una macro. Solleva ValueError."""
    kind, value = key.get("type"), key.get("value", "")
    if kind == "shortcut":
        parse_shortcut(value, layout)
    elif kind == "text":
        text_to_chords(value, layout)
    elif kind == "media" and value in MEDIA:
        pass
    elif kind == "profile" and value in profiles and not step:
        pass
    elif kind == "obs" and value.split(":", 1)[0] in OBS_ACTIONS - ({"stream", "mixer"} if step else set()):
        pass  # in una macro niente diretta: chiede sempre conferma
    elif kind == "wirecast" and WIRECAST_ACTION.fullmatch(value) and not step:
        pass
    elif kind == "wait" and step and re.fullmatch(r"\d{2,5}", value) and 50 <= int(value) <= 10_000:
        pass
    elif kind == "app" and step and re.fullmatch(r"[A-Za-z0-9.-]{3,100}", value):
        pass
    elif kind == "macro" and not step:
        steps = key.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= MACRO_STEPS or not all(isinstance(s, dict) for s in steps):
            raise ValueError(f"una macro ha da 1 a {MACRO_STEPS} passi")
        for number, item in enumerate(steps, 1):
            try:
                if not isinstance(item.get("value", ""), str) or len(item.get("value", "")) > 500:
                    raise ValueError("valore non valido")
                check_action(item, profiles, layout, step=True)
            except ValueError as exc:
                raise ValueError(f"passo {number}: {exc}") from exc
        if sum(int(s["value"]) for s in steps if s["type"] == "wait") > MACRO_WAIT:
            raise ValueError("le pause superano il minuto")
    else:
        raise ValueError("azione non valida")


def validate(doc, layout):
    """Controlla i profili ricevuti dal configuratore. Solleva ValueError."""
    if layout not in LAYOUTS:
        raise ValueError("layout sconosciuto")
    profiles = doc.get("profiles") if isinstance(doc, dict) else None
    if not isinstance(profiles, dict) or not 1 <= len(profiles) <= MAX_PROFILES:
        raise ValueError(f"serve almeno un profilo (massimo {MAX_PROFILES})")
    if doc.get("active") not in profiles:
        raise ValueError("profilo attivo inesistente")
    dock = doc.get("dock", [])
    if not isinstance(dock, list) or len(dock) > 8 or any(not isinstance(p, str) or p not in profiles for p in dock) \
            or len(set(dock)) != len(dock):
        raise ValueError("dock non valido (massimo 8 profili)")
    for pid, profile in profiles.items():
        name, keys = profile.get("name"), profile.get("keys")
        if not isinstance(name, str) or not name.strip() or len(name) > 30 or not isinstance(keys, dict):
            raise ValueError("profilo non valido")
        if not re.fullmatch(r"[A-Za-z0-9.-]{0,100}", profile.get("app", "")):
            raise ValueError("programma collegato non valido")
        pages = profile.get("pages", [])
        if not isinstance(pages, list) or len(pages) > 5:
            raise ValueError("troppe pagine (massimo 5 oltre alla prima)")
        for text in [profile.get("icon", ""), profile.get("page", ""), profile.get("page_icon", ""),
                     *(p.get(f) for p in pages for f in ("name", "icon"))]:
            if not isinstance(text, str) or len(text) > 30:
                raise ValueError("nome o icona della pagina non validi")
        if any(not isinstance(p.get("keys"), dict) for p in pages):
            raise ValueError("pagina non valida")
        for slot, k in [*keys.items(), *(item for p in pages for item in p["keys"].items())]:
            if slot not in SCREEN_SLOTS + HARD_SLOTS + BAR_SLOTS:
                raise ValueError(f"posizione sconosciuta: {slot}")
            for field, limit in (("label", 30), ("icon", 30), ("color", 7), ("value", 500)):
                if not isinstance(k.get(field, ""), str) or len(k.get(field, "")) > limit:
                    raise ValueError(f"campo {field} non valido")
            try:
                check_action(k, profiles, layout)
            except ValueError as exc:
                raise ValueError(f"{name}, tasto {slot}: {exc}") from exc


COMMON = [("Nuovo", "piu", "n"), ("Apri", "cartella", "o"), ("Salva", "salva", "s"), ("Salva con nome", "salva", "shift+s"),
          ("Chiudi finestra", "chiudi", "w"), ("Annulla", "annulla", "z"), ("Ripeti", "ripeti", "shift+z"), ("Taglia", "taglia", "x"),
          ("Copia", "copia", "c"), ("Incolla", "incolla", "v"), ("Seleziona tutto", "seleziona", "a"), ("Cerca", "cerca", "f"),
          ("Stampa", "stampa", "p"), ("Impostazioni", "mixer", ","), ("Esci", "uscita", "q")]


def common_profile(name, app):
    """Profilo di partenza per un programma del Mac che non ne ha uno: i comandi che quasi tutti hanno."""
    hard = default_profiles("mac", [])["profiles"]["base"]["keys"]
    keys = {str(i): {"label": label, "icon": "svg:" + icon, "color": "#334155", "type": "shortcut", "value": "cmd+" + key}
            for i, (label, icon, key) in enumerate(COMMON)}
    return {"name": name, "app": app, "keys": {**keys, **{s: k for s, k in hard.items() if s in HARD_SLOTS + BAR_SLOTS}}}


# Modelli per un programma nuovo: per tipo, ciascuno preso da un profilo pronto ("" = solo i comandi comuni).
MODELS = {"comuni": ("Solo comandi comuni", ""), "documento": ("Documenti", "word"), "foglio": ("Foglio di calcolo", "excel"),
          "presentazione": ("Presentazioni", "powerpoint"), "cad2d": ("CAD 2D a comandi", "cadcraft"), "cad3d": ("CAD 3D", "solidcraft"),
          "foto": ("Fotoritocco", "photoshop"), "vettoriale": ("Disegno vettoriale", "illustrator"), "video": ("Montaggio video", "davinci"),
          "browser": ("Browser", "chrome"), "lettore": ("Musica e video", "vlc")}


def ready_for(app):
    """Profilo pronto che sta solo nella libreria ("default": false) per questo programma, oppure ""."""
    return next((pid for pid, t in TEMPLATES.items() if app and t.get("app") == app), "")


def ready_profiles():
    """Profili pronti che non si aggiungono da soli: si scelgono dal configuratore."""
    wanted = [pid for pid, t in TEMPLATES.items() if not t.get("default", True)]
    return {f"pronto-{pid}": {**default_profiles("mac", [pid])["profiles"][pid], **({"app": TEMPLATES[pid]["app"]} if "app" in TEMPLATES[pid] else {})} for pid in wanted}


def model_profile(name, app, model="comuni"):
    """Profilo per un programma nuovo: le pagine del modello, piu' una pagina con i comandi comuni a tutti."""
    if ready_for(app):  # c'e' gia' quello fatto apposta
        pid = ready_for(app)
        return {**default_profiles("mac", [pid])["profiles"][pid], "name": name, "app": app}
    if model not in MODELS:
        raise ValueError("modello sconosciuto")
    common = common_profile(name, app)
    # Una versione precedente dello stesso programma (Keynote, Pages, Numbers) ha gia' il suo profilo pronto.
    source = next((pid for pid, t in TEMPLATES.items() if app and app in t.get("also", [])), MODELS[model][1])
    if not source:
        return common
    ready = default_profiles("mac", [source])["profiles"][source]
    pages = [*ready.get("pages", []), {"name": "Comuni", "icon": "svg:copia", "keys": {s: k for s, k in common["keys"].items() if s.isdigit()}}]
    return {**common, "page": ready.get("page", ""), "page_icon": ready.get("page_icon", "svg:griglia"), "keys": ready["keys"], "pages": pages}


FORMAT, KEEP = "becockpit-profili", 30
ICON_BYTES, ICON_SIDE, ICONS = 100_000, 512, 200


def check_png(data):
    """Solo PNG intere e piccole: firma, pezzi con il loro controllo, misure. Solleva ValueError."""
    if len(data) > ICON_BYTES or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("serve un'immagine PNG piccola")
    at, kinds = 8, []
    while at + 12 <= len(data):
        size = int.from_bytes(data[at:at + 4], "big")
        chunk, crc = data[at + 4:at + 8 + size], data[at + 8 + size:at + 12 + size]
        if len(crc) != 4 or zlib.crc32(chunk) != int.from_bytes(crc, "big"):
            break
        if not kinds and (chunk[:4] != b"IHDR" or size != 13
                          or not all(1 <= int.from_bytes(chunk[i:i + 4], "big") <= ICON_SIDE for i in (4, 8))):
            break
        kinds.append(chunk[:4])
        at += 12 + size
    if at != len(data) or b"IDAT" not in kinds or kinds[-1] != b"IEND":
        raise ValueError(f"PNG rovinata o troppo grande (massimo {ICON_SIDE} punti)")


def used_icons(profiles):
    """Icone personali usate dai profili."""
    found = set()
    for profile in profiles.values():
        found |= {profile.get("icon", ""), profile.get("page_icon", "")}
        for page in [profile, *profile.get("pages", [])]:
            found |= {page.get("icon", ""), *(k.get("icon", "") for k in page["keys"].values())}
    return {i[4:] for i in found if i.startswith("png:")}


def content(doc):
    """Tutto tranne il profilo attivo, che cambia di continuo e non merita una copia."""
    return {k: v for k, v in doc.items() if k != "active"}


class Store:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.config_path = folder / "config.json"
        self.profiles_path = folder / "profiles.json"
        self.backup_dir = folder / "backup"
        self.backup_dir.mkdir(exist_ok=True)
        self.sessions_path = folder / "sessions.json"
        self.config = dict(DEFAULT_CONFIG)
        if os.environ.get("BECOCKPIT_MAC"):  # primo avvio in un container: dove risponde l'app per Mac
            self.config["device_host"] = os.environ["BECOCKPIT_MAC"]
        if self.config_path.exists():
            self.config.update(json.loads(self.config_path.read_text("utf-8")))
        self.config.setdefault("pin", f"{secrets.randbelow(10**6):06d}")
        self.config.setdefault("device_token", secrets.token_hex(24))
        save(self.config_path, self.config)
        self.icon_dir, self.icons_path = folder / "icons", folder / "icons.json"
        self.icons = json.loads(self.icons_path.read_text("utf-8")) if self.icons_path.exists() else {}
        if self.profiles_path.exists():
            self.doc = self.load_profiles()
            new = {pid: template_pages(pid, self.config["platform"]) for pid, p in self.doc["profiles"].items() if "pages" not in p}
            if any(new.values()):  # aggiunge le pagine pronte senza toccare i tasti esistenti
                shutil.copy2(self.profiles_path, folder / "profiles.prima-delle-pagine.json")
                for pid, pages in new.items():
                    self.doc["profiles"][pid].update(pages)
                save(self.profiles_path, self.doc)
            self.fill_bars(folder)
            self.direct_wirecast(folder)
            self.add_new_templates(folder)
        else:
            self.doc = default_profiles(self.config["platform"])
            save(self.profiles_path, self.doc)
        self.config["bars"] = self.config["wirecast_direct"] = True
        self.config["templates"] = sorted(TEMPLATES)
        save(self.config_path, self.config)

    def fill_bars(self, folder):
        """Una volta sola: tasti rapidi nei profili che non ne hanno. Se poi l'utente li toglie, non tornano."""
        if self.config.get("bars"):
            return
        doc, done = copy.deepcopy(self.doc), False
        for pid, profile in doc["profiles"].items():
            done |= add_bar(pid, profile, self.config["platform"])
            if profile.get("app"):  # creato dalla pulsantiera e mai modificato
                ready = common_profile(profile["name"], profile["app"])
                if profile == {**ready, "keys": {s: k for s, k in ready["keys"].items() if s not in BAR_SLOTS}}:
                    doc["profiles"][pid], done = ready, True
        if done:
            shutil.copy2(self.profiles_path, folder / "profiles.prima-della-barra.json")
            self.doc = doc
            save(self.profiles_path, doc)

    def direct_wirecast(self, folder):
        """Una volta sola: i tasti pronti di Wirecast passano dalle combinazioni ai comandi diretti. Gli altri non si toccano."""
        if self.config.get("wirecast_direct") or self.config["platform"] != "mac":
            return
        ready = {(i["name"], i["win"]): i["mac"] for i in TEMPLATES["wirecast"]["keys"]}
        doc, done = copy.deepcopy(self.doc), False
        for pid, profile in doc["profiles"].items():
            if profile_app(pid, profile) != TEMPLATES["wirecast"]["app"]:
                continue
            for keys in (profile["keys"], *(p["keys"] for p in profile.get("pages", []))):
                found = {s: ready[k.get("label"), k.get("value")] for s, k in keys.items() if k.get("type") == "shortcut" and (k.get("label"), k.get("value")) in ready}
                for slot, command in found.items():
                    keys[slot].update(type="wirecast", value=command)
                if {"rec 1", "live 1"} & set(found.values()):  # un comando diretto avvia soltanto: servono i tasti per fermare
                    for slot, key in WIRECAST_STOP.items():
                        keys.setdefault(slot, dict(key))
                done |= bool(found)
        if done:
            shutil.copy2(self.profiles_path, folder / "profiles.prima-di-wirecast.json")
            self.doc = doc
            save(self.profiles_path, doc)

    def add_new_templates(self, folder):
        """Aggiunge i profili pronti arrivati con un aggiornamento; quelli cancellati dall'utente non tornano."""
        new = {pid for pid, t in TEMPLATES.items() if t.get("default", True)} - set(self.config.get("templates", FIRST_TEMPLATES)) - set(self.doc["profiles"])
        found = default_profiles(self.config["platform"], new)["profiles"]
        found.pop("base")
        # Il profilo di partenza creato dalla pulsantiera, se nessuno l'ha toccato, lascia il posto a quello pronto.
        swap = {pid: new_id for new_id in found for pid, p in self.doc["profiles"].items()
                if (app := TEMPLATES[new_id].get("app")) and p == common_profile(p["name"], app)}
        if swap:
            shutil.copy2(self.profiles_path, folder / "profiles.prima-dei-nuovi.json")
            self.doc["profiles"] = {swap.get(pid, pid): found[swap[pid]] if pid in swap else p for pid, p in self.doc["profiles"].items()}
            self.doc["active"] = swap.get(self.doc["active"], self.doc["active"])
            if self.doc.get("dock"):
                self.doc["dock"] = [swap.get(pid, pid) for pid in self.doc["dock"]]
            save(self.profiles_path, self.doc)
            found = {pid: p for pid, p in found.items() if pid not in swap.values()}
        # Se l'utente ha gia' un suo profilo per quel programma, il suo resta l'unico.
        mine = {p.get("app") for p in self.doc["profiles"].values()} - {None}
        found = {pid: p for pid, p in found.items() if TEMPLATES[pid].get("app") not in mine}
        found = dict(list(found.items())[:MAX_PROFILES - len(self.doc["profiles"])])
        if found:
            shutil.copy2(self.profiles_path, folder / "profiles.prima-dei-nuovi.json")
            self.doc["profiles"].update(found)
            save(self.profiles_path, self.doc)

    def set_profiles(self, doc):
        validate(doc, self.config["layout"])
        if content(doc) != content(self.doc):
            self.backup()
        self.doc = doc
        save(self.profiles_path, doc)

    def sessions(self):
        """Browser gia' entrati: impronta del cookie -> scadenza. Restano validi dopo un riavvio."""
        try:
            found = json.loads(self.sessions_path.read_text("utf-8"))
            return {k: float(v) for k, v in found.items() if float(v) > time.time()}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def load_profiles(self):
        """Se il file e' rovinato lo mette da parte e riparte dalla copia piu' recente leggibile."""
        for path in [self.profiles_path, *(self.backup_dir / f"{b}.json" for b in self.backups())]:
            try:
                doc = json.loads(path.read_text("utf-8"))
                # Solo la struttura: una scorciatoia non valida (es. tastiera cambiata) non e' un file rovinato.
                if doc["active"] not in doc["profiles"]:
                    raise ValueError("manca il profilo attivo")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print("Profili non leggibili:", path.name, exc, flush=True)
                if path == self.profiles_path:
                    shutil.copy2(path, path.with_name("profiles.rovinato.json"))
                continue
            if path != self.profiles_path:
                save(self.profiles_path, doc)
            return doc
        doc = default_profiles(self.config["platform"])
        save(self.profiles_path, doc)
        return doc

    def icon_path(self, icon):
        if icon not in self.icons:
            raise ValueError("icona inesistente")
        return self.icon_dir / f"{icon}.png"

    def add_icon(self, name, data):
        """Aggiunge un'icona (PNG in base64) al set dell'utente. Il nome del file dipende dal contenuto."""
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("icona non leggibile") from exc
        check_png(raw)
        icon = hashlib.sha256(raw).hexdigest()[:16]
        if icon not in self.icons:
            if len(self.icons) >= ICONS:
                raise ValueError(f"massimo {ICONS} icone")
            self.icon_dir.mkdir(exist_ok=True)
            (self.icon_dir / f"{icon}.png").write_bytes(raw)
            self.icons[icon] = str(name).strip()[:30] or "Icona"
            save(self.icons_path, self.icons)
        return icon

    def remove_icon(self, icon):
        path = self.icon_path(icon)
        if icon in used_icons(self.doc["profiles"]):
            raise ValueError("l'icona è usata da un tasto: cambia prima quello")
        del self.icons[icon]
        save(self.icons_path, self.icons)
        path.unlink(missing_ok=True)

    def icon_data(self, only=None):
        return {i: {"name": n, "data": base64.b64encode(self.icon_path(i).read_bytes()).decode()}
                for i, n in self.icons.items() if (only is None or i in only) and self.icon_path(i).exists()}

    def backups(self):
        return sorted((p.stem for p in self.backup_dir.glob("*.json")), reverse=True)

    def backup(self):
        """Copia dei profili attuali; restano le ultime KEEP."""
        name = time.strftime("%Y%m%d-%H%M%S")
        while (self.backup_dir / f"{name}.json").exists():  # due modifiche nello stesso secondo
            name += "b"
        save(self.backup_dir / f"{name}.json", self.doc)
        for old in self.backups()[KEEP:]:
            (self.backup_dir / f"{old}.json").unlink()

    def restore(self, name):
        if name not in self.backups():
            raise ValueError("copia inesistente")
        self.set_profiles(json.loads((self.backup_dir / f"{name}.json").read_text("utf-8")))

    def export(self, pid=None):
        """File da conservare o passare ad altri: solo profili, mai PIN, token o password."""
        doc = self.doc if pid is None else {"profiles": {pid: self.doc["profiles"][pid]}}
        icons = self.icon_data(used_icons(doc["profiles"]))
        return {"format": FORMAT, "version": 1, **doc, **({"icons": icons} if icons else {})}

    def load_file(self, data, replace):
        """Profili da un file: al posto di tutti gli attuali, oppure aggiunti senza toccare gli esistenti."""
        if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != 1 \
                or not isinstance(data.get("profiles"), dict) or not data["profiles"]:
            raise ValueError("non e' un file di profili BeCockpit")
        icons = data.get("icons", {})
        if not isinstance(icons, dict) or len(icons) > ICONS:
            raise ValueError("icone del file non valide")
        for icon, item in icons.items():
            if self.add_icon(item["name"], item["data"]) != icon:
                raise ValueError("un'icona del file non corrisponde")
        if replace:
            doc = {k: data[k] for k in ("active", "profiles", "dock") if k in data}
            if doc.get("active") not in doc["profiles"]:
                doc["active"] = next(iter(doc["profiles"]))
            return self.set_profiles(doc)
        mine, names = self.doc["profiles"], {}
        for pid, profile in data["profiles"].items():
            if mine.get(pid) == profile:
                names[pid] = pid  # c'e' gia', identico
            else:
                names[pid] = pid if pid not in mine else "p" + secrets.token_hex(4)
        added = {}
        for pid, profile in copy.deepcopy(data["profiles"]).items():
            if names[pid] in mine:
                continue
            for page in [profile, *profile.get("pages", [])]:  # i tasti che aprono un profilo seguono i nomi nuovi
                page["keys"] = {slot: {**k, "value": names.get(k["value"], k["value"])} if k.get("type") == "profile" else k
                                for slot, k in page["keys"].items()
                                if k.get("type") != "profile" or k.get("value") in names or k.get("value") in mine}
            if any(p["name"] == profile["name"] for p in mine.values()):
                profile["name"] = profile["name"][:26] + " (2)"
            added[names[pid]] = profile
        self.set_profiles({**self.doc, "profiles": {**mine, **added}})

    def save_config(self):
        save(self.config_path, self.config)
