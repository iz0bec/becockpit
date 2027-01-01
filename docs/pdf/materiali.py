#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Crea docs/MATERIALI.pdf: lista dei materiali con le foto e lo schema dei collegamenti.
Uso: python3 docs/pdf/materiali.py      Serve Google Chrome. Foto e licenze: docs/img/materiali/foto.json."""
import html
import json
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PHOTOS = ROOT / "docs/img/materiali"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
credits = json.loads((PHOTOS / "foto.json").read_text("utf-8"))

# (foto o disegno, quantita', nome, che cosa controllare, prezzo indicativo)
ELECTRONICS = [
    ("mx", "6", "Switch tipo MX", "Da tastiera meccanica. Entrano a scatto nei fori da 14 mm.", "3-14 € con copritasti"),
    ("keycap", "6", "Copritasti 1u", "Attacco a croce tipo MX.", ""),
    ("ec11", "1", "Manopola EC11 o modulo KY-040", "Con pressione, albero filettato e dado. Il foro del case è di 7,4 mm.", "2-5 €"),
    ("wire", "1 set", "Cavetti Dupont e filo sottile", "Femmina dal lato del Raspberry. Guaina termorestringente per le saldature.", "5 €"),
    ("push", "1", "Pulsante da 12 mm", "Momentaneo, non a scatto. È l'accensione.", "2-4 €"),
    ("jst", "1", "Cavetto XH2.54 a 2 pin", "Collega il pulsante alla X1201.", ""),
    ("x1201", "1", "Geekworm X1201", "Scheda di alimentazione a batterie, senza custodia.", "55 €"),
    ("18650", "2", "Celle 18650", "Non protette, testa piatta, uguali, di marca. Massimo 65,3 x 18,5 mm.", "12-20 €"),
    ("psu", "1", "Alimentatore USB-C 5 V 5 A", "Deve dare davvero 5 A a 5 V. Quello in foto è da 3 A: non basta.", "12-18 €"),
    ("usbc", "1", "Prolunga USB-C da pannello", "Con flangia, 5 A, tutti i fili (CC), 20-30 cm. In foto solo la spina.", "6-10 €"),
    ("sd", "1", "Prolunga microSD a cavo piatto", "Presa larga al massimo 13 mm.", "5-10 €"),
    ("ffc", "1", "Cavo DSI 22-15 pin", "Circa 20 cm. Può bastare quello del display.", ""),
]
MECHANICS = [
    ("petg", "circa 301 g", "PETG", "Più il materiale dei supporti.", ""),
    ("screws", "10 + 4", "Viti autofilettanti per plastica", "10 da M3x8 per il fondo, 4 da M2,5x6 per i fermi del display.", ""),
    ("msc", "4 + 2", "Viti a macchina", "4 da M2,5x10 per Raspberry e X1201; 2 da M3x8 con dadi per la presa USB-C.", ""),
    ("feet", "6", "Piedini adesivi in gomma", "Diametro 10 mm, alti almeno 5 mm: servono anche a far passare l'aria.", ""),
    ("glue", "1", "Colla cianoacrilica o epossidica", "Per unire i due gusci. Biadesivo o fascette per la presa microSD.", ""),
    ("label", "2", "Adesivi del progetto, facoltativi", "Circa 99 x 59 mm sotto il fondo, 93 x 33 mm sul retro.", ""),
]
OWNED = [
    ("pi5", "1", "Raspberry Pi 5", "Con dissipatore passivo e microSD.", ""),
    ("display", "1", "Display touch da 7 pollici", "Il case è disegnato per il Luckfox DSI 800 x 480.", ""),
    ("esp", "1", "ESP32-S3 o C3, facoltativo", "Solo per comandare un secondo computer senza app.", ""),
]
G, D, A = "#d1d5db", "#4b5563", "#9ca3af"
DRAWINGS = {
    "x1201": f'<rect x="12" y="26" width="96" height="62" rx="4" fill="#14532d"/><rect x="20" y="34" width="80" height="18" rx="9" fill="{A}"/><rect x="20" y="60" width="80" height="18" rx="9" fill="{A}"/><circle cx="17" cy="31" r="3" fill="#fff"/><circle cx="103" cy="31" r="3" fill="#fff"/><circle cx="17" cy="83" r="3" fill="#fff"/><circle cx="103" cy="83" r="3" fill="#fff"/>',
    "push": f'<rect x="44" y="50" width="32" height="40" fill="{A}"/><path d="M44 60h32M44 68h32M44 76h32" stroke="{D}"/><rect x="32" y="40" width="56" height="12" rx="3" fill="{D}"/><rect x="46" y="26" width="28" height="15" rx="4" fill="#dc2626"/><path d="M52 90v12M68 90v12" stroke="{D}" stroke-width="3"/>',
    "jst": f'<path d="M60 62C80 62 84 30 112 30M60 72C84 72 88 92 112 92" stroke="#dc2626" stroke-width="4" fill="none"/><path d="M60 72C84 72 88 92 112 92" stroke="#1f2937" stroke-width="4" fill="none"/><rect x="18" y="50" width="44" height="34" rx="3" fill="#f3f4f6" stroke="{D}" stroke-width="2"/><path d="M26 60h14M26 74h14" stroke="{D}" stroke-width="4"/>',
    "sd": f'<rect x="8" y="36" width="34" height="44" rx="3" fill="{D}"/><rect x="42" y="48" width="44" height="20" fill="{G}"/><path d="M42 53h44M42 58h44M42 63h44" stroke="{A}"/><path d="M86 42h20l6 7v26h-26z" fill="#1f2937"/>',
    "ffc": f'<rect x="12" y="50" width="96" height="20" fill="#f3f4f6" stroke="{A}"/><path d="M12 54h96M12 58h96M12 62h96M12 66h96" stroke="{A}"/><rect x="8" y="46" width="12" height="28" fill="#2563eb"/><rect x="100" y="49" width="12" height="22" fill="#2563eb"/>',
    "feet": "".join(f'<ellipse cx="{x}" cy="{y + 9}" rx="17" ry="8" fill="#111827"/><rect x="{x - 17}" y="{y}" width="34" height="9" fill="#111827"/><ellipse cx="{x}" cy="{y}" rx="17" ry="8" fill="{D}"/>' for x, y in ((36, 38), (82, 38), (36, 74), (82, 74))),
    "screws": "".join(f'<path d="M{x} 34v44l-4 12-4-12V34z" fill="{A}"/><path d="M{x - 10} 44l12 5M{x - 10} 54l12 5M{x - 10} 64l12 5M{x - 10} 74l12 5" stroke="{D}" stroke-width="2"/><rect x="{x - 14}" y="24" width="20" height="10" rx="4" fill="{D}"/>' for x in (38, 66, 94)),
    "msc": f'<rect x="32" y="36" width="10" height="52" fill="{A}"/><path d="M32 44h10M32 50h10M32 56h10M32 62h10M32 68h10M32 74h10M32 80h10" stroke="{D}"/><rect x="26" y="24" width="22" height="12" rx="4" fill="{D}"/><path d="M84 38l17 10v20l-17 10-17-10V48z" fill="{A}" stroke="{D}" stroke-width="2"/><circle cx="84" cy="58" r="8" fill="#fff" stroke="{D}" stroke-width="2"/>',
    "glue": f'<path d="M56 18h8l4 22H52z" fill="#dc2626"/><rect x="42" y="40" width="36" height="62" rx="7" fill="#f3f4f6" stroke="{D}" stroke-width="2"/><rect x="42" y="58" width="36" height="24" fill="#2563eb"/>',
    "label": f'<rect x="14" y="30" width="92" height="56" rx="6" fill="#f3f4f6" stroke="{A}" stroke-width="2"/><path d="M84 86l22-22v16a6 6 0 0 1-6 6z" fill="{G}"/><path d="M26 46h50M26 58h36" stroke="{D}" stroke-width="5"/>',
    "petg": f'<circle cx="60" cy="58" r="44" fill="{D}"/><circle cx="60" cy="58" r="36" fill="#ea580c"/><circle cx="60" cy="58" r="17" fill="{D}"/><circle cx="60" cy="58" r="9" fill="#fff"/>',
    "display": f'<rect x="10" y="26" width="100" height="64" rx="5" fill="#111827"/><rect x="17" y="33" width="86" height="50" fill="#1e3a5f"/>' + "".join(f'<rect x="{20 + c * 16.5}" y="{36 + r * 15}" width="14" height="12" rx="2" fill="#ea580c"/>' for r in range(3) for c in range(5)),
    "esp": f'<rect x="38" y="16" width="44" height="86" rx="4" fill="#1f2937"/><rect x="45" y="22" width="30" height="30" fill="{A}"/><rect x="50" y="92" width="20" height="14" rx="3" fill="{G}"/>',
    "keycap": f'<path d="M34 34h52l12 56H22z" fill="#e5e7eb" stroke="{D}" stroke-width="2"/><rect x="38" y="28" width="44" height="40" rx="6" fill="#f9fafb" stroke="{D}" stroke-width="2"/>',
    "18650": f'<rect x="14" y="30" width="86" height="24" rx="4" fill="#2563eb"/><rect x="100" y="36" width="5" height="12" fill="{A}"/><rect x="14" y="64" width="86" height="24" rx="4" fill="#2563eb"/><rect x="100" y="70" width="5" height="12" fill="{A}"/>',
}


def e(text):
    return html.escape(str(text), quote=True)


def cards(items):
    out = []
    for key, qty, name, note, price in items:
        if key in credits:
            similar = ' <span class="tag">modello simile</span>' if credits[key].get("simile") else ""
            picture = f'<img src="{(PHOTOS / (key + ".jpg")).as_uri()}" alt="">'
        else:
            similar, picture = ' <span class="tag">disegno</span>', f'<svg viewBox="0 0 120 120">{DRAWINGS[key]}</svg>'
        out.append(f'<div class="card"><div class="pic">{picture}</div><div class="qty">{e(qty)}</div><h3>{e(name)}</h3>'
                   f'<p>{e(note)}</p><p class="price">{e(price)}{similar}</p></div>')
    return '<div class="grid">' + "".join(out) + "</div>"


rows = "".join(
    f'<li><b>{e(c["pezzo"])}</b>: "{e(c["titolo"])}", {e(c["autore"])}, <a href="{e(c["licenza_url"])}">{e(c["licenza"])}</a>, '
    f'<a href="{e(c["pagina"])}">originale</a></li>' for c in credits.values())
STYLE = """@page{size:A4;margin:13mm 12mm}*{box-sizing:border-box}body{font:10.5pt/1.35 Helvetica,Arial,sans-serif;color:#1f2937;margin:0}
h1{font-size:23pt;margin:0 0 1mm}h2{font-size:14pt;margin:5mm 0 2mm;break-after:avoid}p{margin:0 0 2mm}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm}
.card{border:1px solid #cbd5e1;border-radius:3mm;padding:2mm 2.5mm;position:relative;break-inside:avoid}
.pic{height:25mm;display:flex;align-items:center;justify-content:center}.pic img{max-width:100%;max-height:25mm}.pic svg{height:25mm}
.qty{position:absolute;top:2mm;left:2mm;background:#1f2937;color:#fff;border-radius:2mm;padding:.5mm 2mm;font-weight:700;font-size:9.5pt}
h3{font-size:10pt;margin:1.5mm 0 .5mm}.card p{font-size:8.3pt;margin:0;color:#374151}.card .price{color:#6b7280;margin-top:.8mm}
.tag{border:1px solid #9ca3af;border-radius:1.5mm;padding:0 1mm;font-size:7pt;white-space:nowrap}
.warn{border-left:1.5mm solid #dc2626;background:#fef2f2;padding:2mm 3mm;margin:3mm 0;font-size:9.5pt}
.new{break-before:page}.scheme{width:100%;display:block;margin:2mm 0}ol{margin:1mm 0;padding-left:6mm}li{margin-bottom:.8mm}
.credits{font-size:7.5pt;color:#4b5563;padding-left:5mm}a{color:#1d4ed8}"""
page = f"""<!DOCTYPE html><html lang="it"><meta charset="utf-8"><title>BeCockpit: materiali e collegamenti</title><style>
{STYLE}</style>
<h1>BeCockpit: materiali e collegamenti</h1>
<p>Lista per costruire la pulsantiera e schema dei fili. Prezzi indicativi. Le foto servono a riconoscere il pezzo: marca e aspetto possono cambiare.</p>
<h2>Elettronica</h2>{cards(ELECTRONICS)}
<h2 class="new">Meccanica</h2>{cards(MECHANICS)}
<h2>La base</h2>{cards(OWNED)}
<div class="warn"><b>Batterie.</b> Una cella 18650 invertita, ammaccata o in corto può incendiarsi. Controllare due volte + e −.
Alimentare solo dalla USB-C della X1201, mai da quella del Raspberry. La parte con le batterie <b>non è ancora stata provata</b>: farla controllare a una persona qualificata prima dell'uso.</div>
<div class="new"></div><img class="scheme" src="{(ROOT / 'docs/img/schema-collegamenti.svg').as_uri()}" alt="Schema dei collegamenti">
<h2>In pratica</h2><ol><li>Spegnere il Raspberry e scollegarlo.</li>
<li>Montare switch e manopola nel case. Non servono circuito stampato, resistenze o diodi.</li>
<li>Unire tra loro con un filo un contatto di ogni tasto e i due GND della manopola: è la massa, al piedino 39.</li>
<li>Portare l'altro contatto di ogni tasto, e A, B e pressione della manopola, al piedino dello schema.</li>
<li>Con il tester controllare che nessun filo tocchi i 5 V (piedini 2 e 4).</li>
<li>Collegare e provare un solo tasto, poi gli altri.</li></ol>
<div class="warn">Il programma prevede questi collegamenti, ma con tasti e manopola veri <b>non sono ancora stati provati</b>.</div>
<h2>Crediti delle foto</h2><ul class="credits">{rows}</ul>
<p class="credits" style="padding:0">Foto ridotte e, dove serve, ritagliate. Disegni e schema: Bartolomeo SANTORO IZ0BEC.</p></html>"""


def print_pdf(page, target):
    """Stampa la pagina HTML in PDF con Chrome."""
    with tempfile.TemporaryDirectory() as tmp:
        source = pathlib.Path(tmp) / "pagina.html"
        source.write_text(page, "utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}/chrome", "--no-pdf-header-footer",
                        f"--print-to-pdf={target}", source.as_uri()], check=True, stderr=subprocess.DEVNULL, timeout=50)


if __name__ == "__main__":
    print_pdf(page, ROOT / "docs/MATERIALI.pdf")
