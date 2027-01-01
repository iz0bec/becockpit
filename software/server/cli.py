#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Comando "becockpit": informazioni e comandi dal terminale, per esempio via ssh. Si lancia con software/becockpit."""
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import sistema

PORT = int(os.environ.get("BECOCKPIT_PORT", 8080))
ASKED = os.environ.get("BECOCKPIT_YES") == "1"  # confermato nella pagina web (terminal.py)
CONTAINER = os.environ.get("BECOCKPIT_CONTAINER") == "1"
DATA = Path(os.environ.get("BECOCKPIT_DATA") or ("/data" if CONTAINER else Path(__file__).resolve().parent.parent / "data"))
HELP = """BeCockpit, comandi dal terminale

  becockpit stato                  tutto in un colpo d'occhio
  becockpit pin                    indirizzo e PIN per entrare
  becockpit pin nuovo              cambia il PIN e fa uscire tutti i dispositivi   [R]
  becockpit token                  token da copiare nell'app per Mac (è segreto)

  becockpit wifi                   rete in uso                                     [R]
  becockpit wifi elenco            reti che si vedono                              [R]
  becockpit wifi collega NOME      cambia rete, chiede la password                 [R]

  becockpit computer               i computer da comandare (computer NOME: passa a quello)
  becockpit bluetooth              la riserva verso i Mac                         [R]
  becockpit bluetooth cerca        controlla se il Mac si vede                     [R]
  becockpit bluetooth abbina       abbina il Mac in uso (o: abbina NOME)           [R]
  becockpit bluetooth conferma | annulla | dimentica                               [R]
  becockpit collegamento auto      rete, e Bluetooth di riserva (o: rete, bluetooth)  [R]

  becockpit c3                     la tastiera Bluetooth per i PC                  [R]
  becockpit c3 accendi | spegni | abbina | dimentica                               [R]

  becockpit schermo                schermo collegato?                              [R]
  becockpit schermo spegni         ferma la pagina sul display: senza schermo scalda di meno  [R]
  becockpit schermo accendi        la fa ripartire (succede anche al riavvio)      [R]

  becockpit disco                  salute di microSD o SSD                         [R]
  becockpit disco prova            la legge tutta, senza scrivere: alcuni minuti   [R]

  becockpit copie                  copie automatiche dei profili
  becockpit copie salva > FILE     scrive tutti i profili in un file
  becockpit copie ripristina NOME  torna a una copia

  becockpit aggiorna               cerca una versione nuova
  becockpit aggiorna installa      la installa
  becockpit sistema                aggiornamenti di Raspberry Pi OS                [R]
  becockpit sistema controlla      li cerca adesso                                 [R]
  becockpit sistema installa       li installa, poi dice se serve un riavvio       [R]

  becockpit log                    ultimi messaggi (log segui: in diretta)
  becockpit riavvia                riavvia solo il programma
  becockpit riavvia raspberry      riavvia tutto                                   [R]
  becockpit spegni                 spegne il Raspberry                             [R]

[R] = solo sul Raspberry, non nel container"""


class Stop(Exception):
    """Messaggio per chi usa il comando, senza dettagli tecnici."""


