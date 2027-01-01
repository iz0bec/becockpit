#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Disegna docs/img/schema-collegamenti.svg: tasti e manopola sui piedini del Raspberry.
I piedini sono letti da software/server/gpio.py, cosi' schema e programma non possono divergere."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
code = (ROOT / "software/server/gpio.py").read_text("utf-8")
keys = [int(n) for n in re.search(r"KEY_PINS = \[(.*?)\]", code)[1].split(",")]
enc_a, enc_b, push = map(int, re.search(r"ENC_A, ENC_B, ENC_PUSH = (\d+), (\d+), (\d+)", code).groups())
# GPIO -> piedino del connettore a 40 pin; massa e alimentazioni
PIN = {2: 3, 3: 5, 4: 7, 14: 8, 15: 10, 17: 11, 18: 12, 27: 13, 22: 15, 23: 16, 24: 18, 10: 19, 9: 21, 25: 22, 11: 23, 8: 24, 7: 26,
       5: 29, 6: 31, 12: 32, 13: 33, 19: 35, 16: 36, 26: 37, 20: 38, 21: 40}
GND, V5, V3 = {6, 9, 14, 20, 25, 30, 34, 39}, {2, 4}, {1, 17}
COLOR = ["#e11d48", "#ea580c", "#ca8a04", "#16a34a", "#0284c7", "#7c3aed"]
BLACK, RED = "#1f2937", "#dc2626"
out = []


def add(text):
    out.append(text)


def label(x, y, text, size=15, anchor="start", color="#1f2937", weight=400):
    add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{text}</text>')


