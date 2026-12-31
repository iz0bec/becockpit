# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""BeCockpit per Blender: invia lo stato all'app per Mac ed esegue solo i comandi elencati qui sotto.

Parla con l'app su un socket locale del Mac (mai in rete). Non esegue mai codice ricevuto.
"""
import json
import math
import os
import socket
import time

import bpy
from mathutils import Quaternion, Vector

PATH = os.environ.get("BECOCKPIT_BLENDER_SOCKET",
                      os.path.expanduser("~/Library/Application Support/BeCockpit/blender.sock"))
MODES = {"OBJECT", "EDIT", "SCULPT"}
SELECT = ("VERT", "EDGE", "FACE")
SHADING = {"WIREFRAME", "SOLID", "MATERIAL", "RENDERED"}
BRUSH_FILE = "brushes/essentials_brushes-mesh_sculpt.blend/Brush/"
BRUSHES = {"draw": "Draw", "clay": "Clay Strips", "grab": "Grab", "smooth": "Smooth", "crease": "Crease Sharp",
           "inflate": "Inflate/Deflate", "snake": "Snake Hook", "scrape": "Scrape/Fill", "flatten": "Flatten/Contrast", "mask": "Mask"}
AXES = {"x": 0, "y": 1, "z": 2}


class Link:
    sock = None
    buffer = b""
    sent = ""
    retry = 0.0
    error = ""
    undo_at = 0.0   # un solo passo di Annulla per tutta la rotazione di una rotella
    undo_name = ""


def view3d():
    """La vista 3D piu' grande: nei timer Blender non ha un'area attiva."""
    best = None
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D" and (not best or area.width * area.height > best[1].width * best[1].height):
                best = (window, area)
    return best


def override():
    found = view3d()
    if not found:
        raise RuntimeError("serve una vista 3D aperta")
    window, area = found
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def scene():
    found = view3d()
    return found[0].scene if found else bpy.context.scene


def active():
    found = view3d()
    layer = found[0].view_layer if found else bpy.context.view_layer
    return layer.objects.active


def state():
    current, found, item = scene(), view3d(), active()
    tools = current.tool_settings
    out = {"v": 3, "mode": item.mode if item else "OBJECT", "name": item.name[:40] if item else "", "type": item.type if item else "",
           "sel": list(tools.mesh_select_mode), "snap": tools.use_snap,
           "prop": tools.use_proportional_edit if item and item.mode == "EDIT" else tools.use_proportional_edit_objects,
           "autokey": tools.use_keyframe_insert_auto, "frame": current.frame_current,
           "start": current.frame_start, "end": current.frame_end, "err": Link.error,
           "playing": any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows)}
    out["rendering"] = bpy.app.is_job_running("RENDER")
    if item and item.mode == "SCULPT" and tools.sculpt.brush:
        brush, size, strength = sculpt_brush()
        path = tools.sculpt.brush_asset_reference.relative_asset_identifier if tools.sculpt.brush_asset_reference else ""
        out.update(brush=next((k for k, v in BRUSHES.items() if path == BRUSH_FILE + v), ""), brush_name=brush.name[:40], size=size.size,
                   strength=round(strength.strength, 3), dig=brush.direction == "SUBTRACT", mirror=item.use_mesh_mirror_x)
    if item:
        out["loc"] = [round(v, 3) for v in item.location]
        out["rot"] = [round(math.degrees(v), 1) for v in item.rotation_euler] if len(item.rotation_mode) == 3 and item.rotation_mode != "XYZW" else None
        out["scale"] = [round(v, 3) for v in item.scale]
    if found:
        space = found[1].spaces.active
        out.update(shading=space.shading.type, overlay=space.overlay.show_overlays,
                   xray=space.shading.show_xray_wireframe if space.shading.type == "WIREFRAME" else space.shading.show_xray)
    return out


def sculpt_brush():
    """Pennello attivo e dove stanno dimensione e forza: nel pennello o comuni a tutti, come scelto in Blender."""
    item, sculpt = active(), scene().tool_settings.sculpt
    if not item or item.mode != "SCULPT" or not sculpt.brush:
        raise RuntimeError("scegli prima un pennello")
    shared = getattr(sculpt, "unified_paint_settings", None) or scene().tool_settings.unified_paint_settings
    return sculpt.brush, shared if shared.use_unified_size else sculpt.brush, shared if shared.use_unified_strength else sculpt.brush


# --- comandi ammessi -------------------------------------------------------

def do_mode(value):
    item = active()
    if value not in MODES:
        raise ValueError(value)
    if not item or (value != "OBJECT" and item.type != "MESH" and not (value == "EDIT" and item.type in {"CURVE", "SURFACE", "FONT", "META", "ARMATURE", "LATTICE"})):
        raise RuntimeError("seleziona prima un oggetto adatto")
    with override():
        bpy.ops.object.mode_set(mode=value)


def do_sel(value):
    item = active()
    if not item or item.type != "MESH":
        raise RuntimeError("seleziona prima una mesh")
    if item.mode != "EDIT":  # scorciatoia: un solo tocco anche da modalita' Oggetto
        do_mode("EDIT")
    with override():
        bpy.ops.mesh.select_mode(type=SELECT[SELECT.index(value)])


def do_brush(value):
    name = BRUSHES[value]
    item = active()
    if not item or item.mode != "SCULPT":  # scorciatoia: un solo tocco anche da modalita' Oggetto
        do_mode("SCULPT")
    with override():
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=BRUSH_FILE + name)


def do_set(what, value):
    """size in pixel sullo schermo, strength in millesimi."""
    _, size, strength = sculpt_brush()
    if what == "size":
        new = max(1, min(1000, int(value)))
        if size.use_locked_size == "SCENE":  # dimensione legata alla scena: cambia in proporzione
            size.unprojected_size *= new / max(1, size.size)
        size.size = new
    elif what == "strength":
        strength.strength = max(0, min(1000, int(value))) / 1000
    else:
        raise ValueError(what)


def do_step(what, steps):
    _, size, strength = sculpt_brush()
    steps = max(-50, min(50, int(steps)))
    if what == "size":
        do_set(what, round(size.size * 1.05 ** steps) if abs(size.size * 0.05) >= 1 else size.size + steps)
    else:
        do_set(what, round(strength.strength * 1000) + steps * 20)


def do_toggle(value):
    tools, found, item = scene().tool_settings, view3d(), active()
    if value == "snap":
        tools.use_snap = not tools.use_snap
    elif value == "prop":
        name = "use_proportional_edit" if item and item.mode == "EDIT" else "use_proportional_edit_objects"
        setattr(tools, name, not getattr(tools, name))
    elif value == "autokey":
        tools.use_keyframe_insert_auto = not tools.use_keyframe_insert_auto
    elif value == "mirror" and item and item.type == "MESH":
        item.use_mesh_mirror_x = not item.use_mesh_mirror_x
    elif value == "dig":
        brush = sculpt_brush()[0]
        try:
            brush.direction = "ADD" if brush.direction == "SUBTRACT" else "SUBTRACT"
        except TypeError:
            raise RuntimeError("questo pennello non ha il verso opposto") from None
    elif value in {"xray", "overlay"} and found:
        space = found[1].spaces.active
        if value == "overlay":
            space.overlay.show_overlays = not space.overlay.show_overlays
        else:
            name = "show_xray_wireframe" if space.shading.type == "WIREFRAME" else "show_xray"
            setattr(space.shading, name, not getattr(space.shading, name))
    else:
        raise ValueError(value)


def do_shading(value):
    found = view3d()
    if value not in SHADING or not found:
        raise ValueError(value)
    found[1].spaces.active.shading.type = value


def do_view(value):
    calls = {"FRONT": lambda: bpy.ops.view3d.view_axis(type="FRONT"), "RIGHT": lambda: bpy.ops.view3d.view_axis(type="RIGHT"),
             "TOP": lambda: bpy.ops.view3d.view_axis(type="TOP"), "CAMERA": bpy.ops.view3d.view_camera,
             "PERSP": bpy.ops.view3d.view_persportho, "SELECTED": bpy.ops.view3d.view_selected, "ALL": bpy.ops.view3d.view_all}
    with override():
        calls[value]()


def do_do(value):
    current = scene()
    editing = bool(active()) and active().mode == "EDIT"
    if value == "render" and bpy.app.is_job_running("RENDER"):
        raise RuntimeError("render già in corso")
    if value == "render" and not current.camera:
        raise RuntimeError("manca una camera nella scena")
    if value == "unmask":
        sculpt_brush()
    if value == "extrude" and not editing:
        raise RuntimeError("estrudi funziona in modalità Modifica")
    calls = {"undo": bpy.ops.ed.undo, "redo": bpy.ops.ed.redo, "play": bpy.ops.screen.animation_play,
             "key_prev": lambda: bpy.ops.screen.keyframe_jump(next=False), "key_next": lambda: bpy.ops.screen.keyframe_jump(next=True),
             "extrude": lambda: bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)}),
             "select": lambda: (bpy.ops.mesh if editing else bpy.ops.object).select_all(action="TOGGLE"),
             "duplicate": lambda: (bpy.ops.mesh if editing else bpy.ops.object).duplicate(),
             "unmask": lambda: bpy.ops.paint.mask_flood_fill(mode="VALUE", value=0),
             "render": lambda: bpy.ops.render.render("INVOKE_DEFAULT"),
             "key_insert": lambda: bpy.ops.anim.keyframe_insert_by_name(type="LocRotScale")}
    if value in {"frame_start", "frame_end"}:
        current.frame_set(current.frame_start if value == "frame_start" else current.frame_end)
        return
    if value == "key_insert" and (not active() or active().mode != "OBJECT"):
        raise RuntimeError("inserisci la chiave in modalità Oggetto")
    call = calls[value]
    flush_undo()
    with override():
        if "CANCELLED" in call():
            raise RuntimeError("non c'è altro" if value.startswith("key_") else "niente di selezionato" if value in {"extrude", "duplicate"} else "comando non riuscito")
        if value in {"extrude", "select", "duplicate", "key_insert"}:
            bpy.ops.ed.undo_push(message="BeCockpit")


def do_frame(value):
    current = scene()
    current.frame_set(max(0, current.frame_current + max(-250, min(250, int(value)))))


def do_goto(value):
    current = scene()
    current.frame_set(max(current.frame_start, min(current.frame_end, int(value))))


def view_region():
    found = view3d()
    if not found:
        raise RuntimeError("serve una vista 3D aperta")
    return found[1].spaces.active.region_3d


def transform(tool, axis, amount, across=0.0):
    """Muove cio' che e' selezionato, in modalita' Oggetto o Modifica. amount = su, across = destra (in metri), oppure angolo o fattore."""
    item = active()
    if not item or item.mode not in {"OBJECT", "EDIT"}:
        raise RuntimeError("funziona in modalità Oggetto o Modifica")
    tools = scene().tool_settings
    editing = item.mode == "EDIT"
    extra = {"use_proportional_edit": tools.use_proportional_edit if editing else tools.use_proportional_edit_objects,
             "proportional_size": tools.proportional_size}
    rotation = view_region().view_rotation
    lock = tuple(axis == a for a in "xyz")
    with override():
        if tool == "move" and axis == "m":  # lungo la normale, dopo Estrudi
            bpy.ops.transform.translate(value=(0, 0, amount + across), orient_type="NORMAL", constraint_axis=(False, False, True), **extra)
        elif tool == "move":
            delta = rotation @ Vector((across, amount, 0))
            if axis != "n":  # l'oggetto segue il dito lungo l'asse, come lo si vede
                line = Vector(lock)
                seen = rotation.inverted() @ line
                size = seen.x ** 2 + seen.y ** 2
                delta = line * ((seen.x * across + seen.y * amount) / size if size > 0.05 else amount + across)
            bpy.ops.transform.translate(value=delta, orient_type="GLOBAL", **extra)
        elif tool == "rotate":
            line = rotation @ Vector((0, 0, 1)) if axis in "nm" else Vector(lock)
            if axis not in "nm" and (rotation.inverted() @ line).z < -0.001:
                amount = -amount  # asse che si allontana: il verso resta quello del dito
            # per Blender un valore positivo gira in senso orario: qui positivo = antiorario, come il dito
            bpy.ops.transform.rotate(value=-amount, orient_axis="Z", orient_type="GLOBAL",
                                     orient_matrix=line_matrix(line), orient_matrix_type="GLOBAL", **extra)
        else:
            size = tuple(amount if axis in "nm" or on else 1.0 for on in lock)
            bpy.ops.transform.resize(value=size, orient_type="GLOBAL", **extra)
    Link.undo_at, Link.undo_name = time.monotonic() + 0.6, "BeCockpit"


