// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Entrare da un altro dispositivo con un tocco sul display, senza PIN.
let entryShown = "";
function renderEntry() {
  const box = $("#entry"), e = state.entry, id = e ? e.ip + e.code : "";
  if (location.hostname !== "localhost" || id === entryShown) return;
  entryShown = id;
  box.hidden = !e;
  if (!e) return;
  const reply = (yes) => () => api("/api/entry/answer", "POST", { ...e, yes }).catch((x) => toast(x.message));
  const buttons = [el("button", { className: "yes", textContent: "Consenti", onclick: reply(true) }), el("button", { textContent: "Rifiuta", onclick: reply(false) })];
  box.replaceChildren(el("div", { className: "box" },
    el("p", { textContent: "Un dispositivo vuole aprire il configuratore e usare i tasti" }),
    el("p", { className: "code", textContent: e.code }),
    el("p", { className: "hint", textContent: `Consenti solo se vedi lo stesso numero sull'altro schermo (${e.ip})` }),
    el("div", { className: "row" }, ...buttons)));
  // Un tocco gia' in corso su un tasto non deve rispondere per sbaglio.
  buttons.forEach((b) => (b.disabled = true));
  setTimeout(() => buttons.forEach((b) => (b.disabled = false)), 800);
}
document.querySelector("#askentry").onclick = async () => {
  const button = $("#askentry"), note = $("#entrycode");
  button.disabled = true;
  try {
    const { secret, code } = await api("/api/entry", "POST", {});
    note.className = "code"; note.textContent = code;
    $("#pinerr").textContent = "Sul display tocca Consenti, se il numero è lo stesso";
    for (;;) {
      await new Promise((r) => setTimeout(r, 1000));
      if ((await api("/api/entry", "POST", { secret })).ok) break;
    }
    $("#pinerr").textContent = "";
    start();
  } catch (e) { $("#pinerr").textContent = e.message; }
  note.textContent = ""; button.disabled = false;
};
