// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Terminale web: solo i comandi "becockpit" ammessi dal server (terminal.py). Resta scritto finche' la pagina e' aperta.
let terminalText = "", terminalOpen = false;
const terminalPast = [];
// Misure scelte dall'utente, ricordate in questo browser.
function remembered(name, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(name));
    localStorage.setItem(name, JSON.stringify(value));
  } catch { /* memoria del browser non disponibile: si riparte dalla misura normale */ }
  return null;
}
// Trascinamento con dito, penna o mouse: start() da' il punto di partenza, move(dx, dy, partenza) applica, end() salva.
function draggable(handle, start, move, end = () => {}) {
  handle.style.touchAction = "none";
  handle.addEventListener("pointerdown", (e) => {
    if (e.button || e.target.closest("button") || !e.isPrimary) return;
    e.preventDefault();
    const from = start(), x = e.clientX, y = e.clientY;
    handle.setPointerCapture(e.pointerId);
    const go = (m) => move(m.clientX - x, m.clientY - y, from);
    const stop = () => { handle.removeEventListener("pointermove", go); handle.removeEventListener("pointerup", stop); handle.removeEventListener("pointercancel", stop); end(); };
    handle.addEventListener("pointermove", go); handle.addEventListener("pointerup", stop); handle.addEventListener("pointercancel", stop);
  });
}
function terminalForm() {
  if (OFFLINE || (!state.settings.terminal && !state.bash)) return "";
  const pi = state.can_power, local = location.hostname === "localhost";
  const info = "Informazioni e comandi del Cockpit. Non è un terminale Linux: per quello c'è ssh.";
  if (!local && location.protocol !== "https:") return el("details", {}, el("summary", { textContent: "Terminale" }), el("p", { textContent: "Funziona solo dal display o con un indirizzo https." }));
  const out = el("pre", { className: "term", textContent: terminalText }), line = el("input", { type: "text", placeholder: "stato, log, aiuto…", autocapitalize: "off", autocomplete: "off", spellcheck: false });
  const tall = (h) => (out.style.height = Math.max(120, Math.min(2000, h)) + "px"), grip = el("div", { className: "termgrip", title: "Trascina per allungare" });
  if (remembered("termHeight") > 0) tall(remembered("termHeight"));
  draggable(grip, () => out.offsetHeight, (dx, dy, from) => tall(from + dy), () => remembered("termHeight", out.offsetHeight));
  const add = (text) => { terminalText = (terminalText + text).slice(-60000); out.textContent = terminalText; out.scrollTop = out.scrollHeight; };
  let busy = false, at = 0;
  const send = async (command) => {
    command = command.trim().replace(/^becockpit\s*/i, "") || "aiuto";
    if (busy) return toast("Aspetta che il comando finisca");
    busy = true; line.value = "";
    if (terminalPast.at(-1) !== command) terminalPast.push(command);
    at = terminalPast.length;
    add(`> becockpit ${command}\n`);
    out.classList.add("busy");
    try {
      let r = await api("/api/terminal", "POST", { line: command });
      if (r.ask) r = confirm(r.ask) ? await api("/api/terminal", "POST", { line: command, yes: true }) : { text: "  Lasciato com'era." };
      add((r.text || r.error || "") + "\n\n");
    } catch (e) { add(`  ${e.message}\n\n`); }
    busy = false; out.classList.remove("busy");
  };
  line.onkeydown = (e) => {
    if (e.key === "Enter") { e.preventDefault(); send(line.value); }
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      e.preventDefault();
      at = Math.max(0, Math.min(terminalPast.length, at + (e.key === "ArrowUp" ? -1 : 1)));
      line.value = terminalPast[at] || "";
    }
  };
  const quick = pi ? ["stato", "wifi", "bluetooth", "c3", "schermo", "copie", "aggiorna", "log"] : ["stato", "copie", "aggiorna"];
  const box = el("details", { open: terminalOpen }, el("summary", { textContent: "Terminale" }), el("label", { textContent: info }),
    el("div", { className: "row termkeys" }, ...quick.map((c) => el("button", { textContent: c, onclick: () => send(c) })), state.bash ? el("button", { className: "yes", textContent: "Bash completa", onclick: openShell }) : ""),
    out, grip, el("div", { className: "row" }, line, el("button", { textContent: "Invia", onclick: () => send(line.value) }),
      el("button", { textContent: "Pulisci", onclick: () => { terminalText = ""; out.textContent = ""; } })));
  box.ontoggle = () => { terminalOpen = box.open; out.scrollTop = out.scrollHeight; };
  return box;
}
