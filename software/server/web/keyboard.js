// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Tastiera a schermo: solo sul display del Raspberry (localhost), che non ne ha una vera.
const KEYS = {
  abc: ["1234567890'ì", "qwertyuiopè+", "asdfghjklòàù", "⇧zxcvbnm,.-⌫"],
  "?123": ["1234567890=^", "@#€$%&/()[]{}", "!?:;\"'*+-_\\|", "éç°§<>~`£.,⌫"],
};
let field_ = null, sheet = "abc", upper = false;
const typable = (e) => e?.tagName === "INPUT" && !e.readOnly && !e.disabled && ["text", "password"].includes(e.type);
function typeKey(text) {
  const f = field_, from = f.selectionStart, to = f.selectionEnd;
  if (text === "⌫") { if (to) f.setRangeText("", from === to ? from - 1 : from, to, "end"); }
  else if (f.maxLength < 0 || f.value.length - (to - from) + text.length <= f.maxLength) f.setRangeText(text, from, to, "end");
  f.dispatchEvent(new Event("input", { bubbles: true }));
}
function moveCaret(step) {
  const at = Math.max(0, Math.min(field_.value.length, field_.selectionStart + step));
  field_.setSelectionRange(at, at);
}
function drawKeyboard() {
  const key = (label, action, className = "") => {
    const b = el("button", { type: "button", className, textContent: label });
    // Il tocco non deve togliere il campo dalla scrittura.
    b.onpointerdown = (e) => { e.preventDefault(); action(); };
    b.onmousedown = (e) => e.preventDefault();
    return b;
  };
  const rows = KEYS[sheet].map((row) => el("div", {}, ...[...row].map((c) => {
    if (c === "⇧") return key("⇧", () => { upper = !upper; drawKeyboard(); }, upper ? "special lit" : "special");
    if (c === "⌫") return key("⌫", () => typeKey("⌫"), "special");
    const text = upper && sheet === "abc" && /[a-z]/.test(c) ? c.toUpperCase() : c;
    return key(text, () => { typeKey(text); if (upper) { upper = false; drawKeyboard(); } });
  })));
  const other = sheet === "abc" ? "?123" : "abc";
  rows.push(el("div", {}, key(other, () => { sheet = other; upper = false; drawKeyboard(); }, "special"),
    key("‹", () => moveCaret(-1)), key("spazio", () => typeKey(" "), "space"), key("›", () => moveCaret(1)),
    key("Chiudi ⌄", () => field_.blur(), "special")));
  $("#keyboard").replaceChildren(...rows);
}
function showKeyboard(input) {
  field_ = input; sheet = "abc"; upper = false;
  drawKeyboard();
  $("#keyboard").hidden = false;
  document.body.classList.add("typing");
  input.scrollIntoView({ block: "center" });
}
if (location.hostname === "localhost") {
  document.addEventListener("focusin", (e) => { if (typable(e.target)) showKeyboard(e.target); });
  document.addEventListener("focusout", (e) => {
    if (typable(e.relatedTarget)) return;
    // Un attimo dopo: se la pagina si spostasse subito, il tocco sul pulsante "Salva" andrebbe a vuoto.
    setTimeout(() => {
      if (typable(document.activeElement)) return;
      $("#keyboard").hidden = true;
      document.body.classList.remove("typing");
    }, 300);
  });
}

// "Scrivi": manda un testo al computer in uso, nel programma davanti.
function openWrite() {
  const box = $("#write"), { id: target, name } = state.computer;
  const front = state.computers?.target !== "pc" && state.apps.front ? `, in ${appName(state.apps.front)}` : "";
  const text = el("input", { type: "text", maxLength: 300, placeholder: "Testo da scrivere", autocomplete: "off" });
  const buttons = [];
  const send = (enter) => async () => {
    if (!text.value && !enter) return;
    buttons.forEach((b) => (b.disabled = true));
    try {
      const { error } = await api("/api/text", "POST", { text: text.value + (enter ? "\n" : ""), target });
      if (error) toast(error); else { text.value = ""; toast("Scritto"); }
    } catch (e) { toast(e.message); }
    buttons.forEach((b) => (b.disabled = false));
    text.focus();
  };
  buttons.push(el("button", { className: "yes", textContent: "Scrivi", onclick: send(false) }), el("button", { textContent: "Scrivi e Invio ↵", onclick: send(true) }));
  box.replaceChildren(el("label", {}, `Scrive su ${name}${front}, dove si trova il cursore`, text),
    el("div", { className: "row" }, ...buttons, el("button", { textContent: "✕ Chiudi", onclick: () => { box.hidden = true; box.replaceChildren(); } })));
  $("#picker").hidden = true;
  box.hidden = false;
  text.focus();
}