def wire(points, color, width=3.5):
    path = "M" + " L".join(f"{x} {y}" for x, y in points)
    add(f'<path d="{path}" fill="none" stroke="#fff" stroke-width="{width + 4}" stroke-linejoin="round"/>')
    add(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')


def dot(x, y, color=BLACK):
    add(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"/>')


# Connettore al centro: dispari a sinistra, pari a destra (piedino 1 in alto a sinistra).
CX, TOP, STEP = 575, 158, 36
def pos(pin):  # noqa: E302
    return (CX - 20 if pin % 2 else CX + 20, TOP + (pin - 1) // 2 * STEP)


used = {PIN[g]: COLOR[i] for i, g in enumerate(keys)} | {PIN[enc_a]: "#0f766e", PIN[enc_b]: "#be185d", PIN[push]: "#4338ca", 39: BLACK}
label(40, 48, "Collegamento dei tasti e della manopola", 27, weight=700)
label(40, 76, "Raspberry spento e scollegato mentre si collegano i fili. Mai 5 V su questi piedini.", 16, color=RED, weight=600)
add(f'<rect x="{CX - 50}" y="{TOP - 30}" width="100" height="{19 * STEP + 60}" rx="10" fill="#14532d"/>')
label(CX, TOP - 40, "Raspberry Pi 5, connettore a 40 piedini", 14, "middle", weight=600)

# Tasti dalla parte del loro piedino (dispari a sinistra, pari a destra): cosi' i fili non si incrociano.
bottom = TOP + 19 * STEP
GROUND, LEFT, RIGHT = bottom + 52, 50, 1130
sides = [[i for i, g in enumerate(keys) if PIN[g] % 2], [i for i, g in enumerate(keys) if not PIN[g] % 2]]
for side, members in enumerate(sides):
    bus = RIGHT if side else LEFT
    wire([(bus, 175), (bus, GROUND), (pos(39)[0] - 70, GROUND)], BLACK, 4.5)
    for n, i in enumerate(members):
        y, (px, py) = 175 + n * 82, pos(PIN[keys[i]])
        x = 980 if side else 110
        inner, outer, text = (x, x + 90, x - 10) if side else (x + 90, x, x + 100)
        lane = 748 + n * 20 if side else 460 - n * 22
        wire([(inner, y), (lane, y), (lane, py), (px, py)], COLOR[i])
        wire([(bus, y), (outer, y)], BLACK)
        dot(bus, y)
        add(f'<rect x="{x}" y="{y - 27}" width="90" height="54" rx="9" fill="#e5e7eb" stroke="#6b7280" stroke-width="2"/>')
        label(x + 45, y + 6, f"Tasto {i + 1}", 16, "middle", weight=700)
        dot(outer, y); dot(inner, y, COLOR[i])
        label(text, y - 9, f"GPIO {keys[i]} · piedino {PIN[keys[i]]}", 14, "end" if side else "start", COLOR[i], 700)
gx, gy = pos(39)
wire([(gx, gy), (gx - 70, gy), (gx - 70, GROUND)], BLACK, 4.5)
dot(gx - 70, GROUND)
label(LEFT + 14, GROUND - 10, "massa (GND), comune a tutti: piedino 39", 14, weight=600)

# Manopola a sinistra: i suoi piedini sono tutti nella fila dispari
EX, EY = 110, 560
add(f'<rect x="{EX}" y="{EY}" width="210" height="250" rx="14" fill="#e5e7eb" stroke="#6b7280" stroke-width="2"/>')
add(f'<circle cx="{EX + 75}" cy="{EY + 125}" r="54" fill="#9ca3af" stroke="#4b5563" stroke-width="3"/>')
label(EX + 75, EY + 121, "Manopola", 14, "middle", weight=700)
label(EX + 75, EY + 139, "EC11", 14, "middle", weight=700)
pads = [("A", EY + 40, "#0f766e", enc_a, 492), ("B", EY + 100, "#be185d", enc_b, 474),
        ("Press.", EY + 165, "#4338ca", push, 456), ("GND", EY + 215, BLACK, None, 0)]
for name, y, color, gpio, lane in pads:
    label(EX + 198, y + 5, name, 14, "end", color, 700)
    if gpio is None:
        wire([(EX + 210, y), (400, y), (400, GROUND)], color)
        dot(400, GROUND)
    else:
        px, py = pos(PIN[gpio])
        wire([(EX + 210, y), (lane, y), (lane, py), (px, py)], color)
        label(EX + 222, y - 9, f"GPIO {gpio} · pied. {PIN[gpio]}", 14, color=color, weight=700)
    dot(EX + 210, y, color)

# Piedini sopra ai fili, con numero
for pin in range(1, 41):
    x, y = pos(pin)
    fill = used.get(pin, "#7f1d1d" if pin in V5 else "#fbbf24")
    add(f'<circle cx="{x}" cy="{y}" r="12" fill="{fill}" stroke="#fff" stroke-width="2"/>')
    label(x, y + 4, str(pin), 11, "middle", "#fff" if pin in used or pin in V5 else "#1f2937", 700)
label(CX + 62, pos(2)[1] + 5, "5 V: non usare", 14, color=RED, weight=700)
label(CX + 62, pos(4)[1] + 5, "5 V: non usare", 14, color=RED, weight=700)
label(CX - 62, pos(1)[1] + 5, "3,3 V", 14, "end", "#92400e", 700)

add('<g transform="translate(-25 336)">')
# Dettagli dei contatti
add('<rect x="770" y="190" width="380" height="320" rx="14" fill="#f8fafc" stroke="#cbd5e1" stroke-width="2"/>')
label(790, 222, "I contatti, visti da sotto", 17, weight=700)
add('<rect x="800" y="242" width="96" height="96" rx="8" fill="#e5e7eb" stroke="#6b7280" stroke-width="2"/><circle cx="848" cy="290" r="11" fill="#fff" stroke="#6b7280" stroke-width="2"/>')
dot(872, 262, "#e11d48"); dot(823, 275)
label(848, 360, "Switch MX", 14, "middle", weight=700)
label(848, 378, "2 contatti, senza verso", 12, "middle")
add('<rect x="980" y="256" width="110" height="76" rx="8" fill="#e5e7eb" stroke="#6b7280" stroke-width="2"/>')
for x, name, color in ((1008, "A", "#0f766e"), (1035, "GND", BLACK), (1062, "B", "#be185d")):
    dot(x, 332, color); label(x, 352, name, 12, "middle", color, 700)
for x, name, color in ((1014, "Press.", "#4338ca"), (1058, "GND", BLACK)):
    dot(x, 256, color); label(x, 246, name, 12, "middle", color, 700)
label(1035, 378, "EC11: 3 + 2 contatti", 13, "middle", weight=700)
for n, text in enumerate(("Con il modulo KY-040, al posto dell'EC11:", "CLK = A,  DT = B,  SW = pressione", "GND = massa,  + = 3,3 V (piedino 1), mai 5 V",
                          "Se gira al contrario, scambiare A e B.")):
    label(790, 418 + n * 24, text, 14, weight=700 if n == 0 else 400, color=RED if n == 2 else "#1f2937")
add('</g>')
height = GROUND + 40
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 {height}" font-family="Helvetica, Arial, sans-serif">'
       f'<title>Collegamento dei tasti e della manopola al Raspberry Pi 5</title><rect width="1180" height="{height}" fill="#fff"/>' + "\n".join(out) + "</svg>\n")
(ROOT / "docs/img/schema-collegamenti.svg").write_text(svg, "utf-8")
