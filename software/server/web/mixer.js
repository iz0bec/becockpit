// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Mixer: volumi di OBS e dissolvenza a mano. Usa el(), $(), state, toast(), api(), sendWs() di app.js.
const FLOOR = -60;  // da qui in giu' OBS riceve silenzio
const dbToPos = (db) => Math.max(0, Math.min(1, 1 - db / FLOOR));
const posToDb = (pos) => (pos <= 0 ? -100 : Math.round((1 - pos) * FLOOR * 10) / 10);
const dbText = (db) => (db <= FLOOR ? "−∞" : db.toFixed(1).replace(".", ",").replace("-", "−"));
let faders = {}, mixerShape = "", panelKind = "", knob = "";

// Il dito sposta lo slider da dove si trova: toccarlo non fa mai saltare il valore.
function fader(id, title, text, onmove, foot = "") {
  const fill = el("div", { className: "fill" }), thumb = el("div", { className: "thumb" });
  const track = el("div", { className: "track" }, fill, thumb), value = el("div", { className: "value" });
  const box = el("div", { className: "fader" }, value, track, el("div", { className: "name", textContent: title, title }), foot);
  const f = { box, pos: 0, busy: false, timer: null, set(pos) {
    f.pos = pos; fill.style.height = thumb.style.bottom = pos * 100 + "%"; value.textContent = text(pos);
  } };
  let startY = 0, startPos = 0;
  const send = (release) => { clearTimeout(f.timer); f.timer = null; onmove(f.pos, release); };
  track.onpointerdown = (e) => {
    track.setPointerCapture(e.pointerId); f.busy = true; startY = e.clientY; startPos = f.pos; choose(id); f.touch?.(true);
  };
  track.onpointermove = (e) => {
    if (!f.busy) return;
    f.set(Math.max(0, Math.min(1, startPos + (startY - e.clientY) / track.clientHeight)));
    f.timer ||= setTimeout(() => send(false), 50);  // al massimo 20 invii al secondo
  };
  track.onpointerup = track.onpointercancel = () => {
    if (!f.busy) return;
    f.busy = false;
    if (f.pos !== startPos) send(true);
    f.touch?.(false);
  };
  faders[id] = f;
  return f;
}
function choose(id) {
  knob = id;
  sendWs({ knob: id });
  for (const [k, f] of Object.entries(faders)) f.box.classList.toggle("knob", k === id);
}
function onLevel(name, db) {
  state.obs.volumes[name] = db;
  const f = faders[name];
  if (f && !f.busy) f.set(dbToPos(db));
}
function onTbar(position) {
  state.tbar = position;
  if (faders.tbar && !faders.tbar.busy) faders.tbar.set(position);
}
function renderMixer() {
  const kind = state.view.pages[state.view.page].mixer || "";
  $("#mixer").hidden = !kind;
  if (kind !== panelKind) {  // altro pannello: il rotary non deve restare su un comando che non si vede piu'
    panelKind = kind; faders = {}; mixerShape = "";
    if (knob) choose("");
  }
  if (kind && kind !== "obs") return renderLive(kind);
  if (!kind) return;
  const { online, muted, preview } = state.obs, names = Object.keys(muted);
  const shape = JSON.stringify([online, names, !!preview]);
  if (shape !== mixerShape) {  // si ricostruisce solo se cambiano gli audio, mai durante un trascinamento
    mixerShape = shape; faders = {};
    const strips = [];
    if (preview) strips.push(fader("tbar", "Dissolvenza", (p) => Math.round(p * 100) + "%",
      (p, release) => sendWs({ tbar: p > 0.98 ? 1 : p < 0.02 ? 0 : p, release }),
      el("button", { className: "cut", textContent: "Manda in onda", onclick: () => obsAction("transition") })));
    for (const name of names) strips.push(fader(name, name, (p) => dbText(posToDb(p)),
      (p) => sendWs({ level: name, db: posToDb(p) }),
      el("button", { className: "mute", onclick: () => obsAction("mute:" + name) })));
    $("#mixer").replaceChildren(el("div", { className: "strips" }, ...strips.map((f) => f.box),
      online && names.length ? "" : el("p", { textContent: online ? "Nessun audio in OBS" : "OBS non collegato" })));
    if (faders.tbar) { faders.tbar.box.classList.add("tbar"); faders.tbar.set(state.tbar); }
    if (knob && faders[knob]) choose(knob); else if (knob) choose("");
  }
  for (const name of names) {
    const f = faders[name], button = f.box.querySelector(".mute");
    if (!f.busy) f.set(dbToPos(state.obs.volumes[name] ?? 0));
    button.textContent = muted[name] ? "MUTO" : "Muto";
    f.box.classList.toggle("off", muted[name]);
  }
}
const obsAction = (value) => api("/api/obs", "POST", { value }).then((r) => r.error && toast(r.error), (e) => toast(e.message));
