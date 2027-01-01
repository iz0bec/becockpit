// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Touch bar: pagine, tasti rapidi sempre uguali e comandi del Mac a destra, con lo scorrimento diretto.
const BAR = Object.fromEntries(Array.from({ length: 16 }, (_, i) => ["b" + (i + 1), "Barra " + (i + 1)]));
const touch = () => state.settings.bar_style !== "dock";
let stripOwner = "", stripShown = "", row = "", slideTimer = null;
let slidePos = 50;  // senza un valore da leggere il cursore segue il dito e al rilascio torna al centro
const sound = { level: null, muted: false, asked: false, next: null, timer: null };
const media = (name) => sendWs({ media: name });

// fila = cosa mostra la parte centrale: "" programma, "wide" comandi del Mac, "fn" F1-F12.
function showRow(name) { row = row === name ? "" : name; renderTouch(); }
function renderTouch() {
  const on = touch();
  document.body.classList.toggle("touch", on);
  twoRows();
  $("#strip").hidden = $("#ctrl").hidden = $("#esc").hidden = !on;
  $("#totouch").hidden = on;
  if (!$("#totouch").firstChild) { $("#totouch").append(iconNode("svg:touchbar")); $("#totouch").onclick = () => sendWs({ bar_style: "touch" }); }
  if (!$("#pages").hidden) {  // profilo cambiato altrove: la scelta non vale piu'
    if (!on || $("#pages").dataset.pid !== state.doc.active) $("#pages").hidden = true;
    else fillPages();
  }
  if (!on) { $("#dock").hidden = false; return closeSlide(); }
  if (!$("#ctrl").firstChild) drawControls();
  $("#ctrl .more").textContent = row === "wide" ? "›" : "‹";
  $("#ctrl .fn").classList.toggle("lit", row === "fn");
  document.body.classList.toggle("fullrow", !!row);  // fila aperta: prende anche il posto degli slider
  $("#dock").hidden = !!row || state.view.pages.length < 2;
  const keys = state.view.strip, at = [state.doc.active, state.view.page, state.view.sheet], owner = at[0] + row;
  const text = JSON.stringify([keys, at, row]);
  if (text === stripShown) return;
  stripShown = text;
  $("#strip").replaceChildren(...(row === "fn" ? functionKeys() : row ? systemKeys() : quickKeys(keys, at)));
  if (owner !== stripOwner) $("#mid").scrollLeft = 0;  // profilo nuovo: si riparte dall'inizio
  stripOwner = owner;
  edges();
}
// Scelta della pagina, con i nomi per intero.
let pagesShown = "";
function fillPages() {
  const { pages, page } = state.view, text = JSON.stringify([state.doc.active, pages, page]), close = () => ($("#pages").hidden = true);
  if (text === pagesShown) return;
  pagesShown = text;
  const tile = (icon, name, onclick, kind = "") => el("button", { className: "key" + kind, onclick }, iconNode(icon), el("span", { className: "label", textContent: name }));
  $("#pages").replaceChildren(...pages.map((p, i) => tile(p.icon, p.name, () => goPage(i), i === page ? " current" : "")),
    pages[page].mixer ? "" : tile("✎", "Rinomina questa", () => { close(); openConfig(); $("#pagename")?.focus(); }), tile("✕", "Chiudi", close));
}
function openPages() {
  if (busyConfig()) return;
  $("#picker").hidden = true;
  pagesShown = "";
  fillPages();
  $("#pages").dataset.pid = state.doc.active;
  $("#pages").hidden = false;
}
const barKey = (title, onclick, ...inside) => el("button", { title, onclick }, ...inside);
const touchKey = (name) => () => sendWs({ touch: name });
// Solo l'icona, come sul Mac. La scritta resta dove l'icona manca o e' uguale a un'altra.
function quickKeys(keys, at) {
  const icons = Object.values(keys).map((k) => k.icon);
  return Object.entries(keys).map(([slot, key]) => {
    const b = barKey([key.label, hintOf(key)].filter(Boolean).join("  "), () => api("/api/press", "POST", { slot, at }).catch((e) => toast(e.message)));
    b.classList.toggle("off", !!key.off);
    if (key.icon) b.append(iconNode(key.icon));
    if (key.label && (!key.icon || icons.filter((i) => i === key.icon).length > 1)) b.append(el("small", { textContent: key.label }));
    if (slot[0] === "b" && key.color && key.color !== "#2b3a55") b.style.background = key.color;
    return b;
  });
}
const functionKeys = () => Array.from({ length: 12 }, (_, i) => barKey("F" + (i + 1), touchKey("f" + (i + 1)), `F${i + 1}`));
function systemKeys() {
  const m = (name, icon, title) => barKey(title, () => media(name), iconNode("svg:" + icon));
  return [m("brightdown", "lumgiu", "Meno luce"), m("brightup", "lumsu", "Più luce"), barKey("Mission Control", touchKey("ctrl+up"), iconNode("svg:finestre")),
    m("prev", "traccia_prima", "Precedente"), m("playpause", "playpausa", "Play / pausa"), m("next", "traccia_dopo", "Successivo"),
    m("mute", "muto", "Muto"), m("voldown", "volmeno", "Meno volume"), m("volup", "volpiu", "Più volume"),
    barKey("Passa alla dock", () => { row = ""; sendWs({ bar_style: "dock" }); }, iconNode("svg:griglia"), el("small", { textContent: "Dock" }))];
}
// Due righe con il mouse (finestra dell'app, browser su un computer). Mai sul display, che si tocca.
const narrow = matchMedia("(pointer:fine) and (min-height:440px) and (max-width:1560px)");
const twoRows = () => document.body.classList.toggle("tworow", touch() && narrow.matches && (!!window.COCKPIT || !["localhost", "127.0.0.1"].includes(location.hostname)));
narrow.addEventListener("change", () => { if (state) { twoRows(); edges(); } });
// Sfumatura dove c'e' altro da vedere: la barra scorre col dito.
function edges() {
  const mid = $("#mid"), rest = mid.scrollWidth - mid.clientWidth - mid.scrollLeft;
  mid.classList.toggle("left", mid.scrollLeft > 4);
  mid.classList.toggle("right", rest > 4);
}
{
  const mid = document.querySelector("#mid");
  mid.onscroll = edges;
  window.addEventListener("resize", edges);
  // Con il mouse: rotella verticale = scorrimento orizzontale.
  // Pressione lunga e ferma: con due pagine l'altra, con di piu' si sceglie. Il tasto sotto il dito non parte.
  let timer = null, from = null, turned = false;
  const stop = () => { clearTimeout(timer); timer = null; };
  mid.addEventListener("pointerdown", (e) => {
    stop();
    turned = false;
    from = [e.clientX, e.clientY];
    if (!state || !touch() || row || state.view.pages.length < 2) return;
    timer = setTimeout(() => {
      timer = null;
      turned = true;
      const pages = state.view.pages, next = 1 - state.view.page;
      if (!$("#pages").hidden) $("#pages").hidden = true;
      else if (pages.length > 2) openPages();
      else { goPage(next); toast(pages[next].name); }
    }, 500);
  });
  mid.addEventListener("pointermove", (e) => { if (timer && Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 10) stop(); });
  for (const name of ["pointerup", "pointercancel", "pointerleave", "scroll"]) mid.addEventListener(name, stop);
  mid.addEventListener("click", (e) => { if (turned) { turned = false; e.stopPropagation(); e.preventDefault(); } }, true);
  mid.addEventListener("contextmenu", (e) => e.preventDefault());
  mid.addEventListener("wheel", (e) => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) mid.scrollLeft += e.deltaY; }, { passive: true });
}

