// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Regia di Wirecast: i nomi delle inquadrature arrivano da Wirecast. Rosso = in onda, verde = anteprima.
const wirecastSend = (command) => sendWs({ wirecast: command });
let wirecastLayer = -1, wirecastError = "";

function wirecastShots() {
  const layers = el("div", { className: "top" }), shots = el("div", { className: "shots" }), info = el("p", { className: "info" });
  const light = (text, command, lit, tone) => toggle(text, () => wirecastSend(command), lit && ((s) => lit(s.s)), tone);
  let drawn = "";
  const draw = (s) => {
    const list = s.layers || [];
    if (!list[wirecastLayer]) {  // all'inizio il livello con piu' inquadrature
      wirecastLayer = list.reduce((best, l, i) => (l.shots.length > (list[best]?.shots.length ?? 0) ? i : best), 0);
    }
    const now = JSON.stringify([wirecastLayer, list.map((l) => [l.name, l.shots])]);
    if (now !== drawn) {  // si ridisegna solo se cambiano nomi o livello: un aggiornamento non annulla un tocco
      drawn = now;
      layers.replaceChildren(...list.map((l, i) => el("button", { className: "toggle blue", textContent: l.name || `Livello ${i + 1}`,
        onclick: () => { wirecastLayer = i; draw(state.live.wirecast.s); } })));
      shots.replaceChildren(...(list[wirecastLayer]?.shots || []).map(([id, name]) => {
        const b = el("button", { className: "toggle shot", textContent: name || "(senza nome)", onclick: () => wirecastSend(`shot ${wirecastLayer + 1} ${id}`) });
        b.dataset.id = id;
        return b;
      }));
    }
    const layer = list[wirecastLayer] || {};
    [...layers.children].forEach((b, i) => { b.classList.toggle("lit", i === wirecastLayer); b.classList.toggle("hot", list[i].live > 0 && list[i].vis); });
    [...shots.children].forEach((b) => {
      b.classList.toggle("onair", +b.dataset.id === layer.live);
      b.classList.toggle("ready", +b.dataset.id === layer.pre && layer.pre !== layer.live);
    });
    info.textContent = s.err || (list.length ? "" : "Leggo le inquadrature…");
    info.hidden = !info.textContent;
    if (s.err && s.err !== wirecastError) toast(s.err);
    wirecastError = s.err;
  };
  liveParts.push((s) => draw(s.s));
  const names = { slowest: "Lentissima", slow: "Lenta", normal: "Normale", fast: "Veloce", fastest: "Velocissima" }, order = Object.keys(names);
  const speed = el("button", { className: "toggle", onclick: () => wirecastSend("speed " + order[(order.indexOf(state.live.wirecast.s.speed) + 1) % order.length]) });
  liveParts.push(({ s }) => (speed.textContent = "Dissolvenza: " + (names[s.speed] || "–")));
  return el("div", { className: "regia" }, layers, info, shots,
    el("div", { className: "top" }, light("▶ MANDA IN ONDA", "go", null, "go"), light("Diretta automatica", "auto", (s) => s.auto, "yellow"), speed,
      light("Muto casse", "mute", (s) => s.mute, "yellow")),
    el("div", { className: "top" }, light("● Registra", "rec 1"), light("■ Ferma registr.", "rec 0"), light("Avvia diretta…", "live 1"), light("Ferma diretta…", "live 0")));
}
PANELS["wirecast-shots"] = wirecastShots;
HELP.wirecast = () => el("div", { className: "help" }, el("h3", { textContent: "Wirecast non è aperto" }),
  el("p", { textContent: "Aprilo sul Mac: le inquadrature compaiono qui da sole. La prima volta macOS chiede se BeCockpit può controllare Wirecast: rispondi OK." }));
