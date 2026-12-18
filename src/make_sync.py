"""Add Google Drive sync to the built app: multi.html -> synced.html.
Hooks: storage namespace (beta keeps separate data), change notifications, change labels, PDF jobs,
smaller signatures, sync dot + summary sheet, Setup card, Recent changes screen."""
import os
here = os.path.dirname(os.path.abspath(__file__))
h = open(os.path.join(here, 'multi.html')).read()
def rep(a, b, count=1):
    global h
    n = h.count(a)
    assert n == count, ('expected %d, found %d' % (count, n), a[:90])
    h = h.replace(a, b)

# ---- build-time constants + storage namespace ----
rep('const TEMPLATE_B64 = "__TEMPLATE_B64__";', 'const TEMPLATE_B64 = "__TEMPLATE_B64__";\nconst NS = "__NS__", DRIVE_FOLDER = "__DRIVE_FOLDER__", GOOGLE_CLIENT_ID = "__GOOGLE_CLIENT_ID__";')
rep('store.get("sev.settings")', 'store.get(NS + "sev.settings")')
rep('store.get("sev.children")', 'store.get(NS + "sev.children")')
h = h.replace('store.set("sev.settings"', 'store.set(NS + "sev.settings"').replace('store.set("sev.children"', 'store.set(NS + "sev.children"')
rep('indexedDB.open("sev-multi", 1)', 'indexedDB.open(NS + "sev-multi", 1)')
import re
assert not re.search(r'(?<!NS \+ )"sev(\.settings|\.children|-multi)"', h), 'unprefixed storage name left'

# ---- change notifications ----
rep('set(k, v){ try{ localStorage.setItem(k, JSON.stringify(v)); return true; }',
    'set(k, v){ try{ localStorage.setItem(k, JSON.stringify(v)); if (window.Sync) Sync.changed(false); return true; }')
rep('t.oncomplete=()=>{ if (!quiet){ touch(); saveSettings(); renderBackupDot(); } res(); };',
    't.oncomplete=()=>{ if (!quiet){ touch(); saveSettings(); renderBackupDot(); } if (window.Sync) Sync.changed(true); res(); };')

# ---- labels for the change log, and PDF jobs ----
rep('    await dbWrite(vs => vs.put(rec));',
    '    if (window.Sync) Sync.label("Saved visit: " + childName(c) + ", " + fmtMDY(v.dateISO));\n    await dbWrite(vs => vs.put(rec));')
rep('          await dbWrite(vs => vs.delete(r.id)); renderGroup();',
    '          if (window.Sync) Sync.label("Removed visit: " + k.child.first + " " + k.child.last + ", " + fmtMDY(r.dateISO));\n          await dbWrite(vs => vs.delete(r.id)); renderGroup();')
rep('  await dbWrite((vs, ss) => { ss.put(st); rows.forEach(r => { r.setId = st.id; vs.put(r); }); });',
    '  if (window.Sync) Sync.label("Made " + group.agency + " forms (" + plural(rows.length, "visit") + ")");\n  await dbWrite((vs, ss) => { ss.put(st); rows.forEach(r => { r.setId = st.id; vs.put(r); }); });\n  if (window.Sync) Sync.pdfPut(st.id);')
rep('  await dbWrite((vs, ss) => { all.filter(v => ids.has(v.id)).forEach(v => { v.setId = null; vs.put(v); }); ss.delete(st.id); });',
    '  if (window.Sync) Sync.label("Undid made " + st.agency + " forms (visits back to waiting)");\n  await dbWrite((vs, ss) => { all.filter(v => ids.has(v.id)).forEach(v => { v.setId = null; vs.put(v); }); ss.delete(st.id); });\n  if (window.Sync) Sync.pdfDel(st.id);')
rep('  await dbWrite((vs, ss) => { ids.forEach(id => vs.delete(id)); ss.delete(st.id); });',
    '  if (window.Sync) Sync.label("Deleted made " + st.agency + " forms and their visits");\n  await dbWrite((vs, ss) => { ids.forEach(id => vs.delete(id)); ss.delete(st.id); });\n  if (window.Sync) Sync.pdfDel(st.id);')
rep('    await dbWrite((vs, ss) => { vs.clear(); ss.clear(); }); renderForms();',
    '    const gone = (await dbAll("sets")).map(s => s.id);\n    if (window.Sync) Sync.label("Deleted everything in Forms");\n    await dbWrite((vs, ss) => { vs.clear(); ss.clear(); }); renderForms();\n    if (window.Sync) for (const id of gone) await Sync.pdfDel(id);')