function drawControls() {
  $("#esc").onclick = touchKey("esc");
  const more = barKey("Altri comandi del Mac", () => showRow("wide")), fn = barKey("Tasti F1–F12", () => showRow("fn"), "fn");
  more.className = "more"; fn.className = "fn";
  $("#ctrl").replaceChildren(fn, more, slider("light", "lumsu", "Luminosità"), slider("sound", "volpiu", "Volume"), barKey("Muto", () => media("mute"), iconNode("svg:muto")));
}
// Come sul MacBook: si appoggia il dito sull'icona e si scorre senza staccarlo.
function slider(kind, icon, title) {
  const b = el("button", { title }, iconNode("svg:" + icon));
  b.onpointerdown = (e) => { b.setPointerCapture(e.pointerId); openSlide(kind, title); drag(b, kind, e); };
  b.oncontextmenu = (e) => e.preventDefault();
  return b;
}
function drag(node, kind, start) {
  let x = start.clientX, rest = 0, level = sound.level;
  const track = $(".slide-track"), width = () => track?.clientWidth || 300;
  track?.classList.add("held");
  if (node === track) slidePos = Math.max(0, Math.min(100, ((x - track.getBoundingClientRect().left) * 100) / width()));
  drawLevel();
  node.onpointermove = (e) => {
    const move = e.clientX - x;
    x = e.clientX;
    clearTimeout(slideTimer);
    if (kind === "sound" && sound.level !== null) {
      level = Math.max(0, Math.min(100, (level ?? sound.level) + (move * 100) / width()));
      if (Math.round(level) !== sound.level) setVolume(Math.round(level));
      return;
    }
    rest += move;  // senza un valore da leggere si va a scatti
    slidePos = Math.max(0, Math.min(100, slidePos + (move * 100) / width()));
    drawLevel();
    const steps = Math.trunc(rest / 22);
    rest -= steps * 22;
    for (let i = 0; i < Math.abs(steps); i++) media(kind === "light" ? (steps > 0 ? "brightup" : "brightdown") : steps > 0 ? "volup" : "voldown");
  };
  node.onpointerup = node.onpointercancel = () => { node.onpointermove = node.onpointerup = node.onpointercancel = null; track?.classList.remove("held"); slidePos = 50; drawLevel(); closeLater(); };
}
function openSlide(kind, title) {
  clearTimeout(slideTimer);
  slidePos = 50;
  const track = el("div", { className: "slide-track" }, el("i"), el("b"));
  track.onpointerdown = (e) => { track.setPointerCapture(e.pointerId); clearTimeout(slideTimer); drag(track, kind, e); };
  const close = el("button", { className: "close", textContent: "✕", title: "Chiudi " + title, onclick: closeSlide });
  const [low, high] = kind === "light" ? ["lumgiu", "lumsu"] : ["volmeno", "volpiu"];
  $("#slide").replaceChildren(close, iconNode("svg:" + low), track, iconNode("svg:" + high), el("span", { className: "num" }));
  $("#slide").dataset.kind = kind;
  $("#slide").hidden = false;
  $("#mid").hidden = true;
  if (kind === "sound") { sound.level = null; sendWs({ volume: "?" }); }
  drawLevel();
}
function closeLater() { clearTimeout(slideTimer); slideTimer = setTimeout(closeSlide, 2000); }
function closeSlide() {
  clearTimeout(slideTimer);
  if ($("#slide").hidden) return;
  $("#slide").hidden = true;
  $("#mid").hidden = false;
  edges();
}
function drawLevel() {
  const box = $("#slide"), known = box.dataset.kind === "sound" && sound.level !== null, track = box.querySelector(".slide-track");
  if (!track) return;
  track.classList.toggle("steps-only", !known);
  track.style.setProperty("--level", (known ? sound.level : slidePos) + "%");
  box.querySelector(".num").textContent = known ? (sound.muted ? "muto" : sound.level) : "− +";
}
// Solo l'ultimo valore: se la rete e' lenta non si accumulano comandi vecchi.
function setVolume(level) {
  sound.level = sound.next = level; sound.muted = false;
  drawLevel();
  sound.timer ??= setTimeout(function send() {
    sound.timer = null;
    if (sound.next === null) return;
    sendWs({ volume: sound.next });
    sound.next = null;
  }, 50);
}
function onVolume({ volume, muted }) {
  if (sound.next !== null || sound.timer) return;  // comanda il dito
  Object.assign(sound, { level: volume, muted });
  drawLevel();
}
