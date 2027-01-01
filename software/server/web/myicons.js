// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Icone personali in PNG: "png:codice". Qui si riducono e si ripuliscono; il server le conserva.
const ICON_PIXELS = 144;
const iconList = () => OFFLINE ? Object.fromEntries(Object.entries(sync.icons).map(([id, i]) => [id, i.name])) : state.icons || {};
function iconSource(id) {
  if (!/^[0-9a-f]{16}$/.test(id)) return "";
  return !OFFLINE ? `/api/icon/${id}.png` : sync.icons[id] ? "data:image/png;base64," + sync.icons[id].data : "";
}
function usedIcons(profiles) {
  const found = Object.values(profiles).flatMap((p) => [p.icon, p.page_icon, ...[p, ...(p.pages || [])].flatMap((page) => [page.icon, ...Object.values(page.keys).map((k) => k.icon)])]);
  return [...new Set(found.filter((i) => i?.startsWith("png:")).map((i) => i.slice(4)))];
}
// Ridisegnandola si riduce a 144 punti, resta trasparente e perde i dati nascosti del file originale.
async function shrink(file) {
  const url = URL.createObjectURL(file), img = new Image();
  try { img.src = url; await img.decode(); } catch { throw new Error(`${file.name}: immagine non leggibile`); } finally { URL.revokeObjectURL(url); }
  const canvas = el("canvas", { width: ICON_PIXELS, height: ICON_PIXELS }), scale = Math.min(ICON_PIXELS / img.naturalWidth, ICON_PIXELS / img.naturalHeight);
  const w = img.naturalWidth * scale, h = img.naturalHeight * scale, pen = canvas.getContext("2d");
  pen.imageSmoothingQuality = "high";
  pen.drawImage(img, (ICON_PIXELS - w) / 2, (ICON_PIXELS - h) / 2, w, h);
  return canvas.toDataURL("image/png").split(",")[1];
}
function myIcons(key, set) {
  const names = iconList(), chosen = key.icon?.startsWith("png:") ? key.icon.slice(4) : "";
  const file = el("input", { type: "file", accept: "image/png", multiple: true, hidden: true });
  file.onchange = async () => {
    const files = [...file.files];
    file.value = "";
    let last = "";
    try {
      for (const f of files) {
        if (f.type !== "image/png") throw new Error(`${f.name}: serve una PNG`);
        const body = { name: f.name.replace(/\.png$/i, "").slice(0, 30), data: await shrink(f) };
        last = (await api("/api/icons", "POST", body)).icon;
        if (!OFFLINE) (state.icons ||= {})[last] = body.name;
      }
    } catch (e) { toast(e.message); }
    if (last) { set({ icon: "png:" + last }); toast(files.length > 1 ? `${files.length} icone aggiunte al tuo set` : "Icona aggiunta al tuo set"); }
  };
  const remove = async () => {
    try {
      if (usedIcons(edit.profiles).includes(chosen) && !confirm("Togliere l'icona da questo tasto e dal set?")) return;
      const before = key.icon;
      key.icon = "";
      if (usedIcons(edit.profiles).includes(chosen)) { key.icon = before; throw new Error("L'icona è usata da altri tasti"); }
      key.icon = before;
      set({ icon: "" });
      if (usedIcons(OFFLINE ? sync.local.profiles : state.doc.profiles).includes(chosen)) return toast("Tolta dal tasto. Salva, poi potrai toglierla dal set.");
      await api("/api/icons", "POST", { remove: chosen });
      if (!OFFLINE) delete state.icons[chosen];
      renderConfig();
    } catch (e) { toast(e.message); }
  };
  const display = location.hostname === "localhost";  // sul display non ci sono file da scegliere
  return el("div", { className: "myicons" }, el("label", { textContent: display ? "Le tue icone. Si caricano dall'app per Mac o da un browser." : "Le tue icone: PNG, meglio quadrate e con lo sfondo trasparente." }),
    el("div", { className: "icons" }, ...Object.entries(names).map(([id, name]) =>
      el("button", { title: name, className: id === chosen ? "sel" : "", onclick: () => set({ icon: "png:" + id }) }, iconNode("png:" + id)))),
    el("div", { className: "row" }, display ? "" : el("button", { textContent: "➕ Carica PNG", onclick: () => file.click() }),
      chosen ? el("button", { textContent: "🗑 Togli dal set", onclick: remove }) : "", file));
}