# ---- smaller signatures: at most 120px tall, solid ink (applies to new signatures only) ----
rep('''      const c = document.createElement("canvas"); c.width = x1-x0+1; c.height = y1-y0+1;
      c.getContext("2d").drawImage(canvas, x0,y0,c.width,c.height, 0,0,c.width,c.height);
      return c.toDataURL("image/png");''', '''      const sw = x1-x0+1, sh = y1-y0+1, k = Math.min(1, 120 / sh, 600 / sw);
      const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(sw*k)); c.height = Math.max(1, Math.round(sh*k));
      const cx = c.getContext("2d"); cx.imageSmoothingQuality = "high";
      cx.drawImage(canvas, x0,y0,sw,sh, 0,0,c.width,c.height);
      const img = cx.getImageData(0,0,c.width,c.height), px = img.data;
      for (let i = 0; i < px.length; i += 4){ const on = px[i+3] > 70; px[i]=13; px[i+1]=27; px[i+2]=74; px[i+3] = on ? 255 : 0; }
      cx.putImageData(img, 0, 0);
      return c.toDataURL("image/png");''')

# ---- UI: CSS ----
rep('  .ok{font-size:42px;text-align:center;margin:4px 0}\n', '''  .ok{font-size:42px;text-align:center;margin:4px 0}
  header{position:sticky}
  .syncdot{position:absolute;right:10px;top:calc(env(safe-area-inset-top) + 10px);width:40px;height:40px;border:0;background:none;padding:0}
  .syncdot i{display:block;width:14px;height:14px;border-radius:50%;margin:auto;background:#a7aeb6;box-shadow:0 0 0 3px rgba(0,0,0,.04)}
  .syncdot.ok i{background:#2e9e5b}.syncdot.wait i{background:#2f7fd6;animation:sdpulse 1.4s ease-in-out infinite}
  .syncdot.offline i,.syncdot.auth i{background:#e0a21b}.syncdot.error i{background:#d64541}
  @keyframes sdpulse{50%{opacity:.45}}
  .sstitle{display:flex;align-items:center;gap:10px;margin:0 0 4px;font-size:18px}
  .sstitle i{width:12px;height:12px;border-radius:50%;flex:none}
  .chitem b{white-space:normal!important}
  .rcbar{display:block;width:100%;margin:8px 0 2px;padding:10px 12px;border:0;border-radius:10px;background:#fbefd2;color:#6b4a00;font:inherit;font-weight:600;text-align:left}
  .rcbar i{display:inline-block;width:10px;height:10px;border-radius:50%;background:#e0a21b;margin-right:8px}
''')
# ---- UI: dot, sheet, Drive card, Recent changes screen ----
rep('<header><h1 id="title">New visit</h1>', '<header><button id="syncDot" class="syncdot hide" aria-label="Sync status"><i></i></button><h1 id="title">New visit</h1>')
rep('<p id="subtitle">NJEIS-020 · up to 10 visits per form</p></header>', '<p id="subtitle">NJEIS-020 · up to 10 visits per form</p><button id="rcBar" class="rcbar hide"><i></i>Tap to reconnect Google</button></header>')
rep('<div id="modal" class="modal hide" role="dialog" aria-modal="true">', '''<div id="syncSheet" class="modal hide" role="dialog" aria-modal="true">
  <div class="sheet">
    <h2 class="sstitle"><i id="ssDot"></i><span id="ssTitle"></span></h2>
    <p id="ssText" class="small" style="font-size:15px;margin:6px 0 0"></p>
    <button class="btn" id="ssAction"></button>
    <button class="btn sec" id="ssChanges">Recent changes</button>
    <button class="btn ghost" id="ssClose">Close</button>
  </div>
</div>
<div id="modal" class="modal hide" role="dialog" aria-modal="true">''')
rep('  <div class="card">\n    <h2>Daily backup</h2>', '''  <div class="card hide" id="driveCard">
    <h2>Google Drive</h2>
    <p class="small" id="drvText" style="margin-top:-4px"></p>
    <button class="btn" id="drvConnect">Connect Google Drive</button>
    <button class="btn sec" id="drvRestore">Restore from Google Drive</button>
    <button class="btn sec" id="drvChanges">Recent changes</button>
    <button class="btn danger hide" id="drvDisconnect">Disconnect Google Drive</button>
  </div>
  <div class="card">
    <h2>Daily backup</h2>''')
