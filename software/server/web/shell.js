// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Bash completa (shell.py), con xterm.js caricato solo quando serve. Compare solo se accesa dal Raspberry.
function loadOnce(tag, props) {
  const url = props.src || props.href, old = document.querySelector(`[data-once="${url}"]`);
  if (old) return Promise.resolve();
  return new Promise((done, fail) => {
    const node = el(tag, props);
    node.dataset.once = url;
    node.onload = done;
    node.onerror = () => { node.remove(); fail(new Error("Terminale non caricato")); };
    document.head.append(node);
  });
}
// Finestra della bash: si sposta dalla barra del titolo, si ridimensiona dai bordi, ⤢ la porta a tutta pagina e ritorno.
async function openShell() {
  if ($("#shell")) return;
  try {
    await loadOnce("link", { rel: "stylesheet", href: "/static/xterm/xterm.css" });
    await loadOnce("script", { src: "/static/xterm/xterm.js" });
    await loadOnce("script", { src: "/static/xterm/addon-fit.js" });
  } catch (e) { return toast(e.message); }
  if ($("#shell")) return;
  const room = el("div", { className: "room" }), box = el("div", { id: "shell" }), term = new Terminal({ fontSize: 15, cursorBlink: true, scrollback: 5000, theme: { background: "#000000" } }), fit = new FitAddon.FitAddon();
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/bash`);
  ws.binaryType = "arraybuffer";
  const send = (message) => ws.readyState === WebSocket.OPEN && ws.send(JSON.stringify(message));
  let told = "", waiting = 0;
  const size = () => {  // le righe e le colonne seguono la finestra
    waiting = 0;
    if (!box.isConnected) return;
    fit.fit();
    const now = term.cols + "x" + term.rows;
    if (now !== told && ws.readyState === WebSocket.OPEN) { told = now; send({ r: [term.cols, term.rows] }); }
  };
  const later = () => { waiting ||= requestAnimationFrame(size); };
  const MIN_W = 320, MIN_H = 200, place = { x: 40, y: 40, w: 760, h: 440, full: true, ...remembered("shellBox") };
  const limit = (v, low, high) => Math.max(low, Math.min(Math.max(low, high), v));
  const show = () => {
    const W = innerWidth, H = innerHeight, full = place.full || W < 600;
    const w = limit(place.w, MIN_W, W), h = limit(place.h, MIN_H, H);
    box.classList.toggle("full", full);
    Object.assign(box.style, full ? { left: 0, top: 0, width: "100%", height: "100%" }
      : { left: limit(place.x, 0, W - w) + "px", top: limit(place.y, 0, H - h) + "px", width: w + "px", height: h + "px" });
  };
  const save = () => remembered("shellBox", place);
  const here = () => { const r = box.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
  const watcher = new ResizeObserver(later);
  const close = () => { watcher.disconnect(); window.removeEventListener("resize", show); ws.close(); term.dispose(); box.remove(); };
  const key = (label, text) => el("button", { textContent: label, onclick: () => { send({ i: text }); term.focus(); } });
  const bar = el("div", { className: "row" }, el("b", { textContent: "Bash" }), key("esc", "\x1b"), key("tab", "\t"), key("ctrl C", "\x03"), key("ctrl D", "\x04"), key("↑", "\x1b[A"), key("↓", "\x1b[B"),
    el("button", { className: "right", textContent: "⤢", title: "Tutta la pagina o finestra", onclick: () => { place.full = !place.full; show(); save(); term.focus(); } }), el("button", { textContent: "✕ Chiudi", onclick: close }));
  draggable(bar, here, (dx, dy, from) => { if (!box.classList.contains("full")) { Object.assign(place, { x: limit(from.x + dx, 0, innerWidth - from.w), y: limit(from.y + dy, 0, innerHeight - from.h) }); show(); } }, save);
  const edges = ["right", "left", "bottom", "corner"].map((side) => {
    const grip = el("div", { className: "grip " + side });
    draggable(grip, here, (dx, dy, from) => {
      if (side === "left") { const x = limit(from.x + dx, 0, from.x + from.w - MIN_W); Object.assign(place, { x, w: from.x + from.w - x }); }
      else if (side !== "bottom") place.w = limit(from.w + dx, MIN_W, innerWidth - from.x);
      if (side === "bottom" || side === "corner") place.h = limit(from.h + dy, MIN_H, innerHeight - from.y);
      if (side !== "left") place.x = from.x;
      place.y = from.y;
      show();
    }, save);
    return grip;
  });
  box.append(bar, room, ...edges);
  show();
  document.body.append(box);
  term.loadAddon(fit);
  term.open(room);
  term.onData((i) => send({ i }));
  ws.onopen = () => { size(); term.focus(); };
  ws.onmessage = (e) => term.write(new Uint8Array(e.data));
  ws.onclose = () => { if (box.isConnected) term.write("\r\n[sessione chiusa]\r\n"); };
  watcher.observe(room);
  window.addEventListener("resize", show);
}
