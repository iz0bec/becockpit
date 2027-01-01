# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bash completa nella pagina web. SPENTA per tutti: la accende solo chi entra nel Raspberry, con "becockpit bash attiva".
Oltre a PIN e HTTPS serve la password Linux dell'utente, chiesta da su: la stessa serratura di ssh."""
import asyncio
import contextlib
import fcntl
import getpass
import json
import os
import pty
import struct
import termios

from aiohttp import WSMsgType, web

MARK = "bash-web-attiva"  # file accanto a config.json: dalla pagina web non si puo' creare
IDLE, SESSIONS = 15 * 60, 2
active = set()


def command():
    return ["su", "-l", getpass.getuser()]


def enabled(data):
    return (data / MARK).is_file()


def resize(fd, cols, rows):
    if type(cols) is int and type(rows) is int and 2 <= cols <= 500 and 2 <= rows <= 300:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


async def ready(fd, write=False):
    loop = asyncio.get_running_loop()
    done = loop.create_future()
    add, remove = (loop.add_writer, loop.remove_writer) if write else (loop.add_reader, loop.remove_reader)
    add(fd, lambda: done.done() or done.set_result(None))
    try:
        await done
    finally:
        remove(fd)


async def output(fd, ws):
    while True:
        await ready(fd)
        try:
            data = os.read(fd, 32768)
        except BlockingIOError:
            continue
        except OSError:  # sessione finita
            return
        if not data:
            return
        await ws.send_bytes(data)


async def type_in(fd, data):
    while data:
        try:
            data = data[os.write(fd, data):]
        except BlockingIOError:
            await ready(fd, write=True)


async def keyboard(fd, ws):
    while True:
        message = await ws.receive(timeout=IDLE)
        if message.type != WSMsgType.TEXT:
            return
        item = json.loads(message.data)
        if isinstance(item.get("i"), str):
            await type_in(fd, item["i"].encode("utf-8", "replace"))
        elif isinstance(item.get("r"), list) and len(item["r"]) == 2:
            resize(fd, *item["r"])


async def session(request):
    """Il chiamante ha gia' controllato PIN, HTTPS e che la bash sia accesa."""
    if len(active) >= SESSIONS:
        raise web.HTTPTooManyRequests(text="Troppe bash aperte")
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=256 * 1024)
    active.add(ws)
    main = None
    try:
        await ws.prepare(request)
        main, side = pty.openpty()
        os.set_blocking(main, False)
        try:
            env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "HOME", "USER", "LOGNAME")}
            process = await asyncio.create_subprocess_exec(*command(), stdin=side, stdout=side, stderr=side, env={**env, "TERM": "xterm-256color"},
                                                           start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        finally:
            os.close(side)
        tasks = [asyncio.create_task(output(main, ws)), asyncio.create_task(keyboard(main, ws))]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            os.close(main)  # chiude la sessione: ai programmi arriva SIGHUP
            main = None
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(process.wait(), 5)
    finally:
        active.discard(ws)
        if main is not None:
            os.close(main)
        await ws.close()
    return ws
