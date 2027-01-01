// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
const $ = (s) => document.querySelector(s);
const HARD = { k1: "Tasto 1", k2: "Tasto 2", k3: "Tasto 3", k4: "Tasto 4", k5: "Tasto 5", k6: "Tasto 6",
  enc_left: "Rotary ◀", enc_right: "Rotary ▶", enc_push: "Rotary ●" };
const TYPES = { shortcut: "Scorciatoia", text: "Scrivi testo", media: "Multimedia", obs: "OBS", wirecast: "Wirecast", profile: "Cambia profilo", macro: "Macro (più passi)" };
const MEDIA = { playpause: "Play / pausa", next: "Successivo", prev: "Precedente", stop: "Stop", volup: "Volume +", voldown: "Volume -", mute: "Muto", brightup: "Luminosità +", brightdown: "Luminosità -" };
let pageVersion = "", state = null, edit = null, editProfile = "", editPage = 0, selected = "0", dirty = false;

// Crea elementi senza innerHTML: etichette e nomi restano sempre testo.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(t.timer); t.timer = setTimeout(() => (t.hidden = true), 3500);
}
async function api(path, method = "GET", body) {
  if (OFFLINE) return offlineApi(path, method, body);
  const res = await fetch(path, { method, headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined });
  if (res.status === 401 && path !== "/api/login") { $("#login").hidden = false; throw new Error("serve il PIN"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

// "svg:nome" = icona del set (icons.js); "logo:nome" = logo di un programma (logos.js); qualsiasi altro testo (emoji) resta testo.
function iconNode(icon = "") {
  const box = el("span", { className: "icon" });
  if (icon.startsWith("png:")) {  // icona personale (myicons.js)
    const src = iconSource(icon.slice(4));
    if (src) box.append(el("img", { src, alt: "", draggable: false, decoding: "sync" }));
    return box;
  }
  const logo = icon.startsWith("logo:") && Object.hasOwn(LOGOS, icon.slice(5)) && LOGOS[icon.slice(5)];
  const path = logo ? logo[1] : icon.startsWith("svg:") && Object.hasOwn(ICONS, icon.slice(4)) && ICONS[icon.slice(4)];
  if (!path) { box.textContent = icon; return box; }
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  if (logo) { svg.setAttribute("class", "logo"); svg.style.color = logo[0]; }
  const shape = document.createElementNS(ns, "path");
  shape.setAttribute("d", path);
  svg.append(shape);
  box.append(svg);
  return box;
}

function isOn(key) {
  if (key.type !== "obs" || !state.obs.online) return false;
  const [action] = key.value.split(":", 1), target = key.value.slice(action.length + 1);
  return (action === "record" && state.obs.recording) || (action === "stream" && state.obs.streaming)
    || (action === "scene" && state.obs.scene === target);
}
// Miniature delle scene in onda e in anteprima: aggiornate senza ridisegnare i tasti.
const thumbs = {};
function showThumb(button) {
  const image = thumbs[button.dataset.scene];
  if (!image) return;
  let img = button.querySelector("img");
  if (!img) { img = el("img", { className: "thumb", alt: "", draggable: false }); button.prepend(img); button.classList.add("hasthumb"); }
  img.src = image;
}
function onThumb({ thumb, image }) {
  if (!state.settings.obs_thumbs || ![state.obs.scene, state.obs.preview].includes(thumb)) return;
  thumbs[thumb] = image;
  document.querySelectorAll("#deck .key[data-scene]").forEach((b) => b.dataset.scene === thumb && showThumb(b));
}
// Stato di un tasto OBS: [classe, scritta]. In modalita' Studio: rosso = in onda, verde = anteprima.
function obsMark(key) {
  if (key.type !== "obs" || !state.obs.online) return ["", ""];
  const { scene, preview, muted } = state.obs;
  if (key.value === "studio") return preview ? ["preview", "Attiva"] : ["", ""];
  if (key.value.startsWith("mute:")) return muted[key.value.slice(5)] ? ["muted", "MUTO"] : ["", ""];
  if (!preview || !key.value.startsWith("scene:")) return ["", ""];
  const name = key.value.slice(6);
  return name === scene ? ["", "In onda"] : name === preview ? ["preview", "Anteprima"] : ["", ""];
}
function render() {
  showUpdate();
  for (const name of Object.keys(thumbs))
    if (!state.obs.online || !state.settings.obs_thumbs || ![state.obs.scene, state.obs.preview].includes(name)) delete thumbs[name];
  const keys = [], at = [state.doc.active, state.view.page, state.view.sheet];
  for (let i = 0; i < 15; i++) {
    const key = state.view.keys[i];
    const button = el("button", { className: "key" });
    if (key) {
      button.style.background = key.color || "#2b3a55";
      button.classList.toggle("bare", !key.label);
      button.append(iconNode(key.icon),
        el("span", { className: "label", textContent: key.label || "" }));
      button.classList.toggle("off", !!key.off);
      if (key.off) button.append(el("span", { className: "note", textContent: "solo Mac" }));
      const hint = state.settings.hints && hintOf(key);
      if (hint) button.append(el("span", { className: "hint", textContent: hint }));
      button.classList.toggle("on", isOn(key));
      const [mark, note] = obsMark(key);
      if (mark) button.classList.add(mark);
      if (note) button.append(el("span", { className: "note", textContent: note }));
      if (key.type === "obs" && key.value.startsWith("scene:")) { button.dataset.scene = key.value.slice(6); showThumb(button); }
      if (key.type === "wirecast") { button.dataset.wirecast = key.value; button.dataset.label = key.label || ""; }
      button.onclick = () => api("/api/press", "POST", { slot: String(i), at }).catch((e) => toast(e.message));
    }
    keys.push(button);
  }
  $("#deck").replaceChildren(...keys);
  wirecastKeys();
  renderBar();
  renderMixer();
  renderEntry();
  if (state.unknown.id !== asking) asking = "";
  if (state.confirm) renderConfirm(); else if (!asking) renderAsk(state.ask);
}

// Il profilo su un PC Windows: lo calcola il server dai tasti.
const WINDOWS = { yes: "Mac e PC", maybe: "PC da provare", part: "PC in parte", no: "solo Mac" };
const onWindows = () => state.computers?.target === "pc" && state.settings.platform === "mac" && state.settings.pc_platform === "win";
const WINDOWS_TEXT = { yes: "ha le scorciatoie per Windows.", maybe: "le scorciatoie sono solo convertite (cmd diventa ctrl): provale.",
  part: "alcuni tasti non funzionano e appaiono spenti.", no: "non funziona, i tasti appaiono spenti." };
const appName = (id) => state.app_names[id] || id;
// "" = in primo piano o non noto; altrimenti "chiuso" o "in secondo piano".
function away() {
  const app = state.linked[state.doc.active];
  if (!app || state.apps.status !== "ok" || state.apps.front === app) return "";
  return state.apps.running.includes(app) ? "in secondo piano" : "chiuso";
}
function switchTo(id) {
  $("#picker").hidden = true;
  if (edit) edit.active = edit.profiles[id] ? id : edit.active;
  return api("/api/profiles", "PUT", { ...state.doc, active: id }).then(() => true, (e) => toast(e.message));
}
// Tessera tenuta premuta: il profilo e, sul Mac, il suo programma davanti; se e' chiuso lo apre.
async function switchAndOpen(id) {
  const app = state.linked[id], { status, front, running } = state.apps, name = app && appName(app);
  if (!await switchTo(id)) return;
  if (!app) return toast("Questo profilo non ha un programma da aprire");
  if (status === "offline") return toast("Mac non collegato");
  if (front === app) return;
  try { const r = await api("/api/app", "POST", { open: true }); toast(r.error || (running.includes(app) ? `Passo a ${name}` : `Apro ${name}…`)); }
  catch (e) { toast(e.message); }
}
// Tocco breve e pressione lunga sulla stessa tessera. Scorrendo col dito non parte niente.
function tapOrHold(button, tap, hold) {
  let timer = null, from = null, held = false;
  const stop = () => { clearTimeout(timer); timer = null; button.classList.remove("holding"); };
  button.onpointerdown = (e) => {
    stop(); held = false; from = [e.clientX, e.clientY];
    if (e.button) return;
    button.classList.add("holding");
    timer = setTimeout(() => { stop(); held = true; hold(); }, 600);
  };
  button.onpointermove = (e) => { if (timer && Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 10) stop(); };
  button.onpointerup = button.onpointerleave = button.onpointercancel = stop;
  button.oncontextmenu = button.ondragstart = (e) => e.preventDefault();
  button.onclick = () => { if (!held) tap(); held = false; };
  return button;
}
const profileIcon = (id, p = state.doc.profiles[id]) => p.icon || state.profile_icons[id] || p.name.trim().slice(0, 2).toUpperCase();
let profileShown = "", dockShown = "", noticeShown = "";
// Si ridisegna solo se cambia: un aggiornamento non deve annullare un tocco ne' ripetere l'avviso.
function renderBar() {
  const { status, front } = state.apps, { profiles, active } = state.doc, linked = state.linked;
  const { pages, page, sheet, sheets } = state.view, how = away();
  $("#bar").hidden = false;
  document.body.classList.add("bar");
  document.body.classList.toggle("bartop", state.settings.bar === "top");
  const level = onWindows() && state.windows?.[active];
  const note = how || (level && level !== "yes" ? WINDOWS[level] : "") || (state.via === "bluetooth" ? "via Bluetooth" : "");
  if (profileShown !== profiles[active].name + "|" + how + note) {
    profileShown = profiles[active].name + "|" + how + note;
    $("#profile").classList.toggle("away", !!how);
    $("#profile").replaceChildren(el("span", { className: "label", textContent: "☰ " + profiles[active].name }),
      note ? el("span", { className: "note", textContent: note }) : "");
  }
  const items = JSON.stringify(state.view, ["pages", "name", "icon", "page", "sheet", "sheets"]);
  if (items !== dockShown) {
    dockShown = items;
    const buttons = pages.length < 2 ? [] : pages.map((p, i) => el("button", { className: i === page ? "current" : "", title: p.name,
      onclick: () => goPage(i) }, iconNode(p.icon), el("small", { textContent: p.name })));
    const turn = (step, text, title) => el("button", { className: "turn", textContent: text, title,
      onclick: () => goPage(page, (sheet + step + sheets) % sheets) });
    if (sheets > 1) buttons.push(turn(-1, "‹", "Precedente"), el("span", { className: "count", textContent: `${sheet + 1}/${sheets}` }), turn(1, "›", "Successiva"));
    $("#dock").replaceChildren(...buttons);
  }
  renderComputer();
  renderPairing();
  renderTouch();
  // Meet e StreamYard stanno nel browser: con quello davanti non serve proporre il suo profilo.
  const target = status === "ok" && front && linked[active] !== front && !state.in_browser
    && Object.keys(linked).find((id) => linked[id] === front);
  const busy = state.macro && `■ Ferma: ${state.macro.label} ${state.macro.step}/${state.macro.total}`;
  const fresh = !target && status === "ok" && state.unknown.id;
  const text = busy ? busy : target ? `Passa a ${profiles[target].name}` : fresh ? `＋ Profilo per ${state.unknown.name}`
    : state.computers?.target === "pc" ? (state.computers.seen[state.computers.current] === false ? `${state.computer.name} non collegato` : "")
    : status === "offline" ? "Mac non collegato" : front && !touch() ? `Sul Mac: ${appName(front)}` : "";
  $("#notice").hidden = touch() && !text;
  if (text + "|" + (target || fresh) === noticeShown) return;
  noticeShown = text + "|" + (target || fresh);
  $("#notice").replaceChildren(busy ? el("button", { className: "stop", textContent: text, onclick: () => sendWs({ stop: true }) }) : target ? el("button", { textContent: text, onclick: () => switchTo(target) })
    : fresh ? el("button", { className: "new", textContent: text, onclick: renderNew }) : text);
}
// Quale computer si comanda: compare solo con piu' di uno. Due = due pulsanti; di piu' = il nome, che apre l'elenco.
const KINDS = { app: "Mac con l'app BeCockpit", s3: "Con chiavetta S3 (Wi-Fi)", c3: "Con tastiera Bluetooth C3" };
const here = (id) => ({ true: "collegato", false: "non risponde" })[state.computers?.seen[id]] || "…";
const useComputer = (id) => api("/api/computer", "POST", { target: id }).catch((e) => toast(e.message));
let computerShown = "";
function renderComputer() {
  const c = state.computers, box = $("#computer"), text = JSON.stringify(c);
  box.hidden = !c;
  if (!c) $("#computers").hidden = true;
  if (!c || text === computerShown) return;
  computerShown = text;
  const button = (pc, more, onclick) => el("button", { title: more ? "Scegli il computer" : `Comanda ${pc.name}`, onclick,
    className: `${pc.kind === "app" ? "mac" : "pc"}${c.current === pc.id ? " current" : ""}${c.seen[pc.id] === false ? " gone" : ""}` },
    el("span", { textContent: pc.name }), more ? " ▾" : "");
  box.replaceChildren(...(c.list.length > 2 ? [button(c.list.find((pc) => pc.id === c.current), true, openComputers)]
    : c.list.map((pc) => button(pc, false, () => c.current === pc.id || useComputer(pc.id)))));
  if (!$("#computers").hidden) fillComputers();
  document.querySelectorAll("[data-computer]").forEach((e) => (e.textContent = here(e.dataset.computer) + (e.dataset.computer === c.current ? ", in uso" : "")));
}
function fillComputers() {
  const c = state.computers, close = () => ($("#computers").hidden = true);
  $("#computers").replaceChildren(...c.list.map((pc) => el("button", { className: `key${pc.id === c.current ? " current" : ""}${c.seen[pc.id] === false ? " gone" : ""}`,
    onclick: () => { close(); if (pc.id !== c.current) useComputer(pc.id); } },
    iconNode("svg:schermo"), el("span", { className: "label", textContent: pc.name }),
    el("span", { className: "note", textContent: pc.id === c.current ? "in uso" : here(pc.id) }))),
    el("button", { className: "key", onclick: close }, iconNode("✕"), el("span", { className: "label", textContent: "Chiudi" })));
}
function openComputers() {
  if (busyConfig()) return;
  $("#picker").hidden = $("#pages").hidden = true;
  fillComputers();
  $("#computers").hidden = !$("#computers").hidden;
}
// Abbinamento Bluetooth con un Mac: lo fa il Raspberry, qui si confronta il numero. Si vede su tutti gli schermi.
const bluetooth = (body) => api("/api/bluetooth", "POST", body).catch((e) => toast(e.message));
let pairingShown = "", bonds = {};
function renderPairing() {
  const p = state.bluetooth || {}, box = $("#pairing"), text = JSON.stringify(p);
  box.hidden = !p.step;
  if (text === pairingShown) return;
  pairingShown = text;
  if (!p.step) return;
  const over = p.step === "done" || p.step === "failed";
  if (over) loadBonds();
  box.replaceChildren(el("div", { className: "box" }, el("h3", { textContent: `Bluetooth con ${p.name}` }),
    el("p", { textContent: p.text }), p.code ? el("p", { className: "code", textContent: p.code }) : "",
    el("div", { className: "row" },
      over ? el("button", { textContent: "Chiudi", onclick: () => bluetooth({ action: "close" }) }) : el("button", { textContent: p.code ? "È diverso" : "Annulla", onclick: () => bluetooth(p.code ? { action: "answer", yes: false } : { action: "cancel" }) }),
      p.step === "ask" ? el("button", { className: "yes", textContent: "È uguale", onclick: () => bluetooth({ action: "answer", yes: true }) }) : "")));
}
async function loadBonds() {
  if (!state.bluetooth) return;
  bonds = (await bluetooth({ action: "status" }))?.bonds || {};
  document.querySelectorAll("[data-bond]").forEach(showBond);
}
function showBond(e) {
  const id = e.dataset.bond, on = bonds[id], name = state.settings.computers.find((c) => c.id === id)?.name;
  e.replaceChildren(el("span", { textContent: id in bonds ? (on ? "Bluetooth abbinato" : "Bluetooth da abbinare") : "" }),
    id in bonds ? el("button", { textContent: on ? "Dimentica" : "Abbina Bluetooth", onclick: async () => {
      if (!on) return bluetooth({ action: "pair", id });
      if (!confirm(`Dimenticare l'abbinamento Bluetooth con ${name}?`)) return;
      if (await bluetooth({ action: "forget", id })) toast("Fatto. Toglilo anche dal Mac: Impostazioni di Sistema > Bluetooth");
      loadBonds();
    } }) : "");
}
// Elenco dei computer nelle impostazioni: vale dopo "Salva impostazioni", tranne "Comanda questo", che e' subito.
function computersForm(s) {
  const box = el("div", {}), copy = (list) => JSON.parse(JSON.stringify(list));
  const status = (id) => {
    const span = el("span", { textContent: here(id) + (id === state.computers.current ? ", in uso" : "") });
    span.dataset.computer = id;
    return span;
  };
  const bond = (id) => {
    const row = el("div", { className: "row" });
    row.dataset.bond = id;
    showBond(row);
    return row;
  };
  const draw = () => box.replaceChildren(...s.computers.map((pc, i) => el("div", { className: "pcrow" },
    el("div", { className: "row" },
      field("Nome", input(pc.name, (v) => (pc.name = v), { maxLength: 12 })),
      field("Come si collega", select(KINDS, pc.kind, (v) => { pc.kind = v; draw(); }))),
    el("div", { className: "row" },
      pc.kind === "c3" ? "" : field(pc.kind === "app" ? "Indirizzo del Mac" : "Indirizzo della chiavetta", input(pc.host, (v) => (pc.host = v), { placeholder: pc.kind === "app" ? "mac-studio.local" : "becockpit-s3.local" })),
      pc.kind === "app" ? "" : field("Sistema", select({ win: "Windows", mac: "Mac" }, pc.platform, (v) => (pc.platform = v))),
      field("Tastiera", select({ it: "Italiana", us: "USA" }, pc.layout, (v) => (pc.layout = v)))),
    el("div", { className: "row" },
      pc.id && state.computers ? el("button", { textContent: "Comanda questo", onclick: () => useComputer(pc.id) }) : "",
      s.computers.length > 1 ? el("button", { textContent: "🗑 Togli", onclick: () => { s.computers.splice(i, 1); draw(); } }) : "",
      pc.id && state.computers ? status(pc.id) : ""),
    pc.id && state.bluetooth && pc.kind === "app" ? bond(pc.id) : "")),
    s.computers.length < 8 ? el("button", { textContent: "➕ Aggiungi un computer", onclick: () => { s.computers.push({ name: "", kind: "app", host: "", platform: "win", layout: "it" }); draw(); } }) : "");
  draw();
  setTimeout(loadBonds, 0);
  // Dopo il salvataggio i computer nuovi hanno il loro identificativo: si riparte da quelli.
  return [box, async () => { s.computers = copy((await api("/api/state")).settings.computers); draw(); loadBonds(); }];
}
// Programma senza profilo: si chiede solo dopo il tocco su "＋ Profilo per ...".
let asking = "";
function renderNew() {
  const box = $("#ask"), { id, name } = state.unknown;
  if (!id || busyConfig()) return;
  asking = id;
  const reply = (never, model) => () => {
    asking = ""; box.hidden = true; $("#picker").hidden = true;
    api("/api/newprofile", "POST", { id, never, model }).then(() => toast(never ? `Non lo chiederò più per ${name}` : `Profilo ${name} creato`), (e) => toast(e.message));
  };
  box.replaceChildren(el("div", { className: "box" },
    el("p", { textContent: state.unknown.ready ? `Per ${name} c'è già un profilo pronto.` : `Che tipo di programma è ${name}? I comandi comuni (apri, salva, copia, incolla, annulla…) ci sono sempre.` }),
    el("div", { className: "models" }, ...Object.entries(state.unknown.ready ? { comuni: "Aggiungi il profilo" } : state.models).map(([model, text]) =>
      el("button", { className: "yes", textContent: text, onclick: reply(false, model) }))),
    el("div", { className: "row" },
      el("button", { textContent: "Non ora", onclick: () => { asking = ""; box.hidden = true; } }),
      el("button", { textContent: "Mai per questa app", onclick: reply(true) }))));
  box.hidden = false;
}
// PIN e indirizzo per entrare da un altro dispositivo: solo sul display.
function devicesForm() {
  if (location.hostname !== "localhost") return "";
  const info = el("p", { className: "pinshow" });
  return el("div", {}, el("h3", { textContent: "Altri dispositivi" }),
    el("button", { textContent: "Mostra indirizzo e PIN", onclick: () => {
      if (info.textContent) return (info.textContent = "");
      api("/api/pin").then(({ address, pin }) => (info.textContent = `${address}  PIN ${pin}`), (e) => toast(e.message));
    } }), info);
}
// Tastiera C3: abbinamento con un computer senza app.
function c3Row() {
  const info = el("span", { textContent: "" });
  const power = el("button", { hidden: true }), check = () => ask("status", status);
  const ask = (action, show) => api("/api/c3", "POST", { action }).then((r) => (info.textContent = r.error || show(r.reply)), (e) => toast(e.message));
  const status = (r) => {
    const n = (name) => Number((r.match(new RegExp(name + "=(\\d+)")) || [])[1]);
    const on = n("acceso");  // con il programma vecchio del C3 manca: il pulsante non compare
    power.hidden = Number.isNaN(on);
    power.textContent = on ? "Spegni" : "Accendi";
    power.onclick = () => ask(on ? "off" : "on", (reply) => { if (reply !== "OK") return reply; setTimeout(check, 400); return on ? "Spengo…" : "Accendo…"; });
    if (on === 0) return "Tastiera spenta: nessun computer la vede";
    return n("pc") ? "Computer collegato" : n("abbinamento") ? "In attesa del codice" : n("dispositivi") ? "Abbinato, computer non collegato" : "Nessun computer abbinato";
  };
  return el("details", { ontoggle: (e) => e.target.open && check() }, el("summary", { textContent: "Tastiera Bluetooth C3" }),
    el("div", { className: "row" },
      power,
      el("button", { textContent: "Stato", onclick: check }),
      el("button", { textContent: "Abbina un computer", onclick: () => ask("pair", (r) => `Entro 3 minuti: sul computer aggiungi il dispositivo Bluetooth BeCockpit e scrivi ${r.replace("PASSKEY ", "")}`) }),
      el("button", { textContent: "Dimentica i computer", onclick: () => confirm("Dimenticare tutti i computer abbinati al C3?") && ask("forget", () => "Fatto. Togli BeCockpit anche dal Bluetooth del computer.") })),
    info);
}
function togglePin(id) {
  const dock = state.doc.dock || [];
  if (!dock.includes(id) && dock.length >= 8) return toast("Massimo 8 profili in evidenza");
  const next = dock.includes(id) ? dock.filter((x) => x !== id) : [...dock, id];
  api("/api/profiles", "PUT", { ...state.doc, dock: next })
    .then(() => { state.doc.dock = next; if (edit) edit.dock = next; fillPicker(); }, (e) => toast(e.message));
}
function renderConfirm() {
  const box = $("#ask"), wirecast = state.confirm.startsWith("wirecast "), start = state.confirm === "StartStream" || state.confirm === "wirecast live 1";
  const reply = (yes) => () => { box.hidden = true; api("/api/stream", "POST", { yes }).then((r) => r.error && toast(r.error), (e) => toast(e.message)); };
  box.replaceChildren(el("div", { className: "box" },
    el("p", { textContent: (start ? "Avviare la diretta" : "Fermare la diretta") + (wirecast ? " di Wirecast?" : "?") }),
    el("div", { className: "row" },
      el("button", { className: "yes", textContent: "Sì", onclick: reply(true) }),
      el("button", { textContent: "No", onclick: reply(false) }))));
  box.hidden = false;
}
function renderAsk(open) {
  const box = $("#ask"), how = away();
  box.hidden = !open || !how;
  if (box.hidden) return;
  const name = appName(state.linked[state.doc.active]);
  const reply = (yes) => () => {
    box.hidden = true;
    api("/api/app", "POST", { open: yes }).then((r) => yes && toast(r.error || `Apro ${name}…`), (e) => toast(e.message));
  };
  const always = () => { box.hidden = true; api("/api/app", "POST", { open: true, always: true }).then((r) => toast(r.error || "D'ora in poi passo da solo al programma. Si cambia nelle impostazioni."), (e) => toast(e.message)); };
  box.replaceChildren(el("div", { className: "box" },
    el("p", { textContent: how === "chiuso" ? `${name} è chiuso. Aprirlo?` : `${name} non è in primo piano. Passare a ${name}?` }),
    el("div", { className: "row" },
      el("button", { className: "yes", textContent: "Sì", onclick: reply(true) }),
      how === "chiuso" ? "" : el("button", { textContent: "Sempre", title: "Passa al programma e manda il tasto, da ora in poi senza chiedere", onclick: always }),
      el("button", { textContent: "No", onclick: reply(false) }),
      el("button", { textContent: "Altri profili", onclick: () => { reply(false)(); openPicker(); } }))));
}

// ☰ fisso nella dock: tocco breve = sempre i profili (mai una domanda che blocchi l'uscita), pressione di 1 s = configurazione.
const busyConfig = () => !$("#config").hidden;
{
  const button = $("#profile");
  let timer = null;
  const cancel = () => { clearTimeout(timer); timer = null; button.classList.remove("holding"); };
  button.onpointerdown = () => {
    if (!state || busyConfig()) return;
    button.classList.add("holding");
    timer = setTimeout(() => { cancel(); openConfig(); }, 1000);
  };
  button.onpointerup = () => { if (timer) { cancel(); openPicker(); } };
  button.onpointerleave = button.onpointercancel = cancel;
  button.oncontextmenu = (e) => e.preventDefault();
}
function goPage(page, sheet = 0) {
  if (busyConfig()) return;
  $("#picker").hidden = $("#pages").hidden = true;
  api("/api/page", "POST", { page, sheet }).catch((e) => toast(e.message));
}
let pickerOrder = [];
const byName = (profiles) => Object.entries(profiles).sort(([, a], [, b]) => a.name.localeCompare(b.name, "it", { numeric: true, sensitivity: "base" }));
function fillPicker() {
  const picker = $("#picker"), dock = state.doc.dock || [], all = state.doc.profiles;
  const how = away(), name = how && appName(state.linked[state.doc.active]);
  const launch = how ? [el("button", { className: "key launch", onclick: () => {
    picker.hidden = true;
    api("/api/app", "POST", { open: true }).then((r) => toast(r.error || `Apro ${name}…`), (e) => toast(e.message));
  } }, el("span", { className: "label", textContent: (how === "chiuso" ? "Apri " : "Porta avanti ") + name }), el("span", { className: "note", textContent: how }))] : [];
  launch.push(el("button", { className: "key", onclick: openWrite }, iconNode("⌨"), el("span", { className: "label", textContent: "Scrivi un testo" })),
    el("button", { className: "key", onclick: () => { picker.hidden = true; openConfig(); } }, iconNode("svg:matita"), el("span", { className: "label", textContent: "Crea o modifica" }), el("span", { className: "note", textContent: "i tuoi profili" })));
  if (state.update?.latest) launch.push(el("button", { className: "key update", onclick: startUpdate }, iconNode("svg:importa"),
    el("span", { className: "label", textContent: "Versione " + state.update.latest }), el("span", { className: "note", textContent: state.update.can ? "tocca per aggiornare" : "disponibile" })));
  const badge = (id) => state.computers && state.windows?.[id] ? el("span", { className: "note win-" + state.windows[id], textContent: WINDOWS[state.windows[id]] }) : "";
  picker.replaceChildren(...launch, ...pickerOrder.filter((id) => all[id]).map((id) => [id, all[id]]).map(([id, p]) => el("div", { className: "pick" },
    tapOrHold(el("button", { className: "key" + (onWindows() && state.windows?.[id] === "no" ? " off" : "") }, iconNode(profileIcon(id)), el("span", { className: "label", textContent: p.name }), badge(id)),
      () => switchTo(id), () => switchAndOpen(id)),
    el("button", { className: "pin" + (dock.includes(id) ? " on" : ""), textContent: "📌", title: "Metti tra i primi", onclick: () => togglePin(id) }))),
  el("button", { className: "key", textContent: "✕ Chiudi", onclick: () => (picker.hidden = true) }));
}
function openPicker() {
  $("#pages").hidden = true;
  const dock = state.doc.dock || [];
  pickerOrder = [...dock, ...byName(state.doc.profiles).map(([id]) => id).filter((id) => !dock.includes(id))];  // prima i fissati, poi per nome
  fillPicker();
  // Ritardo: evita che lo stesso tocco prema un profilo appena comparso.
  setTimeout(() => ($("#picker").hidden = false), 50);
}

function openConfig() {
  edit = structuredClone(state.doc); editProfile = edit.active; selected = "0"; dirty = false;
  editPage = state.view.pages[state.view.page].mixer ? 0 : state.view.page;
  $("#config").hidden = false;
  renderConfig();
}
function field(text, input) { return el("label", {}, text, input); }
function select(options, value, onchange) {
  const s = el("select", {}, ...Object.entries(options).map(([v, t]) => el("option", { value: v, textContent: t })));
  s.value = value; s.onchange = () => onchange(s.value);
  return s;
}
function input(value, oninput, extra = {}) {
  const i = el("input", { value, ...extra });
  i.oninput = () => oninput(i.value);
  return i;
}
const CODES = { Enter: "enter", Escape: "esc", Tab: "tab", Space: "space", Backspace: "backspace", Delete: "delete",
  Home: "home", End: "end", PageUp: "pageup", PageDown: "pagedown", ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" };
function capture(event, target, done) {
  event.preventDefault();
  if (["Control", "Shift", "Alt", "Meta", "AltGraph"].includes(event.key)) return;
  let name = CODES[event.code];
  if (!name && /^F\d+$/.test(event.key)) name = event.key.toLowerCase();
  if (!name && /^Key[A-Z]$/.test(event.code)) name = event.key.length === 1 && /[a-z]/i.test(event.key) ? event.key.toLowerCase() : event.code[3].toLowerCase();
  if (!name && /^Digit\d$/.test(event.code)) name = event.code[5];
  if (!name && event.key.length === 1) name = event.key === "+" ? "plus" : event.key.toLowerCase();
  if (!name) return;
  const mods = [event.ctrlKey && "ctrl", event.altKey && "alt", event.shiftKey && "shift",
    event.metaKey && (state.settings.platform === "mac" ? "cmd" : "win")].filter(Boolean);
  target.value = [...mods, name].join("+");
  done(target.value);
}

const appOf = (profile) => profile.app ?? state.linked[editProfile] ?? "";
function renderConfig() {
  const profile = edit.profiles[editProfile], page = editPage ? profile.pages[editPage - 1] : profile;
  const slotButton = (slot, caption) => {
    const k = page.keys[slot];
    const b = el("button", { className: slot === selected ? "sel" : "", textContent: k ? "" : caption,
      onclick: () => { selected = slot; renderConfig(); } });
    if (k) { b.style.background = k.color || ""; b.append(iconNode(k.icon), el("span", { textContent: k.label || "" })); }
    return b;
  };
  const header = el("div", { className: "row" },
    select(Object.fromEntries(byName(edit.profiles).map(([id, p]) => [id, p.name + (state.windows?.[id] ? `  (${WINDOWS[state.windows[id]]})` : "")])), editProfile,
      (v) => { editProfile = v; editPage = 0; renderConfig(); }),
    select({ "": "➕ Nuovo profilo", vuoto: "Vuoto, da zero", ...state.models, ...Object.fromEntries(Object.entries(state.ready || {}).sort((a, b) => a[1].localeCompare(b[1])).map(([id, name]) => [id, `Pronto: ${name}`])) }, "", async (model) => {
      try {
        const id = "p" + Date.now().toString(36), ready = model === "vuoto" ? null : (OFFLINE ? state.model_profiles : await api("/api/models"))?.[model];
        edit.profiles[id] = ready ? structuredClone(ready) : { name: "Nuovo profilo", keys: {} };
        editProfile = id; editPage = 0; dirty = true;
      } catch (e) { toast(e.message); }
      renderConfig();
    }),
    el("button", { textContent: "⧉ Duplica", title: "Una copia di questo profilo, da cambiare come vuoi", onclick: () => {
      if (Object.keys(edit.profiles).length >= 100) return toast("Massimo 100 profili");
      const id = "p" + Date.now().toString(36);
      edit.profiles[id] = { ...structuredClone(profile), name: profile.name.slice(0, 24) + " copia", icon: profileIcon(editProfile, profile), app: appOf(profile) };
      editProfile = id; dirty = true; renderConfig();
    } }),
    el("button", { textContent: "🗑 Elimina", onclick: removeProfile }),
    el("button", { textContent: "💾 Salva", onclick: saveProfiles }),
    OFFLINE ? "" : el("button", { textContent: "✕ Chiudi", onclick: () => {
      if (!dirty || confirm("Chiudere senza salvare?")) $("#config").hidden = true;
    } }));
  const about = el("div", { className: "row about" },
    field("Nome del profilo", input(profile.name, (v) => { profile.name = v; dirty = true; }, { maxLength: 30 })),
    field("Programma collegato", select({ "": "Nessun programma", ...(state.unknown?.id ? { [state.unknown.id]: state.unknown.name + " (davanti adesso)" } : {}), ...state.app_names, ...(appOf(profile) ? { [appOf(profile)]: appName(appOf(profile)) } : {}) },
      appOf(profile), (v) => { profile.app = v; dirty = true; })));
  const grid = el("div", {},
    el("div", { className: "mini" }, ...Array.from({ length: 15 }, (_, i) => slotButton(String(i), String(i + 1)))),
    editProfile === "obs" && !editPage ? el("label", { textContent: "Gli spazi liberi mostrano da soli le scene di OBS." }) : "",
    el("h3", { textContent: editPage ? "Tasti fisici e rotary (vuoto = come nella prima pagina)" : "Tasti fisici e rotary" }),
    el("div", { className: "mini" }, ...Object.entries(HARD).map(([s, c]) => slotButton(s, c))),
    el("h3", { textContent: "Touch bar: tasti rapidi, sempre visibili" }),
    el("div", { className: "mini" }, ...Object.entries(BAR).map(([s, c]) => slotButton(s, c))),
    el("label", { textContent: editPage ? "Vuoto = come nella prima pagina." : "La barra scorre col dito. Se sono tutti vuoti mostra i tasti fisici da 1 a 5." }));
  const level = state.windows?.[editProfile];
  const windows = level ? el("label", { textContent: `${WINDOWS[level]}. Su un PC Windows ${WINDOWS_TEXT[level]}${dirty ? " Si aggiorna quando salvi." : ""}` }) : "";
  const icon = iconPicker({ icon: profileIcon(editProfile, profile) }, ({ icon: v }) => { profile.icon = v; dirty = true; renderConfig(); }, "Icona del profilo ");
  $("#config").replaceChildren(header, about, windows, icon, pageForm(profile, page), el("div", { className: "cols" }, grid, keyForm(page)), backupForm(), OFFLINE ? "" : updateForm(), OFFLINE ? "" : systemForm(), powerForm(), terminalForm(), OFFLINE ? "" : settingsForm());
  if (OFFLINE) $("#config").prepend(syncForm());
}
function pageForm(profile, page) {
  const pages = profile.pages || [], nameField = editPage ? "name" : "page", iconField = editPage ? "icon" : "page_icon";
  const names = [profile.page, ...pages.map((p) => p.name)];  // senza nome: "Pagina n"
  const icon = { icon: page[iconField] || "svg:griglia" };
  return el("div", {}, el("div", { className: "row" },
    select(Object.fromEntries(names.map((n, i) => [i, `Pagina ${i + 1}${n ? ": " + n : ""}`])), String(editPage), (v) => { editPage = Number(v); renderConfig(); }),
    input(page[nameField] || "", (v) => { page[nameField] = v; dirty = true; }, { id: "pagename", maxLength: 20, title: "Nome della pagina", placeholder: `Pagina ${editPage + 1}` }),
    el("button", { textContent: "➕ Pagina", onclick: () => {
      if (pages.length >= 5) return toast("Massimo 5 pagine oltre alla prima");
      profile.pages = [...pages, { name: "", icon: "svg:griglia", keys: {} }];
      editPage = profile.pages.length; dirty = true; renderConfig();
    } }),
    editPage ? el("button", { textContent: "🗑 Pagina", onclick: () => {
      if (!confirm(`Eliminare la pagina "${page.name}"?`)) return;
      profile.pages.splice(editPage - 1, 1); editPage = 0; dirty = true; renderConfig();
    } }) : ""),
    iconPicker(icon, ({ icon: v }) => { page[iconField] = v; dirty = true; renderConfig(); }, "Icona della pagina "));
}
function removeProfile() {
  if (Object.keys(edit.profiles).length === 1) return toast("Serve almeno un profilo");
  if (!confirm(`Eliminare il profilo "${edit.profiles[editProfile].name}"?`)) return;
  delete edit.profiles[editProfile];
  for (const p of Object.values(edit.profiles))
    for (const page of [p, ...(p.pages || [])])
      for (const [slot, k] of Object.entries(page.keys)) if (k.type === "profile" && !edit.profiles[k.value]) delete page.keys[slot];
  if (edit.dock) edit.dock = edit.dock.filter((id) => edit.profiles[id]);
  editProfile = Object.keys(edit.profiles)[0]; editPage = 0;
  if (!edit.profiles[edit.active]) edit.active = editProfile;
  dirty = true; renderConfig();
}
async function saveProfiles() {
  try { await api("/api/profiles", "PUT", edit); dirty = false; toast(OFFLINE ? "Salvato sul Mac" : "Salvato"); }
  catch (e) { toast(e.message); }
}

function keyForm(profile) {
  const key = profile.keys[selected] || { label: "", icon: "", color: "#2b3a55", type: "shortcut", value: "" };
  const change = (name, value) => { key[name] = value; profile.keys[selected] = key; dirty = true; };
  const set = (values) => { Object.assign(key, values); profile.keys[selected] = key; dirty = true; renderConfig(); };
  const library = {};
  const platform = state.settings.platform;
  for (const [category, items] of Object.entries(state.library))
    items.forEach((item, i) => { if (item[platform]) library[`${category}|${i}`] = `${category}: ${item.name} (${item[platform]})`; });
  let value;
  if (key.type === "media") value = select({ "": "— scegli —", ...MEDIA }, key.value, (v) => change("value", v));
  else if (key.type === "profile") value = select({ "": "— scegli —", ...Object.fromEntries(byName(edit.profiles).map(([id, p]) => [id, p.name])) }, key.value, (v) => change("value", v));
  else if (key.type === "obs") {
    const options = { "": "— scegli —", record: "Avvia/ferma registrazione", stream: "Avvia/ferma diretta", transition: "Manda in onda (modalità Studio)", mixer: "Mixer",
      pause: "Pausa registrazione", studio: "Modalità Studio sì/no" };
    for (const s of state.obs.scenes) options["scene:" + s] = "Scena: " + s;
    for (const a of Object.keys(state.obs.muted))
      Object.assign(options, { ["mute:" + a]: "Muto: " + a, ["volup:" + a]: "Volume su: " + a, ["voldown:" + a]: "Volume giù: " + a });
    if (key.value) options[key.value] ||= key.value;
    value = el("div", {}, select(options, key.value, (v) => change("value", v)),
      input(key.value, (v) => change("value", v), { placeholder: "oppure scene:Nome / mute:Nome audio" }));
  } else if (key.type === "wirecast") {
    value = select({ "": "— scegli —", go: "Manda in onda", auto: "Diretta automatica sì/no", mute: "Muto casse sì/no", "rec 1": "Avvia registrazione", "rec 0": "Ferma registrazione",
      "live 1": "Avvia diretta", "live 0": "Ferma diretta", ...Object.fromEntries(Array.from({ length: 20 }, (_, i) => [`shot ${i + 1}`, `Inquadratura ${i + 1}`])) }, key.value, (v) => change("value", v));
  } else {
    value = input(key.value, (v) => change("value", v), { placeholder: key.type === "text" ? "testo da scrivere" : "es. cmd+shift+t" });
  }
  const record = el("input", { readOnly: true, placeholder: "tocca qui e premi la combinazione (con tastiera)" });
  record.onkeydown = (e) => capture(e, record, (v) => set({ value: v }));
  return el("div", {},
    el("h3", { textContent: HARD[selected] || BAR[selected] || `Tasto ${Number(selected) + 1}` }),
    field("Dalla libreria", select({ "": "— scegli —", ...library }, "", (v) => {
      if (!v) return;
      const [category, i] = v.split("|");
      const item = state.library[category][i];
      set({ label: item.name, icon: item.icon, type: item[platform + "_type"] || item.type || "shortcut", value: item[platform], steps: undefined });
    })),
    field("Etichetta", input(key.label, (v) => change("label", v), { maxLength: 30 })),
    iconPicker(key, set),
    field("Oppure emoji", input(/^(svg|png):/.test(key.icon) ? "" : key.icon, (v) => change("icon", v), { maxLength: 8 })),
    field("Colore", input(key.color, (v) => change("color", v), { type: "color" })),
    field("Tipo di azione", select(TYPES, key.type, (v) => set({ type: v, value: "", steps: v === "macro" ? [{ type: "shortcut", value: "" }] : undefined }))),
    key.type === "macro" ? macroForm(key, set, () => { profile.keys[selected] = key; dirty = true; }) : field("Valore", value),
    key.type === "shortcut" ? field("Registra", record) : "",
    el("button", { textContent: "Svuota tasto", onclick: () => { delete profile.keys[selected]; dirty = true; renderConfig(); } }));
}

let iconSet = Object.keys(ICON_SETS)[0];  // ultimo set scelto
function iconPicker(key, set, title = "Icona del tasto ") {
  const sets = { ...Object.fromEntries(Object.entries(ICON_SETS).map(([set, names]) => [set, names.split(" ").map((n) => "svg:" + n)])), "Programmi": Object.keys(LOGOS).map((n) => "logo:" + n) };
  const box = el("div");
  const draw = () => box.replaceChildren(
    el("div", { className: "iconsets" }, ...[...Object.keys(sets), "Le tue icone"].map((name) =>
      el("button", { className: name === iconSet ? "sel" : "", textContent: name, onclick: () => { iconSet = name; draw(); } }))),
    iconSet === "Le tue icone" ? myIcons(key, set) : el("div", { className: "icons" }, ...sets[iconSet].map((icon) =>
      el("button", { className: icon === key.icon ? "sel" : "", title: icon.split(":")[1], onclick: () => set({ icon }) }, iconNode(icon)))));
  const details = el("details", {}, el("summary", {}, title, iconNode(key.icon)), box);
  details.ontoggle = () => {
    if (!details.open) return;
    iconSet = key.icon?.startsWith("png:") ? "Le tue icone" : Object.keys(sets).find((s) => sets[s].includes(key.icon)) || iconSet;
    draw();
  };
  return details;
}

// Aggiornamenti: avviso discreto, si installa solo con un tocco e una conferma.
async function startUpdate() {
  const u = state.update;
  if (!u.can) return toast(`Versione ${u.latest} disponibile: come installarla è nel manuale`);
  if (!confirm((dirty ? "Hai modifiche non salvate: andranno perse.\n\n" : "") + `Installare la versione ${u.latest}?\n\nLa pulsantiera si ferma per circa mezzo minuto. I tuoi profili restano. Se qualcosa non va, torna da sola la versione di adesso.`)) return;
  try { await api("/api/update", "POST", { action: "install", version: u.latest }); dirty = false; $("#config").hidden = $("#picker").hidden = true; }
  catch (e) { toast(e.message); }
}
function updateForm() {
  const u = state.update;
  if (!u) return "";
  return el("div", {}, el("h3", { textContent: "Aggiornamenti" }),
    el("p", { textContent: `Versione installata: ${u.current}. ` + (u.latest ? `È disponibile la ${u.latest}.` : "") }),
    u.message ? el("p", { className: "warn", textContent: u.message }) : "",
    el("div", { className: "row" },
      u.can ? el("button", { className: "primary", textContent: `⤓ Aggiorna alla ${u.latest}`, onclick: startUpdate }) : "",
      el("button", { textContent: "Controlla ora", onclick: () => api("/api/update", "POST", { action: "check" })
        .then((r) => { toast(r.latest ? `Disponibile la versione ${r.latest}` : "Hai già l'ultima versione"); setTimeout(renderConfig, 300); }, (e) => toast(e.message)) })));
}
function showUpdate() {  // pallino su ☰ e avanzamento
  const u = state.update, box = $("#updating");
  $("#profile").classList.toggle("fresh", !!u?.latest);
  box.hidden = !u?.busy; box.textContent = u?.busy || "";
  if (u?.message && u.message !== showUpdate.told) toast(u.message);
  showUpdate.told = u?.message;
}
// Riavvio e spegnimento, solo sul Raspberry e sempre con una conferma.
// Aggiornamenti di Raspberry Pi OS: lavora il Raspberry da solo, qui si avvia e si guarda a che punto e'.
function systemForm() {
  if (!state.can_power) return "";
  const text = el("p", { className: "hint" }), row = el("div", { className: "row" }), box = el("div", {}, el("h3", { textContent: "Aggiornamento del sistema" }), text, row);
  let asked = 0;
  const start = async (action) => {
    try { await api("/api/system", "POST", { action }); asked = Date.now(); setTimeout(look, 1500); show({ running: true, text: "Avviato…" }); }
    catch (e) { toast(e.message); }
  };
  const reboot = async () => {
    if (!confirm("Riavviare il Raspberry? Torna in uno o due minuti.")) return;
    try { await api("/api/power", "POST", { action: "reboot" }); toast("Riavvio il Raspberry…"); } catch (e) { toast(e.message); }
  };
  const show = (s) => {
    const day = s?.when ? new Date(s.when * 1000).toLocaleString("it-IT", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "";
    text.textContent = !s ? "Da preparare una volta sola sul Raspberry, in ssh: software/sistema/installa.sh"
      : s.running ? `⏳ ${s.text}. Puoi chiudere questa pagina: il Raspberry va avanti da solo.`
      : s.text ? `${s.ok ? "" : "⚠️ "}${s.text}${s.security && s.action === "controlla" ? ` Di sicurezza: ${s.security}.` : ""} (${day})` : "Mai controllato.";
    row.replaceChildren(...(!s || s.running ? [] : [el("button", { textContent: "Controlla ora", onclick: () => start("check") }),
      s.count ? el("button", { className: "yes", textContent: `Installa ${s.count} aggiornamenti`, onclick: () => confirm("Aggiornare il sistema del Raspberry?\n\nDura da pochi minuti a mezz'ora. Non farlo durante una registrazione o una diretta, e non togliere la corrente.\n\nPrima salva una copia di profili e impostazioni.") && start("install") }) : "",
      s.reboot ? el("button", { textContent: "↻ Riavvia per completare", onclick: reboot }) : ""].filter(Boolean)));
  };
  const look = async () => {
    if (!box.isConnected) return;
    let s;
    try { s = (await api("/api/system")).system; } catch { return setTimeout(look, 4000); }  // la pulsantiera puo' riavviarsi
    if (s && !s.running && s.when * 1000 < asked - 3000 && Date.now() - asked < 20000) return setTimeout(look, 1500);  // non ancora partito
    show(s);
    if (s?.running) setTimeout(look, 2000);
  };
  show(state.system);
  setTimeout(look, 0);
  return box;
}
function powerForm() {
  if (!state.can_power) return "";
  const button = (text, action, question, done) => el("button", { textContent: text, onclick: async () => {
    if (!confirm((dirty ? "Hai modifiche non salvate: andranno perse.\n\n" : "") + question)) return;
    try { await api("/api/power", "POST", { action }); dirty = false; $("#config").hidden = true; toast(done); }
    catch (e) { toast(e.message); }
  } });
  return el("div", {}, el("h3", { textContent: "Riavvia o spegni" }), el("div", { className: "row" },
    button("↻ Riavvia pulsantiera", "restart", "Riavviare solo la pulsantiera? Torna in pochi secondi.", "Riavvio la pulsantiera…"),
    button("↻ Riavvia Raspberry", "reboot", "Riavviare il Raspberry? Torna in uno o due minuti.", "Riavvio il Raspberry…"),
    button("⏻ Spegni Raspberry", "poweroff", "Spegnere il Raspberry? Per riaccenderlo dovrai andare al dispositivo.", "Spengo: aspetta che la spia verde smetta di lampeggiare")));
}
function settingsForm() {
  const s = { ...state.settings, computers: JSON.parse(JSON.stringify(state.settings.computers)) };
  const [list, reload] = computersForm(s);
  return el("div", {},
    el("h3", { textContent: "Impostazioni" }),
    field("Se il programma del profilo è aperto ma non è davanti", select({ ask: "Chiedi prima di passare", switch: "Passa al programma e manda il tasto" }, s.away, (v) => (s.away = v))),
    field("Aspetto della barra", select({ touch: "Touch bar, con volume e luminosità", dock: "Dock con le sole pagine" }, s.bar_style, (v) => (s.bar_style = v))),
    field("Scorciatoia scritta sulle tessere", select({ on: "Visibile", off: "Nascosta" }, s.hints ? "on" : "off", (v) => (s.hints = v === "on"))),
    field("Avviso di nuove versioni (chiede a GitHub una volta al giorno)", select({ on: "Attivo", off: "Spento" }, s.updates ? "on" : "off", (v) => (s.updates = v === "on"))),
    field("Terminale nella configurazione", select({ on: "Attivo", off: "Spento" }, s.terminal ? "on" : "off", (v) => (s.terminal = v === "on"))),
    field("Posizione della barra", select({ bottom: "In basso", top: "In alto" }, s.bar, (v) => (s.bar = v))),
    field("Collegamento con il Mac", select({ auto: "Rete, con Bluetooth di riserva", net: "Solo rete", ble: "Solo Bluetooth" }, s.link, (v) => (s.link = v))),
    devicesForm(),
    el("h3", { textContent: "Computer da comandare" }),
    el("p", { textContent: "Su ogni Mac installa l'app BeCockpit e dalle lo stesso token. A un PC attacca una chiavetta S3, oppure abbina il C3 (uno solo)." }),
    list,
    field("I profili sono scritti per", select({ mac: "Mac", win: "Windows" }, s.platform, (v) => (s.platform = v))),
    c3Row(),
    el("h3", { textContent: "OBS" }),
    field("Indirizzo del PC con OBS (vuoto = OBS non usato)", input(s.obs_host, (v) => (s.obs_host = v))),
    field("Porta OBS", input(s.obs_port, (v) => (s.obs_port = v), { inputMode: "numeric" })),
    field("Miniature delle scene OBS (circa 200 kbit/s)", select({ on: "Attive", off: "Spente" }, s.obs_thumbs ? "on" : "off", (v) => (s.obs_thumbs = v === "on"))),
    field("Password OBS (vuoto = invariata)", input("", (v) => (s.obs_password = v), { type: "password" })),
    el("div", { className: "row" },
      el("button", { textContent: "Salva impostazioni", onclick: () => api("/api/settings", "PUT", s).then(() => { toast("Impostazioni salvate"); return reload(); }).catch((e) => toast(e.message)) }),
      el("button", { textContent: "Prova collegamento", onclick: () => api("/api/test", "POST", {}).then((r) => toast(r.error || "Collegato"), (e) => toast(e.message)) })));
}

let socket = null;
function sendWs(message) { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message)); }
function connect() {
  const ws = socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.onopen = () => { if (knob) sendWs({ knob }); };
  ws.onmessage = (event) => {
    const next = JSON.parse(event.data);
    if (next.thumb) return onThumb(next);
    if (next.state && !next.doc) return onLive(next.live, next.state);
    if (next.level) return onLevel(next.level, next.db);
    if ("tbar" in next && !next.doc) return onTbar(next.tbar);
    if ("volume" in next && !next.doc) return onVolume(next);
    if (next.version !== pageVersion && $("#config").hidden) return location.reload();
    state = next;
    render();
    if (state.error) toast(state.error);
  };
  ws.onclose = () => setTimeout(start, 2000);
}
async function start() {
  if (OFFLINE) return startOffline().catch((e) => toast(String(e.message || e)));
  try {
    const next = await api("/api/state");
    // Prima di tutto: una pagina vecchia potrebbe non capire i dati nuovi.
    if (pageVersion && next.version !== pageVersion && $("#config").hidden) return location.reload();
    state = next; pageVersion ||= state.version; $("#login").hidden = true; render(); connect(); }
  catch (e) { if ($("#login").hidden) { toast("Server non raggiungibile"); setTimeout(start, 2000); } }
}
$("#login").onsubmit = async (event) => {
  event.preventDefault();
  try { await api("/api/login", "POST", { pin: $("#pin").value }); start(); }
  catch (e) { $("#pinerr").textContent = e.message; }
};
start();
