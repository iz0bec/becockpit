// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Macro: piu' passi con un tocco solo. Qui l'editor; i passi li esegue il server.
const STEPS = { shortcut: "Scorciatoia", text: "Scrivi testo", wait: "Pausa", app: "Apri programma", media: "Multimedia", obs: "OBS" };
const WAITS = { 100: "0,1 secondi", 250: "0,25 secondi", 500: "mezzo secondo", 1000: "1 secondo", 2000: "2 secondi", 5000: "5 secondi", 10000: "10 secondi" };

// Simboli del Mac per il promemoria sulle tessere: cmd+shift+t -> ⇧⌘T
const MAC_SIGNS = { ctrl: "⌃", alt: "⌥", shift: "⇧", cmd: "⌘" }, WIN_SIGNS = { ctrl: "Ctrl", alt: "Alt", shift: "Maiusc", win: "Win", cmd: "Win" };
const KEY_SIGNS = { enter: "↩", esc: "esc", tab: "⇥", space: "spazio", backspace: "⌫", delete: "⌦", up: "↑", down: "↓", left: "←", right: "→",
  home: "↖", end: "↘", pageup: "⇞", pagedown: "⇟", plus: "+" };
function signs(value, mac) {
  const parts = value.toLowerCase().split("+").map((p) => p.trim()).filter(Boolean), names = mac ? MAC_SIGNS : WIN_SIGNS;
  const mods = Object.keys(names).filter((m) => parts.includes(m)).map((m) => names[m]);
  const keys = parts.filter((p) => !(p in names)).map((p) => KEY_SIGNS[p] || p.toUpperCase());
  return mac ? mods.join("") + keys.join(" ") : [...mods, ...keys].join("+");
}
function hintOf(key) {
  if (key.type === "macro") return `macro · ${key.steps.length} ${key.steps.length === 1 ? "passo" : "passi"}`;
  if (key.type !== "shortcut" || !key.hint) return "";
  const s = state.settings;
  return signs(key.hint, (state.computers?.target === "pc" ? s.pc_platform : s.platform) === "mac");
}

function macroForm(key, set, touched) {
  const steps = key.steps ||= [];
  const redraw = () => set({ steps });
  const change = (step, value) => { step.value = value; touched(); };
  const control = (step) => {
    if (step.type === "wait") return select({ ...(WAITS[step.value] ? {} : { [step.value]: step.value + " ms" }), ...WAITS }, step.value, (v) => change(step, v));
    if (step.type === "media") return select({ "": "— scegli —", ...MEDIA }, step.value, (v) => change(step, v));
    if (step.type === "app") return select({ "": "— scegli —", ...state.app_names, ...(step.value ? { [step.value]: appName(step.value) } : {}) }, step.value, (v) => change(step, v));
    if (step.type === "obs") {
      const options = { "": "— scegli —", record: "Avvia/ferma registrazione", pause: "Pausa registrazione", transition: "Manda in onda (modalità Studio)", studio: "Modalità Studio sì/no" };
      for (const s of state.obs.scenes) options["scene:" + s] = "Scena: " + s;
      for (const a of Object.keys(state.obs.muted)) options["mute:" + a] = "Muto: " + a;
      if (step.value) options[step.value] ||= step.value;
      return select(options, step.value, (v) => change(step, v));
    }
    return input(step.value, (v) => change(step, v), { placeholder: step.type === "text" ? "testo da scrivere" : "es. cmd+shift+t", maxLength: 500 });
  };
  const move = (i, by) => () => { const [s] = steps.splice(i, 1); steps.splice(i + by, 0, s); redraw(); };
  const add = (type, value = "") => { if (steps.length >= 30) return toast("Massimo 30 passi"); steps.push({ type, value }); redraw(); };
  const record = el("input", { readOnly: true, placeholder: "tocca qui e premi le combinazioni, una dopo l'altra" });
  record.onkeydown = (e) => capture(e, record, (v) => {
    add("shortcut", v);
    document.querySelector(".macro .record input")?.focus();  // pronto per la successiva
  });
  const recordField = field("Registra (con tastiera)", record);
  recordField.className = "record";
  return el("div", { className: "macro" },
    el("label", { textContent: "Passi, in ordine. Per fermare una macro in corso basta toccare un tasto qualsiasi." }),
    ...steps.map((step, i) => el("div", { className: "row step-row" }, el("b", { textContent: i + 1 }),
      select(STEPS, step.type, (v) => { step.type = v; step.value = v === "wait" ? "500" : ""; redraw(); }), control(step),
      el("button", { textContent: "↑", title: "Sposta su", disabled: !i, onclick: move(i, -1) }),
      el("button", { textContent: "↓", title: "Sposta giù", disabled: i === steps.length - 1, onclick: move(i, 1) }),
      el("button", { textContent: "✕", title: "Togli il passo", onclick: () => { steps.splice(i, 1); redraw(); } }))),
    el("div", { className: "row" }, el("button", { textContent: "➕ Passo", onclick: () => add("shortcut") }),
      el("button", { textContent: "➕ Pausa", onclick: () => add("wait", "500") })),
    recordField);
}
