# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Configurazione e profili su file JSON (in data/, fuori dal codice)."""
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
OBS_ACTIONS = {"pause", "studio", "mixer", "volup", "voldown", "transition", "scene", "record", "stream", "mute"}

DEFAULT_CONFIG = {"link": "auto", "bar": "bottom", "obs_thumbs": True, "platform": "mac", "layout": "it", "device_host": "becockpit-s3.local",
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


def template_pages(pid, platform):
    """Pagine pronte oltre alla prima, piu' nome e icona della prima."""
    template = TEMPLATES.get(pid, {})
    if "pages" not in template:
        return {}

    def key(item):
        return {"label": item["name"], "icon": item["icon"], "color": template["color"],
                "type": item.get("type", "shortcut"), "value": item[platform]}

    return {"page": template["page"], "page_icon": template["page_icon"], "pages": [
        {"name": page["name"], "icon": page["icon"],
         "keys": {**{str(i): key(item) for i, item in enumerate(page["keys"])},
                  **{slot: key(item) for slot, item in page.get("hard", {}).items()}}} for page in template["pages"]]}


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
        if not template.get("default", True) or any(platform not in item for item in template["keys"]):
            continue
        keys = {str(i): {**key(item["name"], item["icon"][4:], item[platform], template["color"]),
                         "type": item.get("type", "shortcut")} for i, item in enumerate(template["keys"])}
        profiles[pid] = {"name": template["name"], "keys": {**keys, **{s: dict(k) for s, k in hard.items()}},
                         **template_pages(pid, platform)}
    return {"active": "base", "profiles": profiles}


def validate(doc, layout):
    """Controlla i profili ricevuti dal configuratore. Solleva ValueError."""
    if layout not in LAYOUTS:
        raise ValueError("layout sconosciuto")
    profiles = doc.get("profiles") if isinstance(doc, dict) else None
    if not isinstance(profiles, dict) or not 1 <= len(profiles) <= 40:
        raise ValueError("serve almeno un profilo (massimo 40)")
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
        for text in [profile.get("page", ""), profile.get("page_icon", ""),
                     *(p.get(f) for p in pages for f in ("name", "icon"))]:
            if not isinstance(text, str) or len(text) > 30:
                raise ValueError("nome o icona della pagina non validi")
        if any(not isinstance(p.get("keys"), dict) for p in pages):
            raise ValueError("pagina non valida")
        for slot, k in [*keys.items(), *(item for p in pages for item in p["keys"].items())]:
            if slot not in SCREEN_SLOTS + HARD_SLOTS:
                raise ValueError(f"posizione sconosciuta: {slot}")
            for field, limit in (("label", 30), ("icon", 30), ("color", 7), ("value", 500)):
                if not isinstance(k.get(field, ""), str) or len(k.get(field, "")) > limit:
                    raise ValueError(f"campo {field} non valido")
            kind, value = k.get("type"), k.get("value", "")
            try:
                if kind == "shortcut":
                    parse_shortcut(value, layout)
                elif kind == "text":
                    text_to_chords(value, layout)
                elif kind == "media" and value in MEDIA:
                    pass
                elif kind == "profile" and value in profiles:
                    pass
                elif kind == "obs" and value.split(":", 1)[0] in OBS_ACTIONS:
                    pass
                else:
                    raise ValueError("azione non valida")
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
    return {"name": name, "app": app, "keys": {**keys, **{s: k for s, k in hard.items() if s in HARD_SLOTS}}}


FORMAT, KEEP = "becockpit-profili", 30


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
        if self.config_path.exists():
            self.config.update(json.loads(self.config_path.read_text("utf-8")))
        self.config.setdefault("pin", f"{secrets.randbelow(10**6):06d}")
        self.config.setdefault("device_token", secrets.token_hex(24))
        save(self.config_path, self.config)
        if self.profiles_path.exists():
            self.doc = self.load_profiles()
            new = {pid: template_pages(pid, self.config["platform"]) for pid, p in self.doc["profiles"].items() if "pages" not in p}
            if any(new.values()):  # aggiunge le pagine pronte senza toccare i tasti esistenti
                shutil.copy2(self.profiles_path, folder / "profiles.prima-delle-pagine.json")
                for pid, pages in new.items():
                    self.doc["profiles"][pid].update(pages)
                save(self.profiles_path, self.doc)
            self.add_new_templates(folder)
        else:
            self.doc = default_profiles(self.config["platform"])
            save(self.profiles_path, self.doc)
        self.config["templates"] = sorted(TEMPLATES)
        save(self.config_path, self.config)

    def add_new_templates(self, folder):
        """Aggiunge i profili pronti arrivati con un aggiornamento; quelli cancellati dall'utente non tornano."""
        new = set(TEMPLATES) - set(self.config.get("templates", FIRST_TEMPLATES)) - set(self.doc["profiles"])
        found = default_profiles(self.config["platform"], new)["profiles"]
        found.pop("base")
        # Se l'utente ha gia' creato un profilo per quel programma, il suo resta l'unico.
        mine = {p.get("app") for p in self.doc["profiles"].values()} - {None}
        found = {pid: p for pid, p in found.items() if TEMPLATES[pid].get("app") not in mine}
        found = dict(list(found.items())[:40 - len(self.doc["profiles"])])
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
        return {"format": FORMAT, "version": 1, **doc}

    def load_file(self, data, replace):
        """Profili da un file: al posto di tutti gli attuali, oppure aggiunti senza toccare gli esistenti."""
        if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != 1 \
                or not isinstance(data.get("profiles"), dict) or not data["profiles"]:
            raise ValueError("non e' un file di profili BeCockpit")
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