def line_matrix(line):
    """Base ortogonale con l'asse Z lungo la linea."""
    z = line.normalized()
    x = z.orthogonal().normalized()
    return (tuple(x), tuple(z.cross(x)), tuple(z))


def move_view(tool, right, up):
    """right e up in altezze del pad. Non sposta mai la camera, solo la vista."""
    region = view_region()
    if region.view_perspective == "CAMERA":
        region.view_perspective = "PERSP"
    if tool == "zoom":
        region.view_distance = max(0.01, min(10000, region.view_distance * math.exp(-up * 1.5)))
    elif tool == "pan":
        region.view_location = region.view_location - region.view_rotation @ Vector((right, up, 0)) * region.view_distance * 0.7
    else:
        around = Quaternion((0, 0, 1), -right * 3)
        tilt = Quaternion((1, 0, 0), up * 3)
        region.view_rotation = around @ region.view_rotation @ tilt


def do_drag(tool, axis, right, up):
    """Gesto sul pad, in millesimi della sua altezza. Per rotate, right e' l'angolo in millesimi di radiante."""
    right, up = (max(-3000, min(3000, int(v))) / 1000 for v in (right, up))
    if axis not in "nxyzm" or tool not in {"move", "rotate", "scale", "view", "zoom", "pan"}:
        raise ValueError(tool)
    if tool in {"view", "zoom", "pan"}:
        return move_view(tool, right, up)
    if tool == "move":
        size = view_region().view_distance * 0.7
        return transform("move", axis, up * size, right * size)
    transform(tool, axis, right if tool == "rotate" else math.exp(right + up))


