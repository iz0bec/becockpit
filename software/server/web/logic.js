// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Pannelli di Logic (Mackie Control), fatti con gli oggetti di objects.js.
const logicSend = (command) => sendWs({ logic: command });
const note = (n, text, tone) => toggle(text, () => logicSend(`N ${n}`), (s) => s.leds.includes(n), tone);
const cell = (line, i) => (line || "").slice(i * 7, i * 7 + 7).trim();
// Posizione: 10 cifre in gruppi di 3-2-2-3. Luce 113 = ore:minuti:secondi:fotogrammi, altrimenti battute.
function position(s) {
  const d = s.t.replaceAll(".", "").padEnd(10);
  const parts = [d.slice(0, 3), d.slice(3, 5), d.slice(5, 7), d.slice(7, 10)].map((x) => x.trim());
  return parts.some(Boolean) ? parts.join(s.leds.includes(113) ? ":" : ".") : "–";
}

const logicHelp = () => el("div", { className: "help" },
  el("h3", { textContent: "Logic non è ancora collegato" }),
  el("p", { textContent: "Sul Mac servono Logic e l'app BeCockpit aperti. La prima volta, in Logic:" }),
  el("ol", {}, ...["Apri Superfici di controllo → Configurazione superfici di controllo…", "Nuovo → Installa → Mackie Control → Aggiungi",
    "Come porta di uscita e porta di ingresso scegli BeCockpit"].map((t) => el("li", { textContent: t }))));

function logicMixer() {
  const strips = Array.from({ length: 9 }, (_, i) => {
    const master = i === 8;
    const foot = master ? el("div", { className: "foot" }) : el("div", { className: "foot" },
      note(16 + i, "M", "red"), note(8 + i, "S", "yellow"), note(i, "R", "red"), note(24 + i, "Sel", "blue"));
    const f = fader("logic:F" + i, master ? "Master" : "", (p) => Math.round(p * 100) + "%",
      (p) => logicSend(`F ${i} ${Math.round(p * 16383)}`), foot);
    f.touch = (down) => logicSend(`T ${i} ${down ? 1 : 0}`);
    liveParts.push((s) => {
      if (!f.busy) f.set(s.f[i] / 16383);
      if (master) return;
      f.box.querySelector(".name").textContent = cell(s.l1, i) || "–";
      f.box.classList.note("empty", !cell(s.l1, i));  // canale senza traccia
    });
    return f.box;
  });
  const banks = el("div", { className: "banks" }, ...[["‹ 8", 46], ["8 ›", 47]].map(([t, n]) =>
    el("button", { textContent: t, title: "Altre tracce", onclick: () => logicSend(`N ${n}`) })));
  return el("div", { className: "strips logic" }, ...strips, banks);
}
function logicTransport() {
  const time = el("div", { className: "time" });
  liveParts.push((s) => (time.textContent = position(s)));
  const jogBy = (n) => logicSend(`J ${n}`);
  const jog = wheel("logic:J", jogBy, el("div", { className: "jog" }));
  const row = el("div", { className: "jogrow" }, stepper("logic:J", jogBy, -1), jog, stepper("logic:J", jogBy, 1));
  faders["logic:J"] = { box: jog };
  return el("div", { className: "transport" }, time, el("div", { className: "buttons" },
    note(91, "◀◀"), note(93, "■ Stop"), note(94, "▶ Play", "green"), note(92, "▶▶"),
    note(95, "● Registra", "red"), note(86, "Ciclo", "yellow"), note(89, "Metronomo", "blue"), note(53, "Tempo / battute")), row);
}
function logicTrack() {
  const s0 = state.live.logic, empty = (t) => !t || /^-+$/.test(t);
  // Se nella modalita' attuale non c'e' nulla da regolare si parte dal Pan, che c'e' sempre.
  if (!s0.leds.includes(42) && Array.from({ length: 8 }, (_, i) => cell(s0.l2, i)).every(empty)) logicSend("N 42");
  const pots = Array.from({ length: 8 }, (_, i) => {
    const id = "logic:V" + i, command = (n) => logicSend(`V ${i} ${n}`);
    const name = el("div", { className: "name" }), value = el("div", { className: "value" }), mark = el("i");
    const push = el("button", { className: "push", onclick: () => logicSend(`N ${32 + i}`) });
    const box = el("div", { className: "pot" }, name, wheel(id, command, el("div", { className: "dial" }, value, el("div", { className: "arc" }, mark))),
      el("div", { className: "steps" }, stepper(id, command, -1), stepper(id, command, 1)), push);
    faders[id] = { box };
    liveParts.push((s) => {
      const pan = s.leds.includes(42), text = cell(s.l2, i), position = s.r[i] & 15;  // 0 = spento, 1-11 da sinistra a destra
      name.textContent = cell(s.l1, i); value.textContent = text;
      push.textContent = pan ? "Centra" : "Premi";
      box.classList.note("empty", empty(text) && !position);
      mark.style.opacity = position ? 1 : 0; mark.style.left = ((position - 1) / 10) * 100 + "%";
    });
    return box;
  });
  return el("div", { className: "track8" }, el("div", { className: "buttons" }, note(42, "Pan", "blue"), note(41, "Mandate", "blue"),
    note(43, "Plug-in", "blue"), note(44, "EQ", "blue"), note(45, "Strumento", "blue"), note(40, "Traccia", "blue"),
    note(48, "‹ 1"), note(49, "1 ›")), el("div", { className: "pots" }, ...pots));
}
Object.assign(PANELS, { "logic-mixer": logicMixer, "logic-transport": logicTransport, "logic-track": logicTrack });
HELP.logic = logicHelp;
