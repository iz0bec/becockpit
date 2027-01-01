// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Oggetti comuni ai pannelli dei programmi: interruttore, rotella, tasti − e +. Lo slider (fader) e' in mixer.js.
const PANELS = {}, HELP = {};  // ogni programma aggiunge i suoi
let liveParts = [];            // funzioni che aggiornano gli oggetti gia' disegnati

function onLive(name, next) {
  if (state.live[name].on !== next.on) mixerShape = "";
  state.live[name] = next;
  if (name === "wirecast") wirecastKeys();
  renderMixer();
}
function renderLive(kind) {
  const name = kind.split("-")[0], s = state.live[name];
  if (!mixerShape) {
    mixerShape = kind; faders = {}; liveParts = [];
    $("#mixer").replaceChildren(s.on ? PANELS[kind]() : HELP[name]());
    if (knob) choose(knob);
  }
  if (s.on) liveParts.forEach((update) => update(s));
}
// Interruttore: la luce viene dal programma, non dal tocco. Cosi' mostra sempre lo stato vero.
function toggle(text, onclick, lit, tone = "") {
  const b = el("button", { className: "toggle " + (tone || ""), textContent: text, onclick });
  if (lit) liveParts.push((s) => b.classList.toggle("lit", !!lit(s)));
  return b;
}
// Rotella senza fine: si trascina dove viene naturale. Destra o su = avanti, sinistra o giu' = indietro.
function wheel(id, send, look) {
  let x = 0, y = 0, rest = 0, active = false;
  look.classList.add("wheel");
  look.onpointerdown = (e) => { look.setPointerCapture(e.pointerId); active = true; x = e.clientX; y = e.clientY; rest = 0; choose(id); };
  look.onpointermove = (e) => {
    if (!active) return;
    const move = (e.clientX - x) + (y - e.clientY);
    x = e.clientX; y = e.clientY; rest += move;
    look.style.setProperty("--turn", (parseFloat(look.style.getPropertyValue("--turn")) || 0) + move + "px");
    const steps = Math.trunc(rest / 10);
    if (!steps) return;
    rest -= steps * 10;
    send(Math.max(-15, Math.min(15, steps)));
  };
  look.onpointerup = look.onpointercancel = () => (active = false);
  return look;
}
// Tasto − o +: un tocco = uno scatto; tenendolo premuto continua.
function stepper(id, send, step) {
  const b = el("button", { className: "step", textContent: step > 0 ? "+" : "−" });
  let timer = null;
  const stop = () => { clearTimeout(timer); timer = null; };
  const go = (wait) => { send(step); timer = setTimeout(() => go(90), wait); };
  b.onpointerdown = (e) => { b.setPointerCapture(e.pointerId); stop(); choose(id); go(450); };
  b.onpointerup = b.onpointercancel = b.onlostpointercapture = stop;
  b.oncontextmenu = (e) => e.preventDefault();
  return b;
}
