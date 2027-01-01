# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Da scorciatoie e testo ai codici HID (posizione fisica dei tasti)."""

MODS = {"ctrl": 0xE0, "control": 0xE0, "shift": 0xE1, "alt": 0xE2, "option": 0xE2,
        "cmd": 0xE3, "win": 0xE3, "meta": 0xE3, "altgr": 0xE6}

NAMED = {"enter": 0x28, "esc": 0x29, "backspace": 0x2A, "tab": 0x2B, "space": 0x2C,
         "insert": 0x49, "home": 0x4A, "pageup": 0x4B, "delete": 0x4C, "end": 0x4D,
         "pagedown": 0x4E, "right": 0x4F, "left": 0x50, "down": 0x51, "up": 0x52,
         "printscreen": 0x46, "plus": None}
NAMED.update({f"f{i}": 0x3A + i - 1 for i in range(1, 13)})
NAMED.update({f"f{i}": 0x68 + i - 13 for i in range(13, 25)})

MEDIA = {"volup": 0xE9, "voldown": 0xEA, "mute": 0xE2, "playpause": 0xCD,
         "next": 0xB5, "prev": 0xB6, "stop": 0xB7, "brightup": 0x6F, "brightdown": 0x70}

_BASE = {c: (0x04 + i, ()) for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
_BASE.update({c: (0x1E + i, ()) for i, c in enumerate("1234567890")})
_BASE.update({c.upper(): (_BASE[c][0], (0xE1,)) for c in "abcdefghijklmnopqrstuvwxyz"})
_BASE.update({" ": (0x2C, ()), "\n": (0x28, ()), "\t": (0x2B, ())})


def _table(plain, shifted, altgr=None, altgr_shift=None):
    t = dict(_BASE)
    for group, mods in ((plain, ()), (shifted, (0xE1,)), (altgr or {}, (0xE6,)),
                        (altgr_shift or {}, (0xE6, 0xE1))):
        t.update({c: (u, mods) for c, u in group.items()})
    return t


US = _table(
    {"-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30, "\\": 0x31, ";": 0x33, "'": 0x34,
     "`": 0x35, ",": 0x36, ".": 0x37, "/": 0x38},
    {"!": 0x1E, "@": 0x1F, "#": 0x20, "$": 0x21, "%": 0x22, "^": 0x23, "&": 0x24,
     "*": 0x25, "(": 0x26, ")": 0x27, "_": 0x2D, "+": 0x2E, "{": 0x2F, "}": 0x30,
     "|": 0x31, ":": 0x33, '"': 0x34, "~": 0x35, "<": 0x36, ">": 0x37, "?": 0x38})

# Italiano (Windows; su Mac scegliere la sorgente "Italiano - PRO", da verificare)
IT = _table(
    {"\\": 0x35, "'": 0x2D, "ì": 0x2E, "è": 0x2F, "+": 0x30, "ù": 0x31, "ò": 0x33,
     "à": 0x34, "<": 0x64, ",": 0x36, ".": 0x37, "-": 0x38},
    {"!": 0x1E, '"': 0x1F, "£": 0x20, "$": 0x21, "%": 0x22, "&": 0x23, "/": 0x24,
     "(": 0x25, ")": 0x26, "=": 0x27, "?": 0x2D, "^": 0x2E, "é": 0x2F, "*": 0x30,
     "§": 0x31, "ç": 0x33, "°": 0x34, "|": 0x35, ";": 0x36, ":": 0x37, "_": 0x38,
     ">": 0x64},
    {"@": 0x33, "#": 0x34, "[": 0x2F, "]": 0x30, "€": 0x08},
    {"{": 0x2F, "}": 0x30})

LAYOUTS = {"it": IT, "us": US}


def parse_shortcut(text, layout="it"):
    """'cmd+shift+t' -> [0xE3, 0xE1, 0x17]. ValueError se non valida."""
    table = LAYOUTS[layout]
    parts = [p.strip().lower() for p in str(text).split("+")]
    if not parts or any(not p for p in parts):
        raise ValueError(f"scorciatoia non valida: {text!r} (per il tasto + scrivi 'plus')")
    codes = []
    for part in parts:
        if part in MODS:
            codes.append(MODS[part])
            continue
        if part == "plus":
            part = "+"
        if NAMED.get(part) is not None:
            codes.append(NAMED[part])
        elif part in table:
            usage, mods = table[part]
            codes.extend(mods)
            codes.append(usage)
        else:
            raise ValueError(f"tasto sconosciuto: {part!r}")
    codes = list(dict.fromkeys(codes))
    if sum(1 for c in codes if c < 0xE0) > 6:
        raise ValueError("troppi tasti insieme")
    return codes


def text_to_chords(text, layout="it"):
    table = LAYOUTS[layout]
    chords = []
    for ch in text:
        if ch not in table:
            raise ValueError(f"carattere non supportato: {ch!r}")
        usage, mods = table[ch]
        chords.append([*mods, usage])
    return chords
