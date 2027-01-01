#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Disegna docs/img/schema-elettrico.svg: alimentazione, Raspberry, display, tasti e manopola.
Dati della X1201 dal wiki Geekworm (X1201 e X1201_Hardware), letti il 01/01/2027."""
from schema import COLOR, PIN, ROOT, enc_a, enc_b, keys, push

INK, RED, BLUE, GREY = "#1f2937", "#dc2626", "#1d4ed8", "#6b7280"
out = []


def text(x, y, value, size=15, anchor="start", color=INK, weight=400):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{value}</text>')


def line(points, color=INK, width=2.5, dash=""):
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<path d="M{" L".join(f"{x} {y}" for x, y in points)}" fill="none" stroke="{color}" stroke-width="{width}"{extra}/>')


def box(x, y, w, h, title, sub="", fill="#f8fafc"):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{INK}" stroke-width="2.5"/>')
    text(x + w / 2, y + 25, title, 18, "middle", weight=700)
    if sub:
        text(x + w / 2, y + 44, sub, 12.5, "middle", GREY)


def gnd(x, y):
    line([(x, y), (x, y + 12)])
    for n, half in enumerate((13, 8, 3)):
        line([(x - half, y + 12 + n * 5), (x + half, y + 12 + n * 5)])


def dot(x, y, color=INK):
    out.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}"/>')


def switch(x, y, color=INK):
    """Contatto normalmente aperto, largo 60."""
    line([(x, y), (x + 14, y)], color)
    line([(x + 46, y), (x + 60, y)])
    line([(x + 14, y - 15), (x + 46, y - 15)])
    line([(x + 30, y - 15), (x + 30, y - 25)])
    for cx in (x + 16, x + 44):
        out.append(f'<circle cx="{cx}" cy="{y}" r="4" fill="#fff" stroke="{INK}" stroke-width="2"/>')


text(40, 48, "BeCockpit: schema elettrico completo", 30, weight=700)
text(40, 76, "Corrente solo dalla presa del case alla X1201. Mai dalla USB-C del Raspberry, mai 5 V sui GPIO.", 17, color=RED, weight=700)

# 1. Alimentazione
box(40, 130, 150, 120, "Alimentatore", "USB-C")
text(115, 205, "5 V, 5 A", 17, "middle", RED, 700)
box(250, 130, 150, 120, "Presa J1", "USB-C nel case")
text(325, 205, "prolunga 5 A,", 13, "middle")
text(325, 222, "tutti i fili (CC)", 13, "middle")
line([(190, 190), (250, 190)], RED, 5)
line([(400, 190), (490, 190)], RED, 5)
text(445, 178, "cavo USB-C", 12.5, "middle", RED)

# 2. X1201
box(490, 130, 270, 560, "Geekworm X1201", "alimentazione a batterie")
text(502, 195, "USB-C, ingresso", 14, weight=700)
text(502, 290, "Pulsante esterno", 14, weight=700)
text(502, 307, "XH2.54, 2 pin", 12.5, color=GREY)
text(502, 385, "5 V IN, XH2.54", 14, color=RED, weight=700)
text(502, 425, "5 V OUT x3, XH2.54", 14, color=RED, weight=700)
for y in (380, 420):  # non collegati
    line([(450, y), (490, y)], RED)
    line([(442, y - 8), (458, y + 8)], RED)
    line([(442, y + 8), (458, y - 8)], RED)
text(434, 385, "non usare", 14, "end", RED, 700)
text(434, 425, "non usare", 14, "end", RED, 700)
switch(330, 285)
line([(390, 285), (490, 285)])
line([(330, 285), (300, 285), (300, 325), (490, 325)])
text(320, 352, "S7 accensione, momentaneo", 13, "middle", weight=700)
# celle in parallelo
text(502, 505, "Portabatterie +", 14, weight=700)
text(502, 655, "Portabatterie −", 14, weight=700)
line([(490, 500), (270, 500)], RED, 4)
line([(490, 650), (270, 650)], INK, 4)
for x, name in ((270, "BT1"), (390, "BT2")):
    line([(x, 500), (x, 562)], RED, 4)
    line([(x, 578), (x, 650)], INK, 4)
    line([(x - 24, 562), (x + 24, 562)], RED, 4)
    line([(x - 12, 578), (x + 12, 578)], INK, 7)
    text(x + 30, 557, "+", 20, color=RED, weight=700)
    text(x + 30, 594, name, 15, weight=700)
    dot(x, 500, RED)
    dot(x, 650)
text(40, 560, "2 celle 18650", 15, weight=700)
text(40, 580, "non protette, testa piatta,", 13)
text(40, 597, "uguali, in parallelo.", 13)
text(40, 614, "Mai in serie, mai invertite.", 13, color=RED, weight=700)

# 3. Raspberry Pi 5
PX, PW = 960, 270
box(PX, 130, PW, 850, "Raspberry Pi 5", "connettore a 40 piedini")
links = [("5,1 V", "5 V", RED, 5), ("GND", "GND", INK, 5), ("batteria, SDA", "GPIO 2 · pied. 3", BLUE, 2.5),
         ("batteria, SCL", "GPIO 3 · pied. 5", BLUE, 2.5), ("presenza rete", "GPIO 6 · pied. 31", BLUE, 2.5),
         ("comando carica", "GPIO 16 · pied. 36", BLUE, 2.5)]
for n, (left, right, color, width) in enumerate(links):
    y = 215 + n * 42
    line([(760, y), (PX, y)], color, width)
    text(748, y + 5, left, 13, "end", color, 700)
    text(PX + 12, y + 5, right, 13, color=color, weight=700)
out.append(f'<rect x="812" y="193" width="96" height="255" rx="6" fill="#fff7ed" fill-opacity=".92" stroke="#ea580c" stroke-width="2" stroke-dasharray="6 4"/>')
for n, value in enumerate(("contatti", "a molla", "sotto la", "scheda:", "nessun filo")):
    text(860, 272 + n * 22, value, 14, "middle", "#9a3412", 700)
text(PX + 12, 505, "USB-C del Raspberry", 14, color=RED, weight=700)
line([(920, 500), (PX, 500)], RED)
line([(912, 492), (928, 508)], RED)
line([(912, 508), (928, 492)], RED)
text(904, 505, "non usare", 14, "end", RED, 700)

# 4. Tasti
RX = PX + PW
text(1470, 150, "Tasti S1-S6, tipo MX", 16, "middle", weight=700)
BUS = 1610
for i, gpio in enumerate(keys):
    y = 205 + i * 50
    line([(RX, y), (1440, y)], COLOR[i])
    text(RX - 10, y + 5, f"GPIO {gpio} · pied. {PIN[gpio]}", 13, "end", COLOR[i], 700)
    switch(1440, y, COLOR[i])
    text(1410, y - 9, f"S{i + 1}", 15, "middle", weight=700)
    line([(1500, y), (BUS, y)])
    dot(BUS, y)

# 5. Manopola
box(1400, 520, 150, 170, "Manopola", "EC11 o KY-040")
for name, gpio, y, color in (("A (CLK)", enc_a, 585, "#0f766e"), ("B (DT)", enc_b, 620, "#be185d"), ("Press. (SW)", push, 655, "#4338ca")):
    line([(RX, y), (1400, y)], color)
    text(RX - 10, y + 5, f"GPIO {gpio} · pied. {PIN[gpio]}", 13, "end", color, 700)
    text(1410, y + 5, name, 13, color=color, weight=700)
text(1542, 605, "GND", 13, "end", weight=700)
line([(1550, 600), (BUS, 600)])
dot(BUS, 600)
line([(BUS, 205), (BUS, 725), (RX, 725)], INK, 4)
text(RX - 10, 730, "GND · pied. 39", 13, "end", weight=700)
text(1420, 716, "massa comune di tasti e manopola", 13, "middle")
gnd(BUS, 725)
text(1600, 512, "KY-040: + a 3,3 V (pied. 1), mai a 5 V", 12.5, "end", color=RED, weight=700)

# 6. Display
box(1400, 780, 210, 170, 'Display 7"', "DSI, 800 x 480, touch")
text(RX - 10, 850, "DSI, 22 pin", 13, "end", BLUE, 700)
line([(RX, 845), (1400, 845)], BLUE, 6)
text(1315, 834, "cavo piatto 22-15 pin", 13, "middle", BLUE, 700)
text(1410, 850, "DSI, 15 pin", 13, color=BLUE, weight=700)
text(RX - 10, 895, "5 V · pied. 4", 13, "end", RED, 700)
text(RX - 10, 925, "GND · pied. 6", 13, "end", weight=700)
line([(RX, 890), (1400, 890)], RED, 2.5, "9 6")
line([(RX, 920), (1400, 920)], INK, 2.5, "9 6")
text(1410, 895, "+ 5 V", 13, color=RED, weight=700)
text(1410, 925, "GND", 13, weight=700)
text(1315, 940, "solo se il display ha", 12.5, "middle", GREY)
text(1315, 955, "il cavetto a 2 fili", 12.5, "middle", GREY)

# 7. microSD e USB
box(600, 760, 200, 80, "Prolunga microSD", "fessura del case")
line([(800, 800), (PX, 800)], BLUE, 5)
text(PX + 12, 805, "slot microSD", 13, color=BLUE, weight=700)
box(600, 880, 200, 80, "ESP32-C3", "facoltativo, Bluetooth")
line([(800, 920), (PX, 920)], BLUE, 3, "9 6")
text(PX + 12, 925, "porta USB", 13, color=BLUE, weight=700)

# 8. Note
out.append('<rect x="40" y="720" width="510" height="260" rx="10" fill="#fef2f2" stroke="#dc2626" stroke-width="2"/>')
text(60, 750, "Prima di dare corrente", 18, color=RED, weight=700)
for n, value in enumerate(("1. Pulsante S7 solo nel connettore del pulsante esterno:",
                           "    le prese 5 V hanno la stessa spina e andrebbero in corto.",
                           "2. Celle inserite prima di collegare l'alimentatore.",
                           "3. Display a 2 fili: verificare + e − sulla sua etichetta.",
                           "4. Con il tester: nessun contatto tra 5 V e massa,",
                           "    né tra 5 V e i piedini dei tasti.",
                           "5. Linea tratteggiata = collegamento facoltativo.")):
    text(60, 780 + n * 27, value, 15, color=INK)
text(40, 1018, "X1201: dati dal wiki Geekworm del 01/01/2027. Scheda non ancora provata in questo progetto: confrontare connettori e serigrafia con quella ricevuta.", 14, color=GREY)
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1660 1040" font-family="Helvetica, Arial, sans-serif"><title>Schema elettrico completo di BeCockpit</title>'
       '<rect width="1660" height="1040" fill="#fff"/>' + "\n".join(out) + "</svg>\n")
(ROOT / "docs/img/schema-elettrico.svg").write_text(svg, "utf-8")
