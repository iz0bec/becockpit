#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Crea docs/MANUALE-COMPLETO.pdf dai manuali in docs/*.md: un solo testo da tenere aggiornato.
Uso: python3 docs/pdf/manuale.py      Servono Google Chrome, pdftotext e "pip install markdown"."""
import html
import re
import subprocess

import markdown
import materiali as m
import schema_elettrico  # noqa: F401  ridisegna gli schemi dai piedini del programma

DOCS = m.ROOT / "docs"
version = re.search(r"ShortVersionString</key><string>([\d.]+)", (m.ROOT / "software/app/build.sh").read_text("utf-8"))[1]
PARTS = [("installazione", "Installazione", "MANUALE-INSTALLAZIONE.md"), ("uso", "Uso", "MANUALE-USO.md"), ("blender", "Blender", "BLENDER.md"), ("pc", "Su un PC, con ESP32", "USO-SU-PC.md"), ("materiali", "Materiali del dispositivo", None),
         ("montaggio", "Montaggio del dispositivo", "MONTAGGIO.md"), ("elettrico", "Schema elettrico del dispositivo", "SCHEMA-ELETTRICO.md")]
GITHUB = "https://github.com/iz0bec/becockpit/blob/main/docs/"
ids = {name: f"#{key}" for key, _, name in PARTS if name} | {"MATERIALI.pdf": "#materiali"}
toc = []


def convert(key, title, name):
    source = (DOCS / name).read_text("utf-8")
    source = re.sub(r"\A# .*\n", "", source)
    source = re.sub(r"^(?:Per l'uso di ogni giorno|Per installarla) c'è.*\n", "", source, flags=re.M)  # rimandi tra i file
    if key == "installazione":  # nel manuale unico lo schema dei fili sta gia' nella parte elettrica
        source, n = re.subn(r"!\[Schema dei collegamenti.*?\n\nLo schema è anche.*?\n", "Lo schema dei fili è nella [parte elettrica](SCHEMA-ELETTRICO.md).\n", source, flags=re.S)
        assert n == 1
    # GitHub e' piu' tollerante: qui serve una riga vuota prima degli elenchi e 8 spazi per il codice negli elenchi.
    lines = []
    for row in source.split("\n"):
        item = re.match(r"(\d+\.|-) ", row)
        if item and lines and lines[-1].strip() and not re.match(r"(\d+\.|-) |\s", lines[-1]):
            lines.append("")
        lines.append(" " + row if re.match(r" {7}\S", row) else row)
    body = markdown.markdown("\n".join(lines), extensions=["tables", "sane_lists"])

    def head(match):
        level, inner = match[1], match[2]
        plain = html.unescape(re.sub("<[^>]+>", "", inner))
        anchor = f"{key}-{len(toc)}"
        if level == "2":
            toc.append((2, anchor, plain))
        return f'<h{level} id="{anchor}">{inner}</h{level}>'
    body = re.sub(r"<h([23])>(.*?)</h\1>", head, body)
    body = body.replace('src="img/', f'src="{(DOCS / "img").as_uri()}/')

    def link(match):
        target = match[1]
        if target.startswith("#"):  # titolo dello stesso file
            number = re.match(r"#(\d+)-", target)
            found = next((a for _, a, t in toc if a.startswith(key) and number and t.startswith(number[1] + ".")), key)
            return f'href="#{found}"'
        return match[0] if "://" in target else f'href="{ids.get(target.split("#")[0], GITHUB + target)}"'
    return re.sub(r'href="([^"]+)"', link, body)


sections = []
for n, (key, title, name) in enumerate(PARTS, 1):
    toc.append((1, key, f"Parte {n}. {title}"))
    if name:
        body = convert(key, title, name)
    else:
        body = ("<p>Prezzi indicativi. Le foto servono a riconoscere il pezzo: marca e aspetto possono cambiare.</p>"
                f"<h2>Elettronica</h2>{m.cards(m.ELECTRONICS)}<h2>Meccanica</h2>{m.cards(m.MECHANICS)}<h2>La base</h2>{m.cards(m.OWNED)}")
    sections.append(f'<section class="{key}"><h1 id="{key}"><small>Parte {n}</small>{title}</h1>{body}</section>')
toc.append((1, "crediti", "Licenze e crediti"))
sections.append(f"""<section><h1 id="crediti">Licenze e crediti</h1>
<p><b>Bartolomeo SANTORO IZ0BEC</b></p><p>Software: GPL 3.0 o successiva. Case: CERN-OHL-S 2.0. Nome e icona BeCockpit non sono inclusi nelle licenze. Progetto fornito senza garanzia.</p>
<p>Mac, MacBook e Touch Bar sono nomi di Apple, che non ha alcun rapporto con questo progetto. Gli altri nomi appartengono ai rispettivi proprietari e indicano solo la compatibilità.</p>
<h2>Foto dei materiali</h2><ul class="credits">{m.rows}</ul><p class="credits" style="padding:0">Foto ridotte. Disegni e schemi: Bartolomeo SANTORO IZ0BEC.</p></section>""")
image = (DOCS / "img").as_uri()
STYLE = m.STYLE + """
@page{margin:16mm 14mm 17mm;@bottom-right{content:counter(page);font:9pt Helvetica;color:#6b7280}@bottom-left{content:"BeCockpit, manuale completo";font:9pt Helvetica;color:#6b7280}}
@page cover{margin:0;@bottom-right{content:""}@bottom-left{content:""}}@page wide{size:A4 landscape;margin:10mm 12mm 14mm}
.cover{page:cover;height:296mm;background:#0b0b0d;color:#fff;padding:26mm 18mm;break-after:page}.cover h1{font-size:44pt;margin:0;color:#fff;border:0}
.cover .slogan{font-size:23pt;font-weight:700;color:#ff9f0a;margin:3mm 0 12mm}.cover img{width:100%;border-radius:4mm}.cover p{font-size:13pt;color:#d1d1d6}
section{break-before:page}section h1{font-size:25pt;border-bottom:1mm solid #ea580c;padding-bottom:2mm;margin-bottom:5mm}section h1 small{display:block;font-size:11pt;color:#ea580c}
h3{font-size:12pt;margin:4mm 0 1mm;break-after:avoid}section p,section li{orphans:3;widows:3}table{border-collapse:collapse;width:100%;margin:2mm 0 4mm;font-size:9pt}
th,td{border:1px solid #cbd5e1;padding:1.3mm 2mm;text-align:left;vertical-align:top}th{background:#f1f5f9}tr,table{break-inside:avoid}
blockquote{border-left:1.5mm solid #dc2626;background:#fef2f2;margin:3mm 0;padding:2mm 4mm}blockquote p{margin:0}
pre{background:#f1f5f9;border-radius:2mm;padding:2.5mm 3.5mm;font-size:9pt;white-space:pre-wrap;break-inside:avoid}code{font-family:Menlo,monospace;font-size:.88em}
section p>img{display:block;max-width:100%;max-height:78mm;margin:2mm auto 3mm;border-radius:2mm}
.elettrico p>img{max-height:none;width:100%}.elettrico p.wide{page:wide;break-before:page;break-after:page;margin:0}.elettrico p.wide>img{width:auto;max-width:100%;max-height:178mm}
.toc{break-after:page}.toc a{display:flex;color:inherit;text-decoration:none;gap:2mm}.toc a::after{content:attr(data-page);order:3}.toc i{flex:1;border-bottom:1px dotted #9ca3af;margin-bottom:1mm}
.toc .l1{font-weight:700;margin-top:2.2mm;font-size:11pt}.toc .l2{padding-left:6mm;font-size:9.2pt;line-height:1.3}.materiali h2{margin-top:4mm}"""
body = "".join(sections)
full = re.compile(r"<p>(<img[^>]*schema-elettrico\.svg[^>]*>)</p>")
assert len(full.findall(body)) == 1
drawing = full.search(body)
body = body.replace(drawing[0], "")  # il disegno, grande e in orizzontale, prima della tabella dei piedini
spot = re.search(r'<h2 id="elettrico-\d+">I piedini usati', body).start()
body = body[:spot] + f'<p class="wide">{drawing[1]}</p>' + body[spot:]


def page(numbers):
    index = "".join(f'<a class="l{level}" href="#{anchor}" data-page="{numbers.get(anchor, "")}"><span>{html.escape(title)}</span><i></i></a>' for level, anchor, title in toc)
    return f"""<!DOCTYPE html><html lang="it"><meta charset="utf-8"><title>BeCockpit: manuale completo</title><style>{STYLE}</style>
<div class="cover"><h1>BeCockpit</h1><div class="slogan">Ridai la Touch Bar al tuo Mac e non solo...</div><img src="{image}/ipad-schermo.png" alt="">
<p style="margin-top:8mm"><b>Manuale completo</b><br>Sul tuo iPad o su un dispositivo costruito da te: il risultato non cambia.</p><p>Versione {version}</p><p>Bartolomeo SANTORO IZ0BEC</p>
<p style="font-size:9.5pt">Progetto in sviluppo, senza garanzia. Case stampato e collaudato dall'autore. Le parti non ancora provate dal vero sono segnalate.</p></div>
<div class="toc"><h1>Indice</h1>{index}</div>{body}</html>"""


target = DOCS / "MANUALE-COMPLETO.pdf"
m.print_pdf(page({}), target)
# Secondo giro: i numeri di pagina dell'indice si leggono dal PDF appena creato.
squeeze = lambda value: re.sub(r"\W+", "", value).lower()  # noqa: E731
pages = [squeeze(p) for p in subprocess.run(["pdftotext", "-layout", str(target), "-"], check=True, capture_output=True, text=True).stdout.split("\f")]
numbers, at = {}, 2
for level, anchor, title in toc:
    wanted = squeeze(title)
    at = next(i for i in range(at, len(pages)) if wanted in pages[i])
    numbers[anchor] = at + 1
m.print_pdf(page(numbers), target)
print("Pagine:", len(pages) - 1)