def call(path, body=None, method=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data, {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as reply:
            answer = json.load(reply)
    except urllib.error.HTTPError as exc:
        try:
            raise Stop(json.load(exc)["error"]) from None
        except (ValueError, KeyError, TypeError):
            raise Stop(f"Il programma ha rifiutato la richiesta ({exc.code})") from None
    except OSError:
        raise Stop("Il programma non risponde. Guarda: becockpit log") from None
    if isinstance(answer, dict) and answer.get("error"):
        raise Stop(answer["error"])
    return answer


def run(*command):
    """Testo di un programma; vuoto se manca o non riesce."""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=25, env={**os.environ, "LC_ALL": "C.UTF-8"}).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def show(name, value):
    print(f"  {name:<16}{value}")


def sure(question):
    if ASKED:
        return
    if not sys.stdin.isatty():
        raise Stop("Serve una conferma: collegati con  ssh -t")
    if input(question + " [s/N] ").strip().lower() not in ("s", "si", "sì"):
        raise Stop("Lasciato com'era.")


def raspberry():
    if CONTAINER:
        raise Stop("Questo comando c'è solo sul Raspberry.")


def expiry(address):
    """Scadenza del certificato, se su questo Raspberry c'e' HTTPS."""
    root = Path("/etc/caddy/becockpit-root.crt")
    if not address.startswith("https://") or not root.exists():
        return ""
    try:
        name = address[8:]
        with socket.create_connection(("127.0.0.1", 443), 4) as plain:
            with ssl.create_default_context(cafile=str(root)).wrap_socket(plain, server_hostname=name) as secure:
                end = ssl.cert_time_to_seconds(secure.getpeercert()["notAfter"])
        return f"valido fino al {time.strftime('%d/%m/%Y', time.localtime(end))}, si rinnova da solo"
    except (OSError, ValueError) as exc:
        return f"DA CONTROLLARE: {exc}"


def uptime():
    try:
        minutes = int(float(Path("/proc/uptime").read_text().split()[0]) // 60)
    except OSError:  # non e' Linux
        return "sconosciuto"
    days, hours = minutes // 1440, minutes % 1440 // 60
    return (f"{days} g " if days else "") + (f"{hours} h " if hours else "") + f"{minutes % 60} min"


def wifi_now():
    for line in run("nmcli", "-t", "-f", "ACTIVE,SIGNAL,SSID", "device", "wifi", "list", "--rescan", "no").splitlines():
        active, signal, name = line.split(":", 2)
        if active == "yes":
            return f"{name.replace(chr(92) + ':', ':')}, segnale {signal}%"
    return "non collegato"


def bonded():
    address = json.loads((DATA / "config.json").read_text("utf-8")).get("bt_address", "")
    return bool(address) and "Bonded: yes" in run("bluetoothctl", "info", address)


def c3_text(reply):
    found = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", reply)}
    if found.get("acceso") == 0:
        return "spenta"
    return "collegata a un computer" if found.get("pc") else "in attesa del codice" if found.get("abbinamento") \
        else "accesa, computer non collegato" if found.get("dispositivi") else "accesa, nessun computer abbinato"


def screens():
    found = [p.parent.name.split("-", 1)[1] for p in Path("/sys/class/drm").glob("card*-*/status") if p.read_text().strip() == "connected"]
    on = run("systemctl", "is-active", "display-manager") == "active"
    if not found:
        return "nessuno collegato" + (", la pagina gira a vuoto: becockpit schermo spegni" if on else ", pagina ferma")
    return ", ".join(found) + ("" if on else ", pagina ferma: becockpit schermo accendi")


def screen(action=""):
    raspberry()
    if action not in ("", "accendi", "spegni"):
        raise Stop("Si usa:  becockpit schermo [accendi | spegni]")
    if action and subprocess.run(["sudo", "systemctl", "start" if action == "accendi" else "stop", "display-manager"]).returncode:
        raise Stop("Non riuscito.")
    show("Schermo", screens())


def status():
    state, address = call("/api/state"), call("/api/pin")["address"]
    settings, doc = state["settings"], state["doc"]
    print("BeCockpit", Path(__file__).with_name("version.txt").read_text("utf-8").strip(), "(container)" if CONTAINER else "(Raspberry)")
    show("Indirizzo", address)
    if expiry(address):
        show("Certificato", expiry(address))
    many = state["computers"] or {}
    for item in many.get("list", []):
        used = item["id"] == many["current"]
        show("Comanda" if used else "Altro", item["name"] + ("" if many["seen"].get(item["id"]) else ", non risponde"))
    show("Computer", f"collegato via {state['via']}" if state["device"] else "NON collegato")
    show("Profilo", f"{doc['profiles'][doc['active']]['name']} ({len(doc['profiles'])} in tutto)")
    show("OBS", "collegato" if state["obs"]["online"] else "non collegato")
    latest = (state["update"] or {}).get("latest")
    show("Versione nuova", f"{latest}: becockpit aggiorna installa" if latest else "nessuna")
    if CONTAINER:
        return
    show("Wi-Fi", wifi_now())
    show("IP", run("hostname", "-I").split(" ")[0] or "nessuno")
    show("Bluetooth", ("Mac abbinato" if bonded() else "Mac NON abbinato") + f", collegamento: {LINKS[settings['link']]}")
    try:
        show("Tastiera C3", c3_text(call("/api/c3", {"action": "status"})["reply"]))
    except Stop as exc:
        show("Tastiera C3", exc)
    show("Schermo", screens())
    temperature, power = run("vcgencmd", "measure_temp").removeprefix("temp=").replace("'", " °"), run("vcgencmd", "get_throttled")
    show("Temperatura", temperature or "sconosciuta")
    if power:
        bits = int(power.split("=")[1], 16)
        show("Alimentazione", "buona" if not bits & 0x50005 else "INSUFFICIENTE adesso" if bits & 5 else "c'è stato un calo dall'accensione")
    try:
        kind, lines, problems = disk_report()
        show(kind, "DA CONTROLLARE: becockpit disco" if problems else f"nessun errore, {lines[1][1]}")
    except Stop as exc:
        show("Disco", exc)
    show("Sistema", system_text(sistema.read()))
    show("Acceso da", uptime())


DISK_ERRORS = re.compile(r"I/O error|EXT4-fs (error|warning)|critical (medium|target) error|mmc\d+: .*(error|timeout|timed out)|nvme\S* .*(timeout|reset controller)", re.I)


def smart_lines(data):
    """Righe e problemi dal rapporto di smartctl (JSON): gli SSD dicono la loro usura, le microSD no."""
    lines, problems = [], []
    passed = (data.get("smart_status") or {}).get("passed")
    if passed is None:
        return [("Salute", "questo SSD, collegato così, non la comunica")], []
    lines.append(("Salute", "buona, secondo l'SSD" if passed else "l'SSD segnala un GUASTO"))
    if not passed:
        problems.append("L'SSD dice che si sta guastando")
    nvme = data.get("nvme_smart_health_information_log") or {}
    table = {a["id"]: a for a in (data.get("ata_smart_attributes") or {}).get("table", [])}
    used = nvme.get("percentage_used")
    if used is None:  # SATA: la vita che resta e' il valore normalizzato, con numeri diversi secondo la marca
        left = next((table[i]["value"] for i in (231, 233, 177) if i in table and table[i]["value"] <= 100), None)
        used = None if left is None else 100 - left
    if used is not None:
        lines.append(("Usura", f"{used}% della vita prevista"))
        if used >= 90:
            problems.append("L'SSD è quasi a fine vita")
    bad = nvme.get("media_errors") or sum(table[i]["raw"]["value"] for i in (197, 198) if i in table)
    if bad:
        problems.append(f"L'SSD ha {bad} errori di lettura")
    heat = (data.get("temperature") or {}).get("current")
    if heat is not None:
        lines.append(("Temperatura", f"{heat} °C"))
    hours = (data.get("power_on_time") or {}).get("hours")
    if hours is not None:
        lines.append(("Ore di lavoro", hours))
    return lines, problems


def root_disk():
    """Partizione e disco da cui parte il sistema, per esempio mmcblk0p2 e mmcblk0."""
    part = run("findmnt", "-no", "SOURCE", "/").removeprefix("/dev/")
    name = run("lsblk", "-no", "PKNAME", f"/dev/{part}").split("\n")[0].strip() if part else ""
    if not name:
        raise Stop("non riesco a capire quale sia")
    return part, name


def disk_report():
    """Tipo di disco, righe da mostrare (la seconda e' lo spazio) e problemi trovati. Legge soltanto."""
    part, name = root_disk()
    device, ext4 = Path(f"/sys/block/{name}/device"), Path(f"/sys/fs/ext4/{part}")

    def read(path):
        try:
            return path.read_text().strip()
        except OSError:
            return ""
    kind = "MicroSD" if name.startswith("mmcblk") else "SSD" if read(Path(f"/sys/block/{name}/queue/rotational")) == "0" else "Disco"
    size, free = shutil.disk_usage("/").total, shutil.disk_usage("/").free
    made = read(device / "date")
    lines = [("Modello", (read(device / "name") or read(device / "model") or "sconosciuto") + (f", fabbricata {made}" if made else "")),
             ("Spazio", f"liberi {free / 1e9:.1f} GB su {size / 1e9:.0f}")]
    problems = ["È quasi piena"] if free < size * 0.1 else []
    if "ro" in run("findmnt", "-no", "OPTIONS", "/").split(","):
        problems.append("Si può solo leggere: di solito succede dopo un guasto")
    count = read(ext4 / "errors_count")
    lines.append(("Archivio file", "non controllabile" if not count else "nessun errore registrato" if count == "0" else f"{count} ERRORI registrati"))
    if count not in ("", "0"):
        problems.append("Il sistema ha registrato errori sui file")
    messages = run("journalctl", "-k", "-b", "--no-pager", "-o", "cat")
    bad = [line for line in messages.splitlines() if DISK_ERRORS.search(line)]
    lines.append(("Dall'accensione", "messaggi non leggibili" if not messages else f"{len(bad)} ERRORI di lettura o scrittura" if bad else "nessun errore di lettura o scrittura"))
    if bad:
        problems.append("Ultimo errore: " + bad[-1][:110])
    written = read(ext4 / "lifetime_write_kbytes")
    if written:
        lines.append(("Scritti finora", f"{int(written) / 1e6:.0f} GB, da quando è stata preparata"))
    if kind == "MicroSD":
        lines.append(("Usura", "le microSD non la comunicano: la si vede solo dagli errori"))
    elif not shutil.which("smartctl", path="/usr/sbin:/usr/bin:/sbin"):
        lines.append(("Usura", "per leggerla:  sudo apt install smartmontools"))
    else:
        try:
            more, found = smart_lines(json.loads(run("sudo", *(["-n"] if ASKED else []), "smartctl", "-j", "-H", "-A", f"/dev/{name}") or "{}"))
        except ValueError:
            more, found = [("Salute", "non leggibile")], []
        lines += more
        problems += found
    return kind, lines, problems


def disk(action=""):
    raspberry()
    if action not in ("", "prova"):
        raise Stop("Si usa:  becockpit disco [prova]")
    kind, lines, problems = disk_report()
    print(f"  {kind}")
    for name, value in lines:
        show(name, value)
    if action:
        problems += disk_trial()
    print()
    for problem in problems:
        print("  ATTENZIONE:", problem)
    print("  Fai subito una copia:  becockpit copie salva > profili.json  e prepara un disco nuovo." if problems else "  Nessun problema trovato.")
    if problems:
        raise Stop("Da controllare.")


def disk_trial():
    """Legge tutto il disco e confronta i file di sistema con gli originali. Non scrive niente."""
    name, problems = root_disk()[1], []
    print("\n  Leggo tutto il disco, alcuni minuti. Ctrl+C per fermare.", flush=True)
    if subprocess.run(["sudo", "nice", "ionice", "-c3", "dd", f"if=/dev/{name}", "of=/dev/null", "bs=4M", "status=progress"]).returncode:
        problems.append("La lettura si è fermata: una parte del disco non si legge, oppure l'hai interrotta")
    print("  Confronto i file di sistema con gli originali.", flush=True)
    found = subprocess.run(["sudo", "nice", "ionice", "-c3", "dpkg", "--verify"], capture_output=True, text=True).stdout.splitlines()
    missing = [line.split()[-1] for line in found if line.startswith("missing")]
    changed = [line.split()[-1] for line in found if not line.startswith("missing") and " c " not in line]
    show("File mancanti", len(missing))
    show("File diversi", len(changed))
    for path in (missing + changed)[:12]:
        print("   ", path)
    if missing or changed:
        print("  Non è per forza un guasto: alcuni li cambia Raspberry Pi OS.")
    return problems


def pin(action=""):
    if action == "nuovo":
        raspberry()
        sure("Cambio il PIN? Tutti i dispositivi dovranno rientrare.")
        path = DATA / "config.json"
        if subprocess.run(["sudo", "systemctl", "stop", "becockpit"]).returncode:  # il programma riscrive il file: va fermato prima
            raise Stop("Non riesco a fermare il programma.")
        try:
            config = json.loads(path.read_text("utf-8"))
            config["pin"] = f"{secrets.randbelow(10 ** 6):06d}"
            fresh = path.with_suffix(".nuovo")
            with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
                json.dump(config, file, ensure_ascii=False, indent=2)
            os.replace(fresh, path)
            (DATA / "sessions.json").unlink(missing_ok=True)
        finally:
            subprocess.run(["sudo", "systemctl", "start", "becockpit"])
        for _ in range(20):
            try:
                return pin()
            except Stop:
                time.sleep(0.5)
    elif action:
        raise Stop("Si usa:  becockpit pin   oppure   becockpit pin nuovo")
    answer = call("/api/pin")
    show("Indirizzo", answer["address"])
    show("PIN", answer["pin"])


def token():
    print(json.loads((DATA / "config.json").read_text("utf-8"))["device_token"])
    print("È segreto: chi lo ha può premere tasti sul Mac. Nell'app: Imposta token…", file=sys.stderr)


def wifi(action="", *name):
    raspberry()
    if not action:
        show("Wi-Fi", wifi_now())
        show("IP", run("hostname", "-I").split(" ")[0] or "nessuno")
    elif action == "elenco":
        subprocess.run(["sudo", *(["-n"] if ASKED else []), "nmcli", "device", "wifi", "rescan"], stderr=subprocess.DEVNULL)
        time.sleep(3)
        subprocess.run(["nmcli", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "no"])
    elif action == "collega" and name:
        sure(f"Passo alla rete {' '.join(name)}? Se sei in ssh, il collegamento cade.")
        if subprocess.run(["sudo", "nmcli", "--ask", "device", "wifi", "connect", " ".join(name)]).returncode:
            raise Stop("Non riuscito.")
    else:
        raise Stop("Si usa:  becockpit wifi [elenco | collega NOME]")


def choose(name):
    """Computer dell'elenco con questo nome; senza nome, quello in uso."""
    state = call("/api/state")
    found = [c for c in state["settings"]["computers"] if (c["name"].lower() == " ".join(name).lower() if name else c["id"] == state["computer"]["id"])]
    if not found:
        raise Stop("Nessun computer con questo nome. L'elenco:  becockpit computer")
    return found[0]


def computer(*name):
    if name:
        call("/api/computer", {"target": choose(name)["id"]})
    state = call("/api/state")
    seen = (state["computers"] or {}).get("seen", {})
    for item in state["settings"]["computers"]:
        used = item["id"] == state["computer"]["id"]
        here = state["device"] if used else seen.get(item["id"])
        show(item["name"], ("in uso, " if used else "") + ("collegato" if here else "non risponde"))


def follow(done=("ask", "done", "failed")):
    """Racconta l'abbinamento in corso, fino al numero da confermare o alla fine."""
    shown, end = "", time.monotonic() + 65  # il terminale della pagina aspetta 75 secondi
    while time.monotonic() < end:
        now = call("/api/bluetooth", {"action": "status"})["state"]
        if now.get("text", "") != shown:
            shown = now.get("text", "")
            print(f"  {shown}", flush=True)
        if now.get("step", "failed") in done:
            return now
        time.sleep(1)
    raise Stop("Ci sta ancora provando. Guarda:  becockpit bluetooth")


def bluetooth(action="", *name):
    raspberry()
    if not action:
        state, found = call("/api/state"), call("/api/bluetooth", {"action": "status"})
        for item in state["settings"]["computers"]:
            if item["id"] in found["bonds"]:
                show(item["name"], "abbinato" if found["bonds"][item["id"]] else "NON abbinato: becockpit bluetooth abbina")
        show("In uso", state["via"] if state["device"] else "computer non collegato")
        show("Collegamento", LINKS[state["settings"]["link"]])
        if found["state"].get("text"):
            show("Abbinamento", found["state"]["text"] + (f" Numero: {found['state']['code']}" if found["state"].get("code") else ""))
    elif action in ("cerca", "abbina"):
        call("/api/bluetooth", {"action": "find" if action == "cerca" else "pair", "id": choose(name)["id"]})
        now = follow()
        if now.get("step") == "ask":
            print(f"\n  Numero sul Raspberry:  {now['code']}\n")
            if ASKED or not sys.stdin.isatty():  # terminale della pagina: la risposta e' un altro comando
                return print("  Se sul Mac è uguale scrivi entro un minuto:  bluetooth conferma\n  Altrimenti:  bluetooth annulla")
            same = input("  Sul Mac c'è lo stesso numero? [s/N] ").strip().lower() in ("s", "si", "sì")
            call("/api/bluetooth", {"action": "answer", "yes": same})
            follow(("done", "failed"))
    elif action == "conferma" and not name:
        call("/api/bluetooth", {"action": "answer", "yes": True})
        follow(("done", "failed"))
    elif action == "annulla" and not name:
        call("/api/bluetooth", {"action": "cancel"})
        print("  Annullato.")
    elif action == "dimentica":
        item = choose(name)
        sure(f"Dimentico l'abbinamento Bluetooth con {item['name']}?")
        call("/api/bluetooth", {"action": "forget", "id": item["id"]})
        print("  Fatto. Toglilo anche dal Mac: Impostazioni di Sistema > Bluetooth.")
    else:
        raise Stop("Si usa:  becockpit bluetooth [cerca | abbina | conferma | annulla | dimentica]")


LINKS = {"auto": "rete, Bluetooth di riserva", "net": "solo rete", "ble": "solo Bluetooth"}


def link(action=""):
    raspberry()
    wanted = {"auto": "auto", "rete": "net", "bluetooth": "ble"}
    if action:
        if action not in wanted:
            raise Stop("Si usa:  becockpit collegamento [auto | rete | bluetooth]")
        call("/api/settings", {"link": wanted[action]}, "PUT")
    show("Collegamento", LINKS[call("/api/state")["settings"]["link"]])


def c3(action="stato"):
    raspberry()
    actions = {"stato": "status", "accendi": "on", "spegni": "off", "abbina": "pair", "dimentica": "forget"}
    if action not in actions:
        raise Stop("Si usa:  becockpit c3 [accendi | spegni | abbina | dimentica]")
    if action == "dimentica":
        sure("Dimentico tutti i computer abbinati al C3?")
    reply = call("/api/c3", {"action": actions[action]})["reply"]
    if reply.startswith("PASSKEY "):
        return print(f"  Entro 3 minuti, sul PC: Bluetooth > Aggiungi dispositivo > BeCockpit. Codice: {reply[8:]}")
    if not reply.startswith(("OK", "STATUS")):
        raise Stop(reply)
    time.sleep(0 if action == "stato" else 0.5)
    show("Tastiera C3", c3_text(call("/api/c3", {"action": "status"})["reply"]))


def copies(action="", name=""):
    if not action:
        for item in call("/api/backups")["backups"]:
            print(" ", item, "  ", f"{item[6:8]}/{item[4:6]}/{item[:4]} {item[9:11]}:{item[11:13]}")
    elif action == "salva":
        if sys.stdout.isatty():
            raise Stop("Indica il file:  becockpit copie salva > profili.json")
        json.dump(call("/api/export"), sys.stdout, ensure_ascii=False)
    elif action == "ripristina" and name:
        if name not in call("/api/backups")["backups"]:
            raise Stop("Copia inesistente. L'elenco:  becockpit copie")
        sure(f"Rimetto i profili della copia {name}?")
        call("/api/backups", {"restore": name})
        print("  Fatto.")
    else:
        raise Stop("Si usa:  becockpit copie [salva > FILE | ripristina NOME]")


def update(action=""):
    if action not in ("", "installa"):
        raise Stop("Si usa:  becockpit aggiorna [installa]")
    latest = call("/api/update", {"action": "check"})["latest"]
    if not latest:
        return print("  Hai già l'ultima versione.")
    if not action:
        return print(f"  C'è la versione {latest}. Per installarla:  becockpit aggiorna installa")
    sure(f"Installo la versione {latest}? Il Cockpit si riavvia.")
    call("/api/update", {"action": "install", "version": latest})
    print("  Avviato: fra un minuto controlla con  becockpit stato")


def system_text(data):
    if data is None:
        return "da preparare: software/sistema/installa.sh"
    if not data:
        return "mai controllato: becockpit sistema controlla"
    return ("IN CORSO: " if data["running"] else "") + data["text"] + (f" Di sicurezza: {data['security']}." if data["security"] and data["action"] == "controlla" else "") \
        + time.strftime(" (%d/%m %H:%M)", time.localtime(data["when"]))


def system(action=""):
    """Aggiornamenti del sistema: il lavoro lo fa systemd, qui si puo' anche chiudere."""
    raspberry()
    names = {"": "", "controlla": "check", "installa": "install"}
    if action not in names:
        raise Stop("Si usa:  becockpit sistema [controlla | installa]")
    if action:
        if action == "installa":
            sure("Aggiorno il sistema? Da pochi minuti a mezz'ora: non togliere la corrente.")
        began = int(time.time())
        call("/api/system", {"action": names[action]})
        if ASKED and action == "installa":
            return print("  Avviato, va avanti da solo. A che punto è:  becockpit sistema")
        last = ""
        while True:  # Ctrl+C ferma solo questo racconto, non l'aggiornamento
            time.sleep(1)
            data = sistema.read() or {}
            if data.get("when", 0) < began and not data.get("running"):
                if time.time() - began > 30:
                    raise Stop("Non è partito. Guarda: journalctl -u 'becockpit-sistema@*'")
                continue
            if not data["running"]:
                break
            if data["text"] != last:
                last = data["text"]
                print("  …", last, flush=True)
    data = sistema.read()
    show("Sistema", system_text(data))
    if data and not data["running"] and data["reboot"]:
        show("Riavvio", "consigliato: becockpit riavvia raspberry")
    elif data and not data["running"] and data["count"]:
        show("Per installarli", "becockpit sistema installa")


def log(action=""):
    raspberry()
    subprocess.run(["journalctl", "-u", "becockpit", "-n", "60", "--no-pager", "-o", "short", *(["-f"] if action == "segui" else [])])


def restart(what=""):
    raspberry()
    if what not in ("", "raspberry"):
        raise Stop("Si usa:  becockpit riavvia [raspberry]")
    if sistema.busy():
        raise Stop("Il sistema si sta aggiornando: aspetta che finisca.")
    if what:
        sure("Riavvio il Raspberry?")
    subprocess.run(["sudo", "/usr/bin/systemctl", "--no-block", *(["reboot"] if what else ["restart", "becockpit"])])
    print("  Riavvio in corso.")


def bash(action=""):
    """Accende o spegne la bash completa nella pagina web (shell.py). Si fa solo da qui, mai dalla pagina."""
    raspberry()
    mark = DATA / "bash-web-attiva"
    if ASKED or action not in ("", "attiva", "disattiva"):
        raise Stop("Si usa:  becockpit bash [attiva | disattiva]")
    if action == "attiva":
        sure("Accendo la bash completa nella pagina web? Chi ha PIN e password Linux comanda tutto il Raspberry.")
        mark.touch(mode=0o600)
    elif action:
        mark.unlink(missing_ok=True)
    show("Bash web", "ACCESA" if mark.exists() else "spenta")


def off():
    raspberry()
    if sistema.busy():
        raise Stop("Il sistema si sta aggiornando: aspetta che finisca.")
    sure("Spengo il Raspberry? Per riaccenderlo serve il suo tasto, o staccare e riattaccare la corrente.")
    subprocess.run(["sudo", "/usr/bin/systemctl", "--no-block", "poweroff"])


COMMANDS = {"stato": status, "pin": pin, "token": token, "wifi": wifi, "computer": computer, "bluetooth": bluetooth, "collegamento": link, "c3": c3, "schermo": screen,
            "disco": disk, "ssd": disk, "microsd": disk,
            "copie": copies, "aggiorna": update, "sistema": system, "log": log, "riavvia": restart, "spegni": off, "bash": bash}


def main(words):
    if not words or words[0] in ("aiuto", "help", "-h", "--help"):
        print(HELP)
        return 0
    command = COMMANDS.get(words[0])
    if not command:
        print(f'Non conosco "{words[0]}". L\'elenco:  becockpit', file=sys.stderr)
        return 2
    try:
        command(*words[1:])
        return 0
    except Stop as exc:
        print(f"  {exc}", file=sys.stderr)
    except TypeError:
        print("  Troppe parole. L'elenco:  becockpit", file=sys.stderr)
    except PermissionError:
        print("  Permesso negato: entra con l'utente che ha installato BeCockpit.", file=sys.stderr)
    except (KeyboardInterrupt, EOFError):
        print()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
