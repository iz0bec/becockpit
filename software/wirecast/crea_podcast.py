#!/usr/bin/env python3
# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Crea un progetto Wirecast di partenza per un podcast: python3 crea_podcast.py [cartella]

Usa lo stesso formato di tutorial.wcst, il documento di esempio di Wirecast. Le telecamere sono segnaposto:
ognuno ha le sue e si collegano da Wirecast. Non sovrascrive mai una cartella esistente.
"""
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

HERE = Path(__file__).resolve().parent
MAIN = [("Iniziamo tra poco", "inizio"), ("Sigla", "sigla"), ("Conduttore", "camera-conduttore"), ("Ospite", "camera-ospite"),
        ("Tutti insieme", "camera-larga"), ("Pausa", "pausa"), ("Fine", "fine")]
TITLES = [("Nome conduttore", "Nome e cognome", "Conduttore"), ("Nome ospite", "Nome e cognome", "Ospite"),
          ("Argomento", "Argomento della puntata", "")]
KIND = 'ro_media_type="1986618479"'  # "video", come nell'esempio


def document(folder):
    assets, shots = [], []

    def asset(name, uid, extra):
        assets.append(f"    <asset name={q(name)} unique_id={q(uid)} {extra} />")

    def shot(uid, zorder, inner, channel=1):
        shots.append(f'    <shot unique_id={q(uid)} event_type="2">\n      <event unique_id="one_quad" start_time="0" end_time="0" '
                     f'event_type="4" channel_id="{channel}" zorder="{zorder}">\n{inner}\n      </event>\n    </shot>')

    def picture(name, file, layer):
        uid = "podcast::" + file
        asset(name, uid + "_shot", f'type="shot" media-type="9" created_for_layer="{layer}" audio_tracks="0" video_tracks="1" still_image_tracks="1"')
        asset(file + ".png", uid, f'url={q(str(folder / (file + ".png")))} type="file" media-type="1" video_tracks="1" still_image_tracks="1"')
        return uid

    for name, file in MAIN:
        uid = picture(name, file, 2)
        shot(uid + "_shot", 2, f'        <event start_time="0" end_time="0" event_type="2" channel_id="1" unique_id={q(uid)}>'
             f'<event {KIND} start_time="0" end_time="0" event_type="1" channel_id="1" /></event>')
    uid = picture("Logo", "logo", 1)
    shot(uid + "_shot", 5, '        <event ro_respect_aspect_ratio="1" start_time="0" end_time="0" event_type="2" channel_id="1" '
         f'obj_pos="2.9,1.85" obj_scale="0.12,0.12" unique_id={q(uid)}>'
         f'<event {KIND} start_time="0" end_time="0" event_type="1" channel_id="1" /></event>', channel=2)
    for i, (name, first, second) in enumerate(TITLES):
        uid = f"podcast::titolo{i}"
        asset(name, uid + "_shot", 'type="shot" media-type="9" created_for_layer="5" audio_tracks="0" video_tracks="1" still_image_tracks="1" alpha_track_count="1" veil_track_count="1"')
        asset("", uid, 'type="veil" media-type="7" veil_track_count="1" alpha_track_count="1"')
        lines = "".join(f'<text text_id="{n}" text={q(text)} font_id="{font}" color="255,255,255" shadow="1" name="" />'
                        for n, (text, font) in enumerate(((first, "arial_36"), (second, "arial_24")), 1))
        shot(uid + "_shot", 10, '        <event event_type="2" channel_id="1" ro_respect_aspect_ratio="1" obj_pos="0,-1.95" obj_scale="1,0.1875" '
             f'unique_id={q(uid)}><veil_graphic category="plain" type="veil_template" name="Just Color" unique_id="veil_template-gray1" '
             'input_count="3" color="28,43,42,215" width="720" height="90" text=""><area flow="v" border="10,10,10,10">'
             f'{lines}</area></veil_graphic><event event_type="1" channel_id="1" {KIND} /></event>')
    return (f'<document version="4" original_document_path={q(str(folder / "Podcast.wcst"))} os="macosx">\n  <assets>\n' + "\n".join(assets)
            + "\n  </assets>\n  <shots>\n" + "\n".join(shots) + "\n  </shots>\n</document>\n")


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Movies" / "Podcast Wirecast").expanduser().absolute()
    if target.exists():
        sys.exit(f"Esiste già, non la tocco: {target}")
    shutil.copytree(HERE / "podcast", target)
    (target / "Podcast.wcst").write_text(document(target), encoding="utf-8")
    print("Creato:", target / "Podcast.wcst")