def do_nudge(tool, axis, steps):
    """Regolazione fine con il rotary: 1 cm, 1 grado, 1%."""
    steps = max(-50, min(50, int(steps)))
    if axis not in "nxyzm":
        raise ValueError(axis)
    if tool == "view":
        move_view("view", steps * 0.03, 0)
    elif tool == "move" and axis in "xyz":
        with override():
            bpy.ops.transform.translate(value=Vector(tuple(axis == a for a in "xyz")) * steps * 0.01, orient_type="GLOBAL")
        Link.undo_at, Link.undo_name = time.monotonic() + 0.6, "BeCockpit"
    elif tool in {"move", "rotate", "scale"}:
        transform(tool, axis, {"move": 0.0, "rotate": math.radians(steps), "scale": 1.01 ** steps}[tool], steps * 0.01 if tool == "move" else 0.0)
    else:
        raise ValueError(tool)


COMMANDS = {"mode": (do_mode, 1), "sel": (do_sel, 1), "toggle": (do_toggle, 1), "shading": (do_shading, 1), "view": (do_view, 1),
            "do": (do_do, 1), "frame": (do_frame, 1), "goto": (do_goto, 1), "drag": (do_drag, 4), "brush": (do_brush, 1), "set": (do_set, 2), "step": (do_step, 2),
            "nudge": (do_nudge, 3)}