rep('<section id="v-setup" class="hide">', '''<section id="v-changes" class="hide">
  <div class="card">
    <h2>Recent changes</h2>
    <p class="small" style="margin-top:-4px">Edits and deletions from the last 2 months, newest first. Undo puts those items back the way they were before that change.</p>
    <div class="list" id="chList"></div>
    <button class="btn ghost" id="chBack">Back</button>
  </div>
</section>

<section id="v-setup" class="hide">''')
rep('const VIEWS = ["visit","review","done","children","childedit","forms","group","set","setup"];', 'const VIEWS = ["visit","review","done","children","childedit","forms","group","set","changes","setup"];')
rep('set:"Forms made",setup:"Setup"};', 'set:"Forms made",changes:"Recent changes",setup:"Setup"};')
rep('const tab = {review:"visit",done:"visit",childedit:"children",group:"forms",set:"forms"}[v] || v;', 'const tab = {review:"visit",done:"visit",childedit:"children",group:"forms",set:"forms",changes:"setup"}[v] || v;')
rep('  if (v==="setup") renderSetup();', '  if (v==="setup") renderSetup();\n  if (v==="changes") renderChanges();')
# daily banner and the Setup reminder dot only while Drive isn't connected
rep('function renderBackupDot(){ $("bkDot").classList.toggle("hide", !(children.length && settings.changedAt > (settings.backupAt||0))); }',
    'function renderBackupDot(){ $("bkDot").classList.toggle("hide", !(children.length && settings.changedAt > (settings.backupAt||0)) || !!(window.Sync && Sync.connected())); }')
rep('  const show = needBackup() && !backedUpToday();', '  const show = needBackup() && !backedUpToday() && !(window.Sync && Sync.connected());')

