// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Configuratore dentro l'app per Mac: lavora sui file del Mac e li scambia con il Raspberry quando risponde.
const OFFLINE = location.protocol === "becockpit:";
const mac = (action, more = {}) => webkit.messageHandlers.mac.postMessage({ action, ...more });
// local = profili sul Mac; base = come erano all'ultimo scambio; remote = sul Raspberry adesso (null = non risponde).
const sync = { local: null, base: null, remote: null, icons: {} };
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
  if (status === 200) {
    state = JSON.parse(text);
    const models = await mac("http", { method: "GET", path: "/api/models" });
    if (models.status === 200) state.model_profiles = JSON.parse(models.text);
    await writeJson("stato.json", state); await readIcons(); }
  sync.remote = status === 200 ? state.doc : null;
}
// Le icone personali stanno in un file a parte: id -> { name, data }. Il Raspberry e il Mac se le scambiano.
async function readIcons() {
  if (Object.keys(state.icons || {}).some((id) => !sync.icons[id])) {
    const { status, text } = await mac("http", { method: "GET", path: "/api/icons" });
    if (status === 200) await keepIcons(JSON.parse(text).icons);
  }
}
async function keepIcons(more) {
  Object.assign(sync.icons, more);
  await writeJson("icone.json", sync.icons);
}
async function sendIcons(used) {
  for (const id of used) {
    if (!sync.icons[id] || state.icons?.[id]) continue;
    const { status } = await mac("http", { method: "POST", path: "/api/icons", text: JSON.stringify(sync.icons[id]) });
    if (status !== 200) throw new Error(`Icona "${sync.icons[id].name}" non inviata`);
  }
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
  state = await readJson("stato.json"); sync.icons = (await readJson("icone.json")) || {};
  await readRaspberry();
  if (!state) {
    $("#config").hidden = false;
    return $("#config").replaceChildren(el("h3", { textContent: "La prima volta serve la pulsantiera" }),
      el("p", { textContent: "Accendila e collegala all'app: i suoi profili verranno copiati qui, poi potrai lavorare anche senza." }),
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
    if (doc.icons) await keepIcons(doc.icons);
    await keepLocal(body.restore || body.replace ? asDoc(doc) : addProfiles(sync.local, doc));
    return {};
  }
  if (path.startsWith("/api/export")) {
    const id = new URLSearchParams(path.split("?")[1]).get("profile");
    const doc = id ? { profiles: { [id]: sync.local.profiles[id] } } : sync.local;
    const icons = Object.fromEntries(usedIcons(doc.profiles).filter((i) => sync.icons[i]).map((i) => [i, sync.icons[i]]));
    return structuredClone({ format: "becockpit-profili", version: 1, ...doc, ...(Object.keys(icons).length ? { icons } : {}) });
  }
  if (path === "/api/icons") {
    if (body.remove) {
      if (usedIcons(sync.local.profiles).includes(body.remove)) throw new Error("L'icona è usata da un tasto: cambia prima quello");
      if (state.icons?.[body.remove]) {
        const { status } = await mac("http", { method: "POST", path, text: JSON.stringify(body) });
        if (status !== 200) throw new Error("Per toglierla serve la pulsantiera accesa, e che lì nessun tasto la usi");
        delete state.icons[body.remove];
      }
      delete sync.icons[body.remove];
      await keepIcons({});
      return {};
    }
    const raw = Uint8Array.from(atob(body.data), (c) => c.charCodeAt(0));
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", raw));
    const icon = [...hash.slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
    if (!sync.icons[icon]) await keepIcons({ [icon]: body });
    return { icon };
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
  off: "Pulsantiera non raggiungibile. Puoi lavorare lo stesso: le modifiche restano sul Mac.",
  "off-changed": "Modifiche salvate sul Mac, da inviare quando la pulsantiera risponde.",
  same: "La pulsantiera ha gli stessi profili.", send: "Modifiche salvate sul Mac, da inviare alla pulsantiera.",
  take: "Sulla pulsantiera ci sono profili più recenti.", conflict: "I profili sono cambiati sia sul Mac sia sulla pulsantiera: scegli quali tenere.",
};
function syncForm() {
  const now = syncState(), button = (textContent, onclick, className = "") => el("button", { textContent, className, onclick: async (e) => {
    e.target.disabled = true;
    try { await onclick(); } catch (x) { toast(x.message); }
    renderSync();
  } });
  return el("div", { id: "sync", className: now }, el("span", { textContent: SYNC_TEXT[now] }),
    button("Aggiorna", refreshSync),
    ["send", "conflict", "off-changed"].includes(now) ? button(now === "conflict" ? "Tieni quelli del Mac" : "Invia alla pulsantiera", sendToRaspberry, "yes") : "",
    ["take", "conflict"].includes(now) ? button("Tieni quelli della pulsantiera", takeFromRaspberry) : "");
}
const renderSync = () => $("#sync")?.replaceWith(syncForm());
async function sendToRaspberry() {
  if (dirty) return toast("Prima salva le modifiche");
  await refreshSync();
  const now = syncState();
  if (now === "same") return toast("La pulsantiera ha già questi profili");
  if (!sync.remote) return toast("La pulsantiera non risponde: riprova quando è accesa");
  if (now !== "send" && !confirm("Sulla pulsantiera ci sono modifiche che qui non hai. Sostituirle con i profili del Mac? Lì ne resta una copia.")) return;
  const { active } = sync.remote, doc = { ...sync.local, active: sync.local.profiles[active] ? active : Object.keys(sync.local.profiles)[0] };
  await mac("backup", { text: JSON.stringify(sync.remote) });
  await sendIcons(usedIcons(doc.profiles));
  const { status, text } = await mac("http", { method: "PUT", path: "/api/profiles", text: JSON.stringify(doc) });
  if (status !== 200) { let why = ""; try { why = JSON.parse(text).error; } catch {} throw new Error("Non inviato: " + (why || "la pulsantiera non risponde")); }
  sync.remote = doc;
  await keepLocal(doc); await setBase(doc);
  toast("Inviato alla pulsantiera");
}
async function takeFromRaspberry() {
  if (dirty && !confirm("Le modifiche non salvate si perdono. Continuare?")) return;
  await keepLocal(sync.remote); await setBase(sync.remote);
  showOffline(); toast("Profili presi dalla pulsantiera");
}
