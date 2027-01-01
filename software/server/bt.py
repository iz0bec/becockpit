# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Riserva via Bluetooth classico verso l'app per Mac: stessi comandi della rete, dentro un canale cifrato.

E' una porta seriale (RFCOMM). L'indirizzo del Mac arriva una volta via rete; il numero del canale si chiede al Mac
(SDP), perche' puo' cambiare a ogni avvio dell'app. Il formato e' descritto in app/bluetooth.swift.
"""
import asyncio
import os
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

SERVICE = bytes.fromhex("7b1f0a105c0e4c7b9a52be0c09170001")
AVAILABLE = hasattr(socket, "AF_BLUETOOTH") and hasattr(socket, "BTPROTO_RFCOMM") and os.path.isdir("/sys/class/bluetooth")


def bonded(address):
    """Abbinamento permanente? Senza, ogni tentativo farebbe comparire una richiesta sul Mac."""
    try:
        info = subprocess.run(["bluetoothctl", "info", address], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "Bonded: yes" in info


def find_channel(address):
    """Domanda SDP "dove risponde BeCockpit?": un pacchetto di richiesta e la ricerca del numero nella risposta."""
    pattern = b"\x35\x11\x1c" + SERVICE  # elenco con il solo identificativo di BeCockpit
    body = pattern + (1000).to_bytes(2, "big") + b"\x35\x03\x09\x00\x04" + b"\x00"  # attributo 4: protocolli
    with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP) as s:
        s.settimeout(8)
        s.connect((address, 1))
        s.send(b"\x06\x00\x01" + len(body).to_bytes(2, "big") + body)
        reply = s.recv(1024)
    at = reply.find(b"\x19\x00\x03\x08")  # RFCOMM, numero di un byte
    if at < 0 or at + 4 >= len(reply):
        raise ConnectionError("BeCockpit non risponde sul Bluetooth del Mac")
    return reply[at + 4]


class Channel:
    """Solo il formato, senza radio: byte in entrata -> righe, righe -> byte da spedire."""

    def __init__(self, token):
        self.token, self.buffer, self.mine, self.theirs = token, b"", None, None
        self.sent = self.received = 0

    @staticmethod
    def frame(body):
        return len(body).to_bytes(2, "big") + body

    def seal(self, line):
        self.sent += 1
        return self.frame(self.mine.encrypt((self.sent - 1).to_bytes(12, "big"), line.encode(), None))

    def feed(self, data):
        """Restituisce (righe ricevute, byte da spedire subito)."""
        self.buffer += data
        lines, out = [], b""
        while len(self.buffer) >= 2:
            size = int.from_bytes(self.buffer[:2], "big")
            if len(self.buffer) < size + 2:
                break
            body, self.buffer = self.buffer[2:size + 2], self.buffer[size + 2:]
            if self.mine is None:
                if size != 16:
                    raise ConnectionError("risposta inattesa via Bluetooth")
                own = os.urandom(16)

                def key(info):
                    return ChaCha20Poly1305(HKDF(SHA256(), 32, body + own, info).derive(self.token.encode()))
                self.mine, self.theirs = key(b"becockpit pi"), key(b"becockpit mac")
                out += self.frame(own)
                lines.append("HELLO " + body.hex())
                continue
            try:
                lines.append(self.theirs.decrypt(self.received.to_bytes(12, "big"), body, None).decode())
            except InvalidTag:
                raise ConnectionError("messaggio Bluetooth non valido: controlla il token") from None
            self.received += 1
        return lines, out


class Radio:
    """Un collegamento alla volta. open() e' lento e va chiamato solo in disparte; take() e' immediato."""

    def __init__(self, get_config):
        self.get_config = get_config
        self.thread = ThreadPoolExecutor(1)  # il collegamento blocca
        self.sock = self.task = self.streams = None
        self.address = ""  # Mac a cui si e' collegati

    def _link(self):
        address = self.get_config().get("bt_address")
        if not address:
            raise ConnectionError("indirizzo del Mac non ancora noto: serve la rete una volta")
        if not bonded(address):
            raise ConnectionError("Raspberry e Mac non sono abbinati: nessun tentativo")
        self.address = address
        channel = find_channel(address)
        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            sock.settimeout(8)
            sock.connect((address, channel))
        except OSError:
            sock.close()
            raise
        sock.setblocking(False)
        return sock

    async def open(self):
        await self.stop()
        try:
            self.sock = await asyncio.get_running_loop().run_in_executor(self.thread, self._link)
        except OSError as exc:
            raise ConnectionError(str(exc) or "nessuna risposta") from exc
        channel, reader = Channel(self.get_config()["device_token"]), asyncio.StreamReader()
        writer = Writer(channel, self.sock)
        self.task = asyncio.create_task(self._receive(self.sock, channel, reader, writer))
        self.streams = reader, writer

    async def _receive(self, sock, channel, reader, writer):
        try:
            while data := await asyncio.get_running_loop().sock_recv(sock, 4096):
                lines, out = channel.feed(data)
                if out:
                    await writer.raw(out)
                for line in lines:
                    reader.feed_data(line.encode() + b"\n")
            print("Bluetooth: chiuso dal Mac", flush=True)
        except (OSError, ConnectionError) as exc:
            print("Bluetooth interrotto:", exc, flush=True)
        finally:
            writer.closed = True
            reader.feed_eof()

    async def take(self):
        streams, self.streams = self.streams, None
        if not streams:
            raise ConnectionError("Bluetooth non collegato")
        return streams

    async def stop(self):
        self.streams = None
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        if self.sock:
            self.sock.close()
            self.sock = None


class Writer:
    """Quel poco di StreamWriter che serve a Device."""

    def __init__(self, channel, sock):
        self.channel, self.sock = channel, sock
        self.pending, self.closed = [], False

    def write(self, data):
        self.pending.append(data.decode().rstrip("\n"))

    async def drain(self):
        lines, self.pending = self.pending, []
        for line in lines:
            await self.raw(self.channel.seal(line))

    async def raw(self, data):
        if self.closed:
            raise ConnectionError("Bluetooth interrotto")
        await asyncio.wait_for(asyncio.get_running_loop().sock_sendall(self.sock, data), 3)

    def close(self):
        self.closed = True
