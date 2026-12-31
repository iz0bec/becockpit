// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Pannelli di Blender, fatti con gli oggetti di objects.js. Lo stato (s.s) arriva dal componente per Blender.
const blenderSend = (command) => sendWs({ blender: command });
const act = (text, command, lit, tone) => toggle(text, () => blenderSend(command), lit && ((s) => lit(s.s)), tone);
let blenderError = "";

// Scelta: una fra tante, con il suo titolo.
function choice(title, options) {
  return el("div", { className: "choice" }, el("small", { textContent: title }), el("div", {}, ...options));
}
function showError(s) {
  if (s.s.err && s.s.err !== blenderError) toast("Blender: " + s.s.err);
  blenderError = s.s.err;
}
// Pad: il gesto fa quello che si vede. Un dito = strumento scelto, due dita = vista, pizzico = zoom, doppio tocco = inquadra.
let tool = "move", axis = "n";
function gesturePad(hint, read, fixed) {  // fixed: strumento unico, il rotary resta dov'era
  const pad = el("div", { className: "gpad" }, hint, read), fingers = new Map();
  let queue = {}, timer = null, tapped = 0, travel = 0, many = false, straight = false;
  const flush = () => {
    timer = null;
    for (const [key, [x, y]] of Object.entries(queue)) {
      const a = Math.round(x), b = Math.round(y);
      if (a || b) blenderSend(`drag ${key} ${a} ${b}`);
      queue[key] = [x - a, y - b];
    }
  };
  const add = (name, x, y) => {
    const q = (queue[name] ||= [0, 0]);
    q[0] += x * 1000; q[1] += y * 1000;
    timer ||= setTimeout(flush, 40);
  };
  const spread = () => { const [a, b] = [...fingers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  pad.onpointerdown = (e) => {
    pad.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (fingers.size === 1) { travel = 0; many = false; queue = {}; aim();
      const box = pad.getBoundingClientRect();  // partendo dal centro non c'e' un giro da seguire: vale destra/sinistra
      straight = Math.hypot(e.clientX - box.x - box.width / 2, e.clientY - box.y - box.height / 2) < box.height * 0.2; } else many = true;
    pad.classList.add("busy");
  };
  pad.onpointermove = (e) => {
    const p = fingers.get(e.pointerId);
    if (!p) return;
    const box = pad.getBoundingClientRect(), h = box.height;
    const dx = e.clientX - p.x, dy = p.y - e.clientY;
    travel += Math.abs(dx) + Math.abs(dy);
    if (fingers.size > 1) {
      const before = spread();
      p.x = e.clientX; p.y = e.clientY;
      add("view n", dx / h / 2, dy / h / 2);
      add("zoom n", 0, (spread() - before) / h);
      return;
    }
    if (!many && travel > 6) {  // sollevando un dito dei due, l'altro non deve spostare l'oggetto
      const now = fixed || tool;
      if (now === "rotate") {  // il dito gira attorno al centro del pad
        const cx = box.x + box.width / 2, cy = box.y + h / 2;
        let turn = straight ? -dx / 100 : Math.atan2(cy - e.clientY, e.clientX - cx) - Math.atan2(cy - p.y, p.x - cx);
        if (turn > Math.PI) turn -= 2 * Math.PI; else if (turn < -Math.PI) turn += 2 * Math.PI;
        add(`rotate ${axis}`, turn, 0);
      } else if (now === "view") add("view n", dx / h, dy / h);
      else add(`${now} ${axis}`, dx / h, dy / h);
    }
    p.x = e.clientX; p.y = e.clientY;
  };
  pad.onpointerup = pad.onpointercancel = (e) => {
    if (!fingers.delete(e.pointerId) || fingers.size) return;
    pad.classList.remove("busy");
    clearTimeout(timer); flush();
    if (travel > 6 || many) { tapped = 0; return; }
    if (e.timeStamp - tapped < 350) { blenderSend("view SELECTED"); tapped = 0; } else tapped = e.timeStamp;
  };
  // Il rotary regola finemente la stessa cosa del pad.
  const aim = () => {
    if (fixed) return;
    for (const id of Object.keys(faders)) delete faders[id];
    const id = `blender:nudge ${tool} ${tool === "view" ? "n" : axis}`;
    faders[id] = { box: pad };
    choose(id);
  };
  return { pad, aim };
}
function blenderModel() {
  const hint = el("div", { className: "hint" }), read = el("div", { className: "read" }), { pad, aim } = gesturePad(hint, read);
  const local = [];
  const refresh = () => local.forEach((f) => f());
  const pick = (text, lit, set, tone = "blue") => {
    const b = toggle(text, () => { set(); refresh(); aim(); }, null, tone);
    local.push(() => b.classList.toggle("lit", lit()));
    return b;
  };
  const setTool = (t) => () => { tool = t; if (axis === "m" && t !== "move") axis = "n"; };
  const lock = (text, a, tone) => pick(text, () => axis === a, () => { axis = axis === a ? "n" : a; if (a === "m") tool = "move"; }, tone);
  const normal = lock("Normale", "m", "yellow");
  const extrude = toggle("Estrudi", () => { blenderSend("do extrude"); tool = "move"; axis = "m"; refresh(); aim(); });
  const words = { move: "Trascina per spostare", rotate: "Gira attorno al centro", scale: "Su = più grande, giù = più piccolo", view: "Trascina per girare" };
  local.push(() => (hint.textContent = words[tool] + ({ n: "", m: " lungo la normale" }[axis] ?? ` su ${axis.toUpperCase()}`) + "  ·  due dita: vista"));
  const sel = (text, id, i) => act(text, "sel " + id, (b) => b.mode === "EDIT" && b.sel[i], "blue");
  const page = el("div", { className: "modella" },
    el("div", { className: "top" }, act("Oggetto", "mode OBJECT", (b) => b.mode === "OBJECT", "green"), act("Modifica", "mode EDIT", (b) => b.mode === "EDIT", "green"),
      el("span"), sel("Vertici", "VERT", 0), sel("Spigoli", "EDGE", 1), sel("Facce", "FACE", 2)),
    el("div", { className: "col" }, ...[["Sposta", "move"], ["Ruota", "rotate"], ["Scala", "scale"], ["Vista", "view"]].map(([t, id]) => pick(t, () => tool === id, setTool(id)))),
    pad,
    el("div", { className: "col" }, lock("X", "x", "red"), lock("Y", "y", "green"), lock("Z", "z", "blue"), normal, extrude, act("Duplica", "do duplicate")),
    el("div", { className: "bottom" }, act("Annulla", "do undo"), act("Ripeti", "do redo"), act("Tutto / niente", "do select"), act("Inquadra", "view SELECTED"),
      act("Raggi X", "toggle xray", (b) => b.xray, "yellow"), act("Snap", "toggle snap", (b) => b.snap, "yellow")));
  refresh();
  liveParts.push(showError, ({ s: b }) => {
    const edit = b.mode === "EDIT";
    normal.hidden = extrude.hidden = !edit;
    if (!edit && axis === "m") { axis = "n"; refresh(); }
    const xyz = (v, d, u) => v ? "XYZ".split("").map((n, i) => `${n} ${v[i].toFixed(d)}${u}`).join("   ") : "";
    read.textContent = b.v < 2 || !b.v ? "Aggiorna il componente BeCockpit in Blender"
      : edit ? b.name : { move: xyz(b.loc, 2, " m"), rotate: xyz(b.rot, 0, "°"), scale: xyz(b.scale, 2, "×") }[tool] || b.name;
  });
  return page;
}
function blenderView() {
  const shade = (text, id) => act(text, "shading " + id, (b) => b.shading === id, "blue");
  liveParts.push(showError);
  return el("div", { className: "vista" },
    choice("Aspetto", [shade("Fili", "WIREFRAME"), shade("Solido", "SOLID"), shade("Materiale", "MATERIAL"), shade("Anteprima", "RENDERED")]),
    choice("Guarda da", [act("Fronte", "view FRONT"), act("Destra", "view RIGHT"), act("Alto", "view TOP"), act("Camera", "view CAMERA"), act("Tutto", "view ALL"), act("Prosp. / orto", "view PERSP")]),
    choice("Aiuti", [act("Proporzionale", "toggle prop", (b) => b.prop, "yellow"), act("Overlay", "toggle overlay", (b) => b.overlay, "yellow"),
      act("Lancia render", "do render", (b) => b.rendering, "red")]));
}
function blenderSculpt() {
  const hint = el("div", { className: "hint", textContent: "Trascina: vista  ·  pizzico: zoom" }), read = el("div", { className: "read" });
  const { pad } = gesturePad(hint, read, "view");
  // Dimensione su scala progressiva (5-500 pixel): precisa anche con i pennelli piccoli.
  const size = fader("blender:step size", "Dimensione", (p) => Math.round(5 * 100 ** p) + " px", (p) => blenderSend(`set size ${Math.round(5 * 100 ** p)}`));
  const force = fader("blender:step strength", "Forza", (p) => Math.round(p * 100) + "%", (p) => blenderSend(`set strength ${Math.round(p * 1000)}`));
  const clip = (v) => Math.max(0, Math.min(1, v));
  const brush = (text, id) => act(text, "brush " + id, (b) => b.brush === id, "blue");
  liveParts.push(showError, ({ s: b }) => {
    const on = b.mode === "SCULPT" && b.size > 0;
    for (const f of [size, force]) f.box.classList.toggle("empty", !on);
    read.textContent = !(b.v >= 3) ? "Aggiorna il componente BeCockpit in Blender" : on ? b.brush_name : "Scegli un pennello";
    if (on && !size.busy) size.set(clip(Math.log(b.size / 5) / Math.log(100)));
    if (on && !force.busy) force.set(clip(b.strength));
  });
  return el("div", { className: "modella scolpisci" },
    el("div", { className: "top" }, act("Oggetto", "mode OBJECT", (b) => b.mode === "OBJECT", "green"), act("Modifica", "mode EDIT", (b) => b.mode === "EDIT", "green"),
      el("span"), act("Scultura", "mode SCULPT", (b) => b.mode === "SCULPT", "green")),
    size.box,
    el("div", { className: "brushes" }, brush("Disegna", "draw"), brush("Argilla", "clay"), brush("Afferra", "grab"), brush("Liscia", "smooth"), brush("Piega", "crease"),
      brush("Gonfia", "inflate"), brush("Tira", "snake"), brush("Raschia", "scrape"), brush("Appiattisci", "flatten"), brush("Maschera", "mask")),
    pad, force.box,
    el("div", { className: "bottom" }, act("Annulla", "do undo"), act("Ripeti", "do redo"), act("Scava", "toggle dig", (b) => b.dig, "yellow"),
      act("Simmetria X", "toggle mirror", (b) => b.mirror, "yellow"), act("Via maschera", "do unmask"), act("Inquadra", "view SELECTED")));
}
function blenderAnim() {
  const id = "blender:frame", send = (n) => blenderSend(`frame ${n}`);
  const time = el("div", { className: "time" }), fill = el("div", { className: "fill" }), mark = el("i");
  const bar = el("div", { className: "scrub" }, fill, mark), jog = wheel(id, send, el("div", { className: "jog" }));
  // Cursore: porta al fotogramma sotto il dito, tra inizio e fine.
  let last = 0, busy = false, wanted = null, timer = null;
  const go = (e) => {
    const r = bar.getBoundingClientRect(), { start, end } = state.live.blender.s;
    wanted = Math.round(start + Math.max(0, Math.min(1, (e.clientX - r.x) / r.width)) * (end - start));
    timer ||= setTimeout(() => { timer = null; if (wanted !== last) blenderSend(`goto ${(last = wanted)}`); }, 60);
  };
  bar.onpointerdown = (e) => { bar.setPointerCapture(e.pointerId); busy = true; last = null; choose(id); go(e); };
  bar.onpointermove = (e) => busy && go(e);
  bar.onpointerup = bar.onpointercancel = () => (busy = false);
  faders[id] = { box: jog };
  liveParts.push(showError, ({ s: b }) => {
    time.textContent = `${b.frame} / ${b.end}`;
    const at = Math.max(0, Math.min(1, (b.frame - b.start) / Math.max(1, b.end - b.start))) * 100 + "%";
    fill.style.width = mark.style.left = at;
  });
  return el("div", { className: "transport" }, time, bar, el("div", { className: "buttons" },
    act("|◀ Inizio", "do frame_start"), act("◀ Chiave", "do key_prev"), act("▶ Play", "do play", (b) => b.playing, "green"), act("Chiave ▶", "do key_next"),
    act("Fine ▶|", "do frame_end"), act("◆ Inserisci chiave", "do key_insert"), act("● Chiave auto", "toggle autokey", (b) => b.autokey, "red"), act("Annulla", "do undo")),
    el("div", { className: "jogrow" }, stepper(id, send, -1), jog, stepper(id, send, 1)));
}
Object.assign(PANELS, { "blender-model": blenderModel, "blender-view": blenderView, "blender-sculpt": blenderSculpt, "blender-anim": blenderAnim });
HELP.blender = () => el("div", { className: "help" },
  el("h3", { textContent: "Blender non è ancora collegato" }),
  el("p", { textContent: "Sul Mac servono Blender e l'app BeCockpit aperti. La prima volta va installato il componente BeCockpit:" }),
  el("ol", {}, ...["Nel Finder apri la cartella software/app/build del progetto", "Trascina becockpit-blender.zip dentro la finestra di Blender", "Conferma con OK, lasciando attivata l'estensione"].map((t) => el("li", { textContent: t }))));
