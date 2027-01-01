// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Copie di sicurezza dei profili: ripristino, scaricamento e caricamento di un file.
function backupForm() {
  const list = el("select", {}, el("option", { value: "", textContent: "— caricamento —" }));
  api("/api/backups").then(({ backups }) => {
    list.replaceChildren(...(backups.length ? backups : [""]).map((b) => el("option", { value: b, textContent: b ? backupDate(b) : "Ancora nessuna copia" })));
  }, (e) => toast(e.message));
  const file = el("input", { type: "file", accept: ".json,application/json", hidden: true });
  file.onchange = async () => {
    const chosen = file.files[0];
    file.value = "";
    if (!chosen || !discardChanges()) return;
    let data;
    try { data = JSON.parse(await chosen.text()); } catch { return toast("Il file non è leggibile"); }
    const n = Object.keys(data?.profiles || {}).length;
    const replace = n > 1 && confirm(`Il file contiene ${n} profili.\n\nOK = sostituire TUTTI i profili attuali (ne resta una copia)\nAnnulla = scegliere se aggiungerli`);
    if (!replace && !confirm(`Aggiungere ${n === 1 ? "il profilo" : `i ${n} profili`} del file a quelli attuali?`)) return;
    loadProfiles({ file: data, replace });
  };
  return el("div", {},
    el("h3", { textContent: "Copie di sicurezza dei profili" }),
    el("label", { textContent: OFFLINE ? "Copie sul Mac: si creano da sole quando i profili cambiano, qui o sulla pulsantiera (ultime 30)." : "Una copia si crea da sola prima di ogni modifica (ultime 30)." }),
    el("div", { className: "row" }, list,
      el("button", { textContent: "Ripristina", onclick: () => {
        if (!list.value) return toast("Nessuna copia da ripristinare");
        if (discardChanges() && confirm(`Tornare ai profili salvati ${backupDate(list.value)}? Quelli attuali restano in una copia.`)) loadProfiles({ restore: list.value });
      } })),
    el("div", { className: "row" },
      el("button", { textContent: "Scarica tutti", onclick: () => download() }),
      el("button", { textContent: "Scarica questo profilo", onclick: () => download(editProfile) }),
      el("button", { textContent: "Carica un file", onclick: () => file.click() }), file),
    el("label", { textContent: "Il file non contiene PIN, token o password delle impostazioni, ma contiene i testi scritti nei tasti." }));
}
const backupDate = (b) => `${b.slice(6, 8)}/${b.slice(4, 6)}/${b.slice(0, 4)} alle ${b.slice(9, 11)}:${b.slice(11, 13)}:${b.slice(13, 15)}`;
const discardChanges = () => !dirty || confirm("Ci sono modifiche non salvate: continuando si perdono. Continuare?");
async function loadProfiles(body) {
  try {
    await api("/api/backups", "POST", body);
    state = await api("/api/state");
    if (!OFFLINE) render();
    openConfig(); toast("Fatto");
  } catch (e) { toast(e.message); }
}
async function download(profile) {
  if (dirty) return toast("Prima salva le modifiche");
  try {
    const data = await api("/api/export" + (profile ? "?profile=" + encodeURIComponent(profile) : ""));
    const name = profile ? data.profiles[profile].name.replace(/[^\p{L}\p{N}-]+/gu, "-") : "profili";
    if (OFFLINE) { await mac("save", { name: `becockpit-${name}.json`, text: JSON.stringify(data, null, 1) }); return; }
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: "application/json" }));
    el("a", { href: url, download: `becockpit-${name}-${new Date().toISOString().slice(0, 10)}.json` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) { toast(e.message); }
}
