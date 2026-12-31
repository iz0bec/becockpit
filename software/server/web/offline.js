// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Configuratore dentro l'app per Mac: lavora sui file del Mac e li scambia con il Raspberry quando risponde.
const OFFLINE = location.protocol === "becockpit:";
const mac = (action, more = {}) => webkit.messageHandlers.mac.postMessage({ action, ...more });
// local = profili sul Mac; base = come erano all'ultimo scambio; remote = sul Raspberry adesso (null = non risponde).
const sync = { local: null, base: null, remote: null };
// Confronto senza badare all'ordine; il profilo attivo cambia di continuo e non conta.
function sameDoc(a, b) {
  const sorted = (v) => Array.isArray(v) ? v.map(sorted) : v && typeof v === "object"
    ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v;
  const text = (d) => d && JSON.stringify(sorted({ ...d, active: "" }));
  return text(a) === text(b);
}
const readJson = async (name) => { try { return JSON.parse(await mac("read", { name })); } catch { return null; } };
const writeJson = (name, value) => mac("write", { name, text: JSON.stringify(value) });

function syncState() {
  const { local, base, remote } = sync;
  if (!remote) return sameDoc(local, base) ? "off" : "off-changed";
  if (sameDoc(local, remote)) return "same";
  return sameDoc(remote, base) ? "send" : sameDoc(local, base) ? "take" : "conflict";
}
async function readRaspberry() {
  const { status, text } = await mac("http", { method: "GET", path: "/api/state" });
  if (status === 200) { state = JSON.parse(text); await writeJson("stato.json", state); }
  sync.remote = status === 200 ? state.doc : null;
}
async function keepLocal(doc) {
  if (sync.local && !sameDoc(sync.local, doc)) await mac("backup", { text: JSON.stringify(sync.local) });
  await writeJson("profili.json", doc);
  sync.local = doc;
}
async function setBase(doc) { await writeJson("base.json", doc); sync.base = doc; }

async function startOffline() {
  document.body.classList.add("offline");
  sync.local = await readJson("profili.json"); sync.base = await readJson("base.json");
  state = await readJson("stato.json");
  await readRaspberry();
  if (!state) {
    $("#config").hidden = false;
    return $("#config").replaceChildren(el("h3", { textContent: "La prima volta serve il Raspberry" }),
      el("p", { textContent: "Accendilo e collegalo all'app: i suoi profili verranno copiati qui, poi potrai lavorare anche senza." }),
      el("button", { textContent: "Riprova", onclick: startOffline }));
  }
  if (sync.remote && (!sync.local || syncState() === "take")) await keepLocal(sync.remote);
  if (sync.remote && syncState() === "same") await setBase(sync.remote);
  sync.local ||= state.doc;
  showOffline();
}
function showOffline() {
  state.doc = structuredClone(sync.local);
  state.view = { pages: [{}], page: 0 };
  openConfig();
}
async function refreshSync() {
  await readRaspberry();
  if (syncState() === "same") await setBase(sync.remote);
}
// Al posto delle richieste al server, nella finestra dell'app.
async function offlineApi(path, method, body) {
  if (path === "/api/state") return { ...state, doc: structuredClone(sync.local), view: { pages: [{}], page: 0 } };
  if (path === "/api/profiles") { await keepLocal(structuredClone(body)); state.doc = structuredClone(body); renderSync(); return {}; }
  if (path === "/api/backups" && method === "GET") return { backups: await mac("copies") };
  if (path === "/api/backups") {
    const doc = body.restore ? await readJson(`copie/${body.restore}.json`) : body.file;
    if (!doc?.profiles || !Object.keys(doc.profiles).length || (body.file && doc.format !== "becockpit-profili")) throw new Error("Non è un file di profili BeCockpit");
    await keepLocal(body.restore || body.replace ? asDoc(doc) : addProfiles(sync.local, doc));
    return {};
  }
  if (path.startsWith("/api/export")) {
    const id = new URLSearchParams(path.split("?")[1]).get("profile");
    return structuredClone({ format: "becockpit-profili", version: 1, ...(id ? { profiles: { [id]: sync.local.profiles[id] } } : sync.local) });
  }
  throw new Error("Non disponibile qui");
}
function asDoc({ active, profiles, dock }) {
  return { active: profiles[active] ? active : Object.keys(profiles)[0], profiles, ...(dock ? { dock: dock.filter((id) => profiles[id]) } : {}) };
}
// Come "load_file" in store.py: aggiunge senza toccare i profili esistenti.
function addProfiles(doc, file) {
  const mine = doc.profiles, names = {}, added = {};
  const same = (a, b) => sameDoc({ a }, { a: b });
  for (const [id, p] of Object.entries(file.profiles))
    names[id] = !mine[id] || same(mine[id], p) ? id : "p" + crypto.randomUUID().slice(0, 8);
  for (const [id, source] of Object.entries(structuredClone(file.profiles))) {
    if (mine[names[id]]) continue;
    for (const page of [source, ...(source.pages || [])])
      for (const [slot, k] of Object.entries(page.keys))
        if (k.type === "profile") { if (names[k.value] || mine[k.value]) k.value = names[k.value] || k.value; else delete page.keys[slot]; }
    if (Object.values(mine).some((p) => p.name === source.name)) source.name = source.name.slice(0, 26) + " (2)";
    added[names[id]] = source;
  }
  return { ...doc, profiles: { ...mine, ...added } };
}