def run(line):
    name, *values = line.split(" ")
    call, count = COMMANDS.get(name, (None, 0))
    Link.error = ""
    try:
        if not call or len(values) != count:
            raise ValueError(line)
        call(*values)
    except (ValueError, KeyError, IndexError):
        Link.error = "comando non ammesso"
    except RuntimeError as exc:
        Link.error = str(exc).strip().removeprefix("Error: ")[:120]
    except Exception as exc:  # un comando non deve fermare il collegamento
        print("BeCockpit:", exc)
        Link.error = "comando non riuscito"


def flush_undo():
    if Link.undo_at:
        Link.undo_at = 0.0
        with override():
            bpy.ops.ed.undo_push(message=Link.undo_name)


# --- collegamento ----------------------------------------------------------

def close():
    if Link.sock:
        Link.sock.close()
    Link.sock, Link.buffer, Link.sent = None, b"", ""
    Link.retry = time.monotonic() + 2


def tick():
    """Sempre nel thread principale: Blender non ammette altro."""
    try:
        if not Link.sock:
            if time.monotonic() < Link.retry:
                return 0.5
            Link.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            Link.sock.settimeout(0.2)
            Link.sock.connect(PATH)
            Link.sock.setblocking(False)
        try:
            while data := Link.sock.recv(4096):
                Link.buffer = (Link.buffer + data)[-8192:]
            close()  # l'app ha chiuso
            return 0.5
        except BlockingIOError:
            pass
        *lines, Link.buffer = Link.buffer.split(b"\n")
        for line in lines:
            run(line.decode("ascii", "replace"))
        if Link.undo_at and time.monotonic() > Link.undo_at:
            flush_undo()
        text = json.dumps(state(), separators=(",", ":"))
        if text != Link.sent:
            Link.sock.sendall(text.encode() + b"\n")
            Link.sent = text
    except OSError:
        close()
        return 1.0
    except Exception as exc:
        print("BeCockpit:", exc)
        return 1.0
    return 0.05


def register():
    bpy.app.timers.register(tick, first_interval=0.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    close()