rep('<p class="small" style="text-align:center">Everything stays on this phone. Nothing is uploaded.</p>', '<p class="small" style="text-align:center" id="privacyLine">Everything stays on this phone. Nothing is uploaded.</p>')
# ---- UI: logic ----
rep('/* ---------- start ---------- */', r'''/* ---------- Google Drive sync UI ---------- */
const SYNC_UI = {
  off:     { c: "#a7aeb6", t: "Not syncing",              a: "Connect Google Drive" },
  ok:      { c: "#2e9e5b", t: "All synced",               a: "Sync now" },
  wait:    { c: "#2f7fd6", t: "Waiting to sync",          a: "Sync now" },
  offline: { c: "#e0a21b", t: "Waiting for a connection", a: "Try now" },
  auth:    { c: "#e0a21b", t: "Reconnect Google",         a: "Reconnect" },
  error:   { c: "#d64541", t: "Sync failed",              a: "Try again" }
};
const timeStr = t => t ? new Date(t).toLocaleString([], {month:"numeric", day:"numeric", hour:"numeric", minute:"2-digit"}) : "never";
async function renderSyncDot(){
  if (!window.Sync || !Sync.configured()){ $("syncDot").classList.add("hide"); return; }
  const s = Sync.status();
  $("syncDot").className = "syncdot " + s.status;
  $("rcBar").classList.toggle("hide", s.status !== "auth");
  if (!$("syncSheet").classList.contains("hide")) await renderSyncSheet();
  if (!$("v-setup").classList.contains("hide")) renderDriveCard();
}
async function renderSyncSheet(){
  const s = Sync.status(), ui = SYNC_UI[s.status] || SYNC_UI.off, n = await Sync.pending();
  $("ssDot").style.background = ui.c; $("ssTitle").textContent = ui.t;
  const last = "Last synced: " + timeStr(s.lastSync) + ".";
  const text = {
    off: "Her data is only on this phone. Connect Google Drive to keep a copy of everything, updated as she works.",
    ok: "Everything on this phone is saved to Google Drive. " + last,
    wait: plural(n, "change") + " will upload in a moment. " + last,
    offline: plural(Math.max(n,1), "change") + " will upload when the phone is back online. Nothing is lost meanwhile. " + last,
    auth: "Google needs a quick tap before " + plural(Math.max(n,1), "change") + " can upload. Nothing is lost meanwhile. " + last,
    error: "Something went wrong uploading to Google Drive: " + (s.err || "unknown error") + ". It will keep retrying. " + last
  }[s.status] || "";
  $("ssText").textContent = text;
  $("ssAction").textContent = ui.a;
  $("ssAction").classList.toggle("hide", s.status === "ok" && n === 0 && false);
  $("ssChanges").classList.toggle("hide", s.status === "off");
}
$("syncDot").addEventListener("click", async () => { await renderSyncSheet(); $("syncSheet").classList.remove("hide"); });
$("rcBar").addEventListener("click", () => Sync.reconnect());
$("ssClose").addEventListener("click", () => $("syncSheet").classList.add("hide"));
$("ssChanges").addEventListener("click", () => { $("syncSheet").classList.add("hide"); show("changes"); });
$("ssAction").addEventListener("click", async () => {
  const s = Sync.status().status;
  if (s === "off"){ $("syncSheet").classList.add("hide"); show("setup"); return; }
  if (s === "auth") await Sync.reconnect(); else await Sync.syncNow();
  renderSyncSheet();
});
function renderDriveCard(){
  if (!window.Sync || !Sync.configured()) return;
  $("driveCard").classList.remove("hide");
  const s = Sync.status(), on = Sync.connected();
  $("drvText").textContent = on ? "Connected. Every change is copied to the “" + DRIVE_FOLDER + "” folder in Google Drive, with made PDFs kept for 12 months. Last synced: " + timeStr(s.lastSync) + "."
    : "Keep a copy of everything in her Google Drive, updated automatically as she works. New phone? Restore everything from Drive.";
  $("drvConnect").classList.toggle("hide", on);
  $("privacyLine").textContent = on ? "Everything is saved on this phone, with a copy in her own Google Drive. Nothing goes anywhere else." : "Everything stays on this phone. Nothing is uploaded.";
  $("drvDisconnect").classList.toggle("hide", !on);
  // on a phone with no details yet, offer Drive first
  const sec = $("v-setup");
  if (!setupReady() && sec.firstElementChild !== $("driveCard")) sec.insertBefore($("driveCard"), sec.firstElementChild);
}
$("drvConnect").addEventListener("click", async () => { if (await Sync.connect()) tell("Connected. Everything on this phone is being copied to Google Drive."); renderDriveCard(); renderBackupDot(); renderBackupBanner(); });
$("drvDisconnect").addEventListener("click", async () => {
  if (!await ask("Stop syncing to Google Drive? Nothing is deleted, on the phone or in Drive. You can connect again anytime.", "Disconnect")) return;
  await Sync.disconnect(); renderDriveCard();
});
$("drvChanges").addEventListener("click", () => show("changes"));
$("drvRestore").addEventListener("click", async () => {
  if (!await ask("Restore from Google Drive? Anything in Drive that's missing on this phone is added. Nothing on this phone is deleted or changed.", "Restore")) return;
  try {
    const c = await Sync.restoreFromDrive();
    if (!c){ tell("There's no Visit Forms data in this Google Drive yet."); return; }
    tell("Restored. Added " + plural(c.c, "child") + ", " + plural(c.v, "visit") + " and " + plural(c.t, "made form") + ". Nothing was deleted.");
    renderSetup();
  } catch(e){ tell("Couldn't restore from Google Drive: " + e.message); }
});
async function renderChanges(){
  const box = $("chList"); box.innerHTML = "";
  const list = window.Sync ? await Sync.recentBatches() : [];
  if (!list.length){ box.innerHTML = '<div class="empty">No edits or deletions in the last 2 months.</div>'; return; }
  for (const b of list){
    const it = document.createElement("div"); it.className = "item chitem";
    const g = document.createElement("div"); g.className = "grow";
    const t = document.createElement("b"); t.textContent = b.title;
    const s = document.createElement("span"); s.className = "small"; s.textContent = timeStr(b.t) + (b.items.length > 1 ? " · " + plural(b.items.length, "item") : "");
    g.append(t, s);
    const u = document.createElement("button"); u.className = "pill"; u.textContent = "Undo";
    u.onclick = async () => {
      if (!await ask("Undo this change?\n" + b.title + "\nThose items go back to how they were before it. Later changes to the same items are replaced.", "Undo")) return;
      try { await Sync.revert(b.b); tell("Done. It's back the way it was."); renderChanges(); }
      catch(e){ tell("Couldn't undo: " + e.message); }
    };
    it.append(g, u); box.appendChild(it);
  }
}
$("chBack").addEventListener("click", () => show("setup"));

/* ---------- start ---------- */''')
rep('show(setupReady() ? "visit" : "setup");', '''show(setupReady() ? "visit" : "setup");
if (window.Sync){ Sync.onChange(renderSyncDot); Sync.init().then(() => { renderSyncDot(); renderBackupBanner(); renderBackupDot(); renderDriveCard(); }).catch(e => console.error("sync init", e)); }''')
rep('  renderMySig(); renderBackupInfo();\n}', '  renderMySig(); renderBackupInfo(); renderDriveCard();\n}')
rep('<script>/*FILLMULTI*/</script>', '<script>/*FILLMULTI*/</script>\n<script>/*SYNC*/</script>')

open(os.path.join(here, 'synced.html'), 'w').write(h)
print('synced.html written', len(h))
