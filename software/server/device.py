# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collegamento con l'app per Mac o la S3 mini: comandi a righe firmati con HMAC, via rete o Bluetooth."""
import asyncio
import hashlib
import hmac
import re

import computers


def sign(token, nonce, seq, command):
    msg = f"{nonce} {seq} {command}".encode()
    return hmac.new(token.encode(), msg, hashlib.sha256).hexdigest()


class Refused(ConnectionError):
    """L'altro capo ha risposto, ma ha detto di no: il collegamento e' buono."""
    sent = True


class Device:
    def __init__(self, get_config, opener=None, check=True):
        self.patience = 3  # secondi; meno quando c'e' una riserva pronta
        self.check = check  # False: niente PING prima di ogni comando (via radio costa mezzo ritardo)
        self.get_config, self.opener = get_config, opener or self._tcp
        self.reader = self.writer = None
        self.nonce = ""
        self.seq = 0
        self.online = False
        self.addresses = None  # indirizzi del computer, se li dice: con due reti il browser puo' usarne un altro
        self.lock = asyncio.Lock()

    def close(self):
        if self.writer:
            self.writer.close()
        self.reader = self.writer = None
        self.online, self.addresses = False, None

    @property
    def peer(self):
        """Indirizzo IP del computer collegato; "" se non c'e' o se si passa dal Bluetooth."""
        found = self.writer.get_extra_info("peername") if self.writer else None
        return found[0] if isinstance(found, tuple) else ""

    async def owns(self, ip):
        """L'indirizzo e' del computer collegato? Con Wi-Fi e cavo insieme ne ha piu' di uno."""
        if not ip or ip == self.peer:
            return bool(ip)
        if self.addresses is None and self.online:
            try:
                reply = (await self.send("N", query=True)).split()  # la S3 e le app vecchie rispondono ERR
            except ConnectionError:
                return False
            self.addresses = set(reply[2:]) if reply[:2] == ["OK", "NET"] else set()
        return ip in (self.addresses or ())

    async def _tcp(self):
        cfg = self.get_config()
        return await asyncio.wait_for(asyncio.open_connection(cfg["device_host"], cfg["device_port"]), self.patience)

    async def _connect(self):
        self.reader, self.writer = await self.opener()
        hello = (await asyncio.wait_for(self.reader.readline(), 3)).decode().split()
        if len(hello) != 2 or hello[0] != "HELLO":
            raise ConnectionError("risposta inattesa dalla S3")
        self.nonce, self.seq = hello[1], 0

    async def _exchange(self, command, patience=3):
        self.seq += 1
        mac = sign(self.get_config()["device_token"], self.nonce, self.seq, command)
        self.writer.write(f"{self.seq} {command} {mac}\n".encode())
        await self.writer.drain()
        reply = (await asyncio.wait_for(self.reader.readline(), patience)).decode().strip()
        if not reply:
            raise ConnectionError("la S3 ha chiuso il collegamento")
        return reply

    async def send(self, command, query=False):
        """Restituisce la risposta. Con query=True un ERR non e' un errore di collegamento."""
        async with self.lock:
            sent, reply = False, "OK"
            try:
                if not self.writer or self.reader.at_eof():
                    self.close()
                    await self._connect()
                # Verifica il collegamento prima: un comando non va mai ripetuto.
                try:
                    pong = await self._exchange("PING", self.patience) if self.check or command == "PING" else "OK"
                except (OSError, asyncio.TimeoutError):
                    # Il Bluetooth lo ricollega watch_ble; con una riserva pronta si passa subito a quella.
                    if not self.check or self.patience < 3:
                        raise
                    self.close()
                    await self._connect()
                    pong = await self._exchange("PING")
                if pong != "OK":
                    raise ConnectionError(f"la S3 rifiuta i comandi ({pong}): controlla il token")
                if command != "PING":
                    sent = True
                    reply = await self._exchange(command)
                    if reply != "OK" and not query:
                        self.online = True
                        raise Refused(f"Comando rifiutato: {reply}")
                self.online = True
                return reply
            except Refused:
                raise
            except (OSError, asyncio.TimeoutError, ConnectionError) as exc:
                self.close()
                hint = " (il comando potrebbe essere già partito)" if sent else ""
                error = ConnectionError(f"Mac non raggiungibile: {exc or 'timeout'}{hint}")
                error.sent = sent
                raise error from exc

    async def chord(self, codes):
        await self.send("K " + ",".join(f"{c:02X}" for c in codes))

    async def media(self, usage):
        await self.send(f"C {usage:04X}")