const SYNC_TEXT = {
  off: "Raspberry non raggiungibile. Puoi lavorare lo stesso: le modifiche restano sul Mac.",
  "off-changed": "Modifiche salvate sul Mac, da inviare quando il Raspberry risponde.",
  same: "Il Raspberry ha gli stessi profili.", send: "Modifiche salvate sul Mac, da inviare al Raspberry.",
  take: "Sul Raspberry ci sono profili più recenti.", conflict: "I profili sono cambiati sia sul Mac sia sul Raspberry: scegli quali tenere.",
};
function syncForm() {
  const now = syncState(), button = (textContent, onclick, className = "") => el("button", { textContent, className, onclick: async (e) => {
    e.target.disabled = true;
    try { await onclick(); } catch (x) { toast(x.message); }
    renderSync();
  } });
  return el("div", { id: "sync", className: now }, el("span", { textContent: SYNC_TEXT[now] }),
    button("Aggiorna", refreshSync),
    ["send", "conflict", "off-changed"].includes(now) ? button(now === "conflict" ? "Tieni quelli del Mac" : "Invia al Raspberry", sendToRaspberry, "yes") : "",
    ["take", "conflict"].includes(now) ? button("Tieni quelli del Raspberry", takeFromRaspberry) : "");
}
const renderSync = () => $("#sync")?.replaceWith(syncForm());
async function sendToRaspberry() {
  if (dirty) return toast("Prima salva le modifiche");
  await refreshSync();
  const now = syncState();
  if (now === "same") return toast("Il Raspberry ha già questi profili");
  if (!sync.remote) return toast("Il Raspberry non risponde: riprova quando è acceso");
  if (now !== "send" && !confirm("Sul Raspberry ci sono modifiche che qui non hai. Sostituirle con i profili del Mac? Sul Raspberry ne resta una copia.")) return;
  const { active } = sync.remote, doc = { ...sync.local, active: sync.local.profiles[active] ? active : Object.keys(sync.local.profiles)[0] };
  await mac("backup", { text: JSON.stringify(sync.remote) });
  const { status, text } = await mac("http", { method: "PUT", path: "/api/profiles", text: JSON.stringify(doc) });
  if (status !== 200) { let why = ""; try { why = JSON.parse(text).error; } catch {} throw new Error("Non inviato: " + (why || "il Raspberry non risponde")); }
  sync.remote = doc;
  await keepLocal(doc); await setBase(doc);
  toast("Inviato al Raspberry");
}
async function takeFromRaspberry() {
  if (dirty && !confirm("Le modifiche non salvate si perdono. Continuare?")) return;
  await keepLocal(sync.remote); await setBase(sync.remote);
  showOffline(); toast("Profili presi dal Raspberry");
}
