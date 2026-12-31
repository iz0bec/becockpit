# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""ESP32-C3 su USB: tastiera Bluetooth per i computer senza l'app. Protocollo in firmware/becockpit_c3."""
import asyncio
import glob
import os
import termios
import tty

from device import Refused

PORTS = "/dev/serial/by-id/*Espressif*"
REPLIES = ("OK", "ERR", "STATUS", "PASSKEY")


class C3:
    """Stessi metodi di Device. Solo tasti: alle domande per l'app del Mac risponde ERR da solo."""

    def __init__(self):
        self.fd, self.lines, self.buffer = None, None, b""
        self.online, self.nonce = False, "c3"
        self.lock = asyncio.Lock()

    def close(self):
        if self.fd is not None:
            asyncio.get_running_loop().remove_reader(self.fd)
            os.close(self.fd)
        self.fd, self.online, self.buffer = None, False, b""

    def _open(self):
        ports = glob.glob(PORTS)
        if not ports:
            raise ConnectionError("C3 non collegato alla USB del Raspberry")
        self.fd = os.open(ports[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        tty.setraw(self.fd, termios.TCSANOW)
        self.lines = asyncio.Queue()
        asyncio.get_running_loop().add_reader(self.fd, self._read)

    def _read(self):
        try:
            data = os.read(self.fd, 1024)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if not data:  # staccato
            return self.close()
        *lines, self.buffer = (self.buffer + data).split(b"\n")
        for line in lines:
            text = line.decode(errors="replace").strip()
            if text.startswith(REPLIES):  # la libreria Bluetooth scrive anche messaggi suoi: si saltano
                self.lines.put_nowait(text)

    async def ask(self, command):
        async with self.lock:
            try:
                if self.fd is None:
                    self._open()
                while not self.lines.empty():
                    self.lines.get_nowait()
                os.write(self.fd, command.encode() + b"\n")
                reply = await asyncio.wait_for(self.lines.get(), 1.5)
            except (OSError, asyncio.TimeoutError) as exc:
                self.close()
                raise ConnectionError(str(exc) or "il C3 non risponde") from exc
            self.online = True
            return reply

    async def send(self, command, query=False):
        if command != "PING" and command[:2] not in ("K ", "C "):
            await self.ask("PING")
            reply = "ERR il C3 invia solo tasti"
        else:
            reply = await self.ask(command)
        if reply != "OK" and not query:
            raise Refused("C3: " + reply.removeprefix("ERR "))
        return reply