class Link(Device):
    """Rete per prima, Bluetooth di riserva (config "link": auto, net, ble).
    Con "target" = pc i comandi vanno a un computer senza app, tramite S3 o C3. Un comando non parte mai due volte.
    Ogni computer ha il suo collegamento: un comando gia' partito per uno non puo' arrivare a un altro."""

    def __init__(self, get_config):
        self.get_config, self.devices = get_config, {}
        self.last = self.net
        self.save = lambda: None  # salva la configurazione (indirizzo Bluetooth del Mac)
        self.radio = self.ble = None
        try:
            import bt
            if bt.AVAILABLE:
                self.radio = bt.Radio(get_config)
                self.ble = Device(get_config, self.radio.take, check=False)
        except ImportError:  # senza python3-cryptography resta la rete
            pass

        try:
            from c3 import C3
            self.c3 = C3()
        except ImportError:  # termios manca su Windows
            self.c3 = None

    def device(self, cid):
        def config():
            cfg = self.get_config()
            item = computers.find(cfg, cid)
            if not item:
                raise ConnectionError("computer tolto dall'elenco")
            return {**cfg, "device_host": item["host"], "device_port": item["port"]}
        if cid not in self.devices:
            self.devices[cid] = Device(config)
        return self.devices[cid]

    @property
    def net(self):
        return self.device(computers.app_id(self.get_config()))

    @property
    def pc(self):
        return self.device(computers.current(self.get_config()))

    def near(self):
        """Il Bluetooth e' collegato proprio al Mac in uso, e non a quello di prima?"""
        return not self.radio or self.radio.address == self.get_config().get("bt_address")

    def chosen(self):
        """Dopo un cambio di computer: lo stato mostrato e' subito il suo."""
        if self.get_config()["target"] == "pc":
            self.last = self.second()
        else:
            self.last = self.ble if self.ble and self.ble.online and self.near() and not self.net.online else self.net

    @property
    def nonce(self):
        return self.last.nonce

    @property
    def online(self):
        return self.last.online

    @property
    def peer(self):
        return self.last.peer

    async def owns(self, ip):
        return await self.last.owns(ip)

    @property
    def via(self):
        return "bluetooth" if self.last is self.ble and self.last.online else "rete"

    def close(self):
        for device in self.devices.values():
            device.close()
        if self.ble:
            self.ble.close()
        if self.c3:
            self.c3.close()

    async def send(self, command, query=False):
        if self.get_config()["target"] == "pc":
            self.last = self.second()
            return await self.last.send(command, query)
        mode = self.get_config().get("link", "auto")
        spare = self.ble if self.ble and self.ble.online and self.near() and mode != "net" else None
        net = self.net
        if mode == "ble" and not spare:
            raise ConnectionError("Bluetooth non collegato al Mac")
        if mode != "ble" and (net.online or not spare):
            net.patience = 1.2 if spare else 3
            self.last, start = net, asyncio.get_running_loop().time()
            try:
                return await net.send(command, query)
            except ConnectionError as exc:
                # Dopo un'attesa lunga un tasto non e' piu' voluto: meglio l'errore che un comando in ritardo.
                late = asyncio.get_running_loop().time() - start > 1.5
                if getattr(exc, "sent", False) or late or not spare or net is not self.net:  # o si e' cambiato computer
                    raise
        self.last = spare
        return await spare.send(command, query)

    def second(self):
        return self.c3 if self.get_config()["pc_link"] == "c3" and self.c3 else self.pc

    async def present(self, cid):
        """Il computer risponde? Non cambia quello in uso."""
        try:
            item = computers.find(self.get_config(), cid) or {}
            if item.get("kind") == "c3":
                return bool(self.c3) and "pc=1" in await self.c3.ask("STATUS")
            if not (cid == computers.app_id(self.get_config()) and self.ble and self.ble.online and self.near()):
                await self.device(cid).send("PING")
            return True
        except ConnectionError:
            return False

    async def watch_net(self):
        """Mentre si usa il Bluetooth, controlla se la rete e' tornata."""
        while True:
            await asyncio.sleep(5)
            if self.via == "bluetooth" and not self.net.online and self.get_config().get("link", "auto") == "auto":
                try:
                    await self.net.send("PING")
                except ConnectionError:
                    pass

    async def learn_address(self):
        cid, net = computers.app_id(self.get_config()), self.net
        if net.online:
            reply = await net.send("V", query=True)  # la S3 e le app vecchie rispondono ERR
            found = re.fullmatch(r"OK BT ((?:[0-9A-F]{2}:){5}[0-9A-F]{2})", reply)
            if found and computers.remember_bluetooth(self.get_config(), cid, found[1]):
                self.save()

    async def watch_ble(self):
        """Tiene pronto il Bluetooth. La ricerca e' lenta: mai mentre qualcuno aspetta un tasto."""
        wait, shown = 5, ""
        while self.ble:
            if self.ble.writer and not self.near():  # si comanda un altro Mac: via da quello di prima
                self.ble.close()
                await self.radio.stop()
            if not self.get_config().get("bt_address") and not self.net.online:
                await asyncio.sleep(1)  # l'indirizzo del Mac arriva via rete, la prima volta
                continue
            try:
                if self.get_config().get("link", "auto") == "net":
                    if self.ble.writer:
                        self.ble.close()
                        await self.radio.stop()
                else:
                    if not self.ble.online:
                        await self.learn_address()
                        await self.radio.open()
                        await self.ble.send("PING")
                        shown = ""
                        print("Bluetooth: collegato", flush=True)
                    else:
                        await self.ble.send("PING")
                    wait = 5
            except ConnectionError as exc:
                if str(exc) != shown:
                    shown = str(exc)
                    print("Bluetooth:", exc, repr(exc.__cause__), flush=True)
                wait = min(wait * 2, 40)
            except Exception as exc:  # la riserva non deve fermare la pulsantiera
                print("Bluetooth, errore imprevisto:", repr(exc), flush=True)
                wait = 40
            # Con la rete attiva si insiste poco; se cade si riprova subito.
            for passed in range(wait):
                await asyncio.sleep(1)
                if self.ble.writer and not self.near():
                    break
                if passed >= 1 and not self.ble.online and not self.net.online:
                    break
