# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Elenco dei computer da comandare. Ognuno si raggiunge in un modo: app (Mac con BeCockpit), s3 (chiavetta via Wi-Fi)
o c3 (tastiera Bluetooth sulla USB del Raspberry).

Le impostazioni del computer in uso restano anche nei campi di sempre (device_host, pc_host, ...): il resto del
programma legge quelli. "target" dice il tipo: mac = con l'app, pc = solo tasti. Senza "computers" in config.json,
cioe' prima di salvare l'elenco la prima volta, l'elenco si ricava da quei campi.
"""
import re
import secrets

KINDS = ("app", "s3", "c3")
MAX = 8
PORT = 4210


def listed(cfg):
    if cfg.get("computers"):
        return cfg["computers"]
    found = [{"id": "mac", "name": "Mac" if cfg["platform"] == "mac" else "PC 1", "kind": "app", "host": cfg["device_host"],
              "port": cfg["device_port"], "platform": cfg["platform"], "layout": cfg["layout"], "bt_address": cfg.get("bt_address", "")}]
    if cfg["pc_link"]:
        found.append({"id": "pc", "name": cfg["pc_name"], "kind": cfg["pc_link"], "host": cfg["pc_host"], "port": cfg["pc_port"],
                      "platform": cfg["pc_platform"], "layout": cfg["pc_layout"]})
    return found


def find(cfg, cid):
    return next((c for c in listed(cfg) if c["id"] == cid), None)


def current(cfg):
    """Identificativo del computer in uso."""
    app, chosen = cfg["target"] == "mac", find(cfg, cfg.get("computer"))
    if chosen and (chosen["kind"] == "app") == app:
        return chosen["id"]
    return next((c["id"] for c in listed(cfg) if (c["kind"] == "app") == app), listed(cfg)[0]["id"])


def app_id(cfg):
    """Il Mac con l'app: quello in uso, oppure l'ultimo usato. "" se non ce n'e' nessuno."""
    for cid in (current(cfg), cfg.get("computer_app")):
        if (found := find(cfg, cid)) and found["kind"] == "app":
            return cid
    return next((c["id"] for c in listed(cfg) if c["kind"] == "app"), "")


def choose(cfg, cid):
    """Da qui in poi si comanda questo computer."""
    item = find(cfg, cid)
    if not item:
        raise ValueError("computer sconosciuto")
    if item["kind"] == "app":
        cfg.update(target="mac", computer_app=cid, device_host=item["host"], device_port=item["port"], layout=item["layout"],
                   bt_address=item.get("bt_address", ""))
    else:
        cfg.update(target="pc", pc_link=item["kind"], pc_name=item["name"], pc_host=item["host"], pc_port=item["port"],
                   pc_platform=item["platform"], pc_layout=item["layout"])
    cfg["computer"] = cid


def remember_bluetooth(cfg, cid, address):
    """Indirizzo Bluetooth imparato dal Mac stesso. Vero se e' nuovo."""
    item = next((c for c in cfg.get("computers") or [] if c["id"] == cid), {})
    if address == item.get("bt_address", address) == (cfg.get("bt_address") if cid == app_id(cfg) else address):
        return False
    if item:
        item["bt_address"] = address
    if cid == app_id(cfg):
        cfg["bt_address"] = address
    return True


def clean(items, cfg):
    """Controlla l'elenco arrivato dalla pagina. Gli identificativi nuovi li sceglie il server."""
    if not isinstance(items, list) or not 1 <= len(items) <= MAX:
        raise ValueError(f"i computer possono essere da 1 a {MAX}")
    out, known = [], {c["id"]: c for c in listed(cfg)}
    for item in items:
        name, kind = str(item.get("name", "")).strip()[:12], item.get("kind")
        host = str(item.get("host", "")).strip()[:100] if kind != "c3" else ""
        if not name:
            raise ValueError("a un computer manca il nome")
        if kind not in KINDS:
            raise ValueError(f"{name}: scegli come si collega")
        if kind != "c3" and not re.fullmatch(r"[A-Za-z0-9._:-]+", host):
            raise ValueError(f"{name}: manca l'indirizzo, oppure non è valido")
        old = known.pop(item.get("id"), {}) if isinstance(item.get("id"), str) else {}
        new = {"id": old.get("id") or "c" + secrets.token_hex(4), "name": name, "kind": kind, "host": host, "port": old.get("port", PORT),
               "platform": "win" if item.get("platform") == "win" else "mac", "layout": "us" if item.get("layout") == "us" else "it"}
        if kind == "app":
            new["platform"] = old.get("platform", "mac") if old.get("kind") == "app" else "mac"
            if old.get("kind") == "app" and old.get("host") == host:  # Mac diverso: il suo Bluetooth si impara di nuovo
                new["bt_address"] = old.get("bt_address", "")
        out.append(new)
    if len({c["name"].lower() for c in out}) < len(out):
        raise ValueError("due computer hanno lo stesso nome")
    if sum(c["kind"] == "c3" for c in out) > 1:
        raise ValueError("il C3 comanda un computer solo: per gli altri serve una chiavetta S3")
    places = [(c["host"].lower(), c["port"]) for c in out if c["kind"] != "c3"]
    if len(set(places)) < len(places):
        raise ValueError("due computer hanno lo stesso indirizzo")
    return out
