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

  becockpit bluetooth              la riserva verso il Mac                         [R]
  becockpit bluetooth cerca        controlla se il Mac si vede                     [R]
  becockpit bluetooth abbina       abbinamento permanente con il Mac               [R]
  becockpit collegamento auto      rete, e Bluetooth di riserva (o: rete, bluetooth)  [R]

  becockpit c3                     la tastiera Bluetooth per i PC                  [R]
  becockpit c3 accendi | spegni | abbina | dimentica                               [R]

  becockpit schermo                schermo collegato?                              [R]
  becockpit schermo spegni         ferma la pagina sul display: senza schermo scalda di meno  [R]
  becockpit schermo accendi        la fa ripartire (succede anche al riavvio)      [R]

  becockpit copie                  copie automatiche dei profili
  becockpit copie salva > FILE     scrive tutti i profili in un file
  becockpit copie ripristina NOME  torna a una copia

  becockpit aggiorna               cerca una versione nuova
  becockpit aggiorna installa      la installa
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
    target = (state["computers"] or {}).get("target", "mac")
    show("Comanda", "Mac" if target == "mac" else settings["pc_name"])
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
    disk = shutil.disk_usage("/")
    show("MicroSD", f"liberi {disk.free / 1e9:.1f} GB su {disk.total / 1e9:.0f}")
    show("Acceso da", uptime())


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


def bluetooth(action=""):
    raspberry()
    if not action:
        state = call("/api/state")
        show("Mac", "abbinato" if bonded() else "NON abbinato: becockpit bluetooth abbina")
        show("In uso", state["via"] if state["device"] else "Mac non collegato")
        show("Collegamento", LINKS[state["settings"]["link"]])
    elif action in ("cerca", "abbina"):
        subprocess.run([sys.executable, str(Path(__file__).with_name("abbina.py")), *(["--cerca"] if action == "cerca" else [])])
    else:
        raise Stop("Si usa:  becockpit bluetooth [cerca | abbina]")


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


def log(action=""):
    raspberry()
    subprocess.run(["journalctl", "-u", "becockpit", "-n", "60", "--no-pager", "-o", "short", *(["-f"] if action == "segui" else [])])


def restart(what=""):
    raspberry()
    if what not in ("", "raspberry"):
        raise Stop("Si usa:  becockpit riavvia [raspberry]")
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
    sure("Spengo il Raspberry? Per riaccenderlo serve il suo tasto, o staccare e riattaccare la corrente.")
    subprocess.run(["sudo", "/usr/bin/systemctl", "--no-block", "poweroff"])


COMMANDS = {"stato": status, "pin": pin, "token": token, "wifi": wifi, "bluetooth": bluetooth, "collegamento": link, "c3": c3, "schermo": screen,
            "copie": copies, "aggiorna": update, "log": log, "riavvia": restart, "spegni": off, "bash": bash}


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
