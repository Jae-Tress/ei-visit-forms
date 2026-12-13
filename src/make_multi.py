"""Derive multi.html from app.html: visits wait per child+agency; creating forms spreads all
waiting visits over as many PDFs as needed (10 rows per NJEIS-020 page)."""
import os
here = os.path.dirname(os.path.abspath(__file__))
h = open(os.path.join(here, 'app.html')).read()
def rep(a, b):
    global h
    assert h.count(a) == 1, ('not unique/missing', a[:90])
    h = h.replace(a, b)
def cut(start, end, new):
    global h
    i = h.index(start); j = h.index(end, i)
    h = h[:i] + new + h[j:]

# ---- head ----
rep('<meta name="apple-mobile-web-app-title" content="Visit Forms">', '<meta name="apple-mobile-web-app-title" content="Visit Forms+">')
rep('<title>Visit Forms</title>', '<title>Visit Forms Multi</title>')
h = h.replace('href="icons/', 'href="../icons/')
rep('<p id="subtitle">NJEIS-020 Service Encounter Verification</p>', '<p id="subtitle">NJEIS-020 · up to 10 visits per form</p>')
rep('  .ok{font-size:42px;text-align:center;margin:4px 0}\n', '''  .ok{font-size:42px;text-align:center;margin:4px 0}
  .target{font-size:15px;font-weight:600;color:var(--accent);background:var(--soft);border-radius:10px;padding:10px 12px;margin-top:12px}
  .rownum{flex:none;width:26px;height:26px;border-radius:50%;background:var(--soft);color:var(--accent);font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center}
  .pagehead{font-size:13px;font-weight:700;color:var(--muted);margin:14px 0 2px;text-transform:uppercase;letter-spacing:.03em}
''')

# ---- review / done ----
rep('''    <dl id="revList"></dl>
    <div class="notice">''', '''    <dl id="revList"></dl>
    <div class="target" id="revTarget"></div>
    <div class="notice">''')
rep('<button class="btn" id="makePdf" disabled>Signed. Create form</button>', '<button class="btn" id="makePdf" disabled>Signed. Save visit</button>')
cut('<section id="v-done" class="hide">', '<!-- ============ CHILDREN ============ -->', '''<section id="v-done" class="hide">
  <div class="card">
    <div class="ok">✓</div>
    <h2 style="text-align:center" id="doneName"></h2>
    <p class="small" style="text-align:center" id="doneSub"></p>
    <button class="btn sec" id="doneOpen">See waiting visits</button>
    <button class="btn ghost" id="doneNew">Start another visit</button>
  </div>
</section>

''')

# ---- forms tab, waiting group detail, created set detail ----
cut('<section id="v-forms" class="hide">', '<!-- ============ SETUP ============ -->', '''<section id="v-forms" class="hide">
  <div class="card">
    <h2>Waiting for a form</h2>
    <p class="small">Signed visits not on a PDF yet, per child and agency. When you make the forms, they're spread over as many PDFs as needed, 10 visits each.</p>
    <div class="list" id="groupList"></div>
  </div>
  <div class="card">
    <h2>Forms made</h2>
    <div class="list" id="setList"></div>
    <button class="btn danger hide" id="formsClear">Delete everything in Forms</button>
  </div>
</section>

<section id="v-group" class="hide">
  <div class="card">
    <h2 id="grTitle"></h2>
    <p class="small" id="grSub" style="margin-top:-4px"></p>
    <div id="grRows"></div>
  </div>
  <div class="card">
    <button class="btn sec" id="grPreview" style="margin-top:0">Preview (without your signature)</button>
    <label for="grDate">Date you sign</label>
    <input id="grDate" type="date">
    <p class="small" style="margin:8px 0 0">Adds your signature and this date under “I certify…” on each PDF. The visits then move to Forms made.</p>
    <button class="btn" id="grMake">Sign &amp; make forms</button>
    <button class="btn ghost" id="grBack">Back</button>
  </div>
</section>

<section id="v-set" class="hide">
  <div class="card">
    <h2 id="stTitle"></h2>
    <p class="small" id="stSub" style="margin-top:-4px"></p>
    <div class="list" id="stPdfs"></div>
    <button class="btn" id="stShareAll" disabled>Share / Save all PDFs</button>
  </div>
  <div class="card">
    <button class="btn sec" id="stUndo" style="margin-top:0">Undo: put visits back to waiting</button>
    <button class="btn danger" id="stDelete">Delete these forms and their visits</button>
    <button class="btn ghost" id="stBack">Back</button>
  </div>
</section>

''')

# ---- IndexedDB: visits + sets ----
cut('/* IndexedDB for generated PDFs */', '/* ---------- helpers ---------- */', '''/* IndexedDB: signed visits and the form sets made from them */
let dbp = null;
function db(){
  if (!dbp) dbp = new Promise((res, rej) => {
    const r = indexedDB.open("sev-multi", 1);
    r.onupgradeneeded = () => { r.result.createObjectStore("visits", {keyPath:"id"}); r.result.createObjectStore("sets", {keyPath:"id"}); };
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
  });
  return dbp;
}
const req = q => new Promise((res,rej)=>{ q.onsuccess=()=>res(q.result); q.onerror=()=>rej(q.error); });
async function dbAll(store){ const d = await db(); return (await req(d.transaction(store).objectStore(store).getAll())) || []; }
async function dbGet(store, id){ const d = await db(); return req(d.transaction(store).objectStore(store).get(id)); }
async function dbWrite(fn){ const d = await db(); return new Promise((res,rej)=>{ const t = d.transaction(["visits","sets"],"readwrite"); fn(t.objectStore("visits"), t.objectStore("sets")); t.oncomplete=()=>res(); t.onerror=()=>rej(t.error); }); }

''')

# ---- navigation ----
rep('const VIEWS = ["visit","review","done","children","childedit","forms","setup"];', 'const VIEWS = ["visit","review","done","children","childedit","forms","group","set","setup"];')
rep('forms:"Forms",setup:"Setup"};', 'forms:"Forms",group:"Waiting visits",set:"Forms made",setup:"Setup"};')
rep('done:"Form ready"', 'done:"Visit saved"')
rep('const tab = {review:"visit",done:"visit",childedit:"children"}[v] || v;', 'const tab = {review:"visit",done:"visit",childedit:"children",group:"forms",set:"forms"}[v] || v;')

# ---- review: say where it goes ----
rep('''  const dl = $("revList"); dl.innerHTML = "";
  for (const [k,v] of rows){''', '''  currentVisit.agencyId = ag;
  const waiting = await waitingFor(c.id, ag);
  if (waiting.some(r => r.dateISO===currentVisit.dateISO && r.start===currentVisit.start)
      && !await ask("There's already a waiting visit for "+c.first+" on "+fmtMDY(currentVisit.dateISO)+" at "+fmtTime(currentVisit.start)+". Save another one anyway?", "Save anyway")) return;
  $("revTarget").textContent = "Saved with "+c.first+"'s waiting visits for "+currentVisit.agency+" (visit "+(waiting.length+1)+" waiting).";
  const dl = $("revList"); dl.innerHTML = "";
  for (const [k,v] of rows){''')

# ---- save visit, share/view ----
cut('let lastForm = null;', '/* ---------- children ---------- */', r'''/* ---------- visits & forms ---------- */
const PER_PDF = 10;
const childSnap = c => ({ last:c.last, first:c.first, mi:c.mi||"", dob:c.dob||"", county:c.county||"", childId:c.childId||"" });
const byDate = (a,b) => (a.dateISO+a.start).localeCompare(b.dateISO+b.start);
const chunk = (arr, n) => { const out=[]; for (let i=0;i<arr.length;i+=n) out.push(arr.slice(i,i+n)); return out; };
const pdfCount = n => Math.max(1, Math.ceil(n/PER_PDF));
const plural = (n, w) => n + " " + w + (n===1 ? "" : "s");
async function waitingFor(childId, agencyId){
  return (await dbAll("visits")).filter(v => !v.setId && v.childId===childId && v.agencyId===agencyId).sort(byDate);
}
function monthYearOf(rows){
  const ms = [...new Set(rows.map(r => r.dateISO.slice(0,7)))].sort();
  const f = ym => ym.slice(5)+"/"+ym.slice(0,4);
  return ms.length ? (ms.length===1 ? f(ms[0]) : f(ms[0])+" - "+f(ms[ms.length-1])) : "";
}
function liveChild(childId, snap){ const c = children.find(x => x.id===childId); return c ? childSnap(c) : snap; }
async function buildPage(rows, info){
  const c = info.child;
  const bytes = await buildSevPdfMulti(b64ToBytes(TEMPLATE_B64), {
    agency: info.agency, pLast: settings.pLast, pFirst: settings.pFirst, discipline: settings.discipline,
    monthYear: monthYearOf(rows),
    cLast: c.last, cFirst: c.first, mi: c.mi, dob: fmtMDY(c.dob), county: c.county, childId: c.childId,
    rows: rows.map(r => ({ serviceDate: fmtMDYs(r.dateISO), status: r.status, type: r.type, location: r.location,
      start: fmtTime(r.start), end: fmtTime(r.end), total: r.minutes+" min", verified: r.verified,
      sigPng: r.sig ? dataUrlToBytes(r.sig) : null })),
    practSigPng: info.practSig ? dataUrlToBytes(info.practSig) : null,
    practDate: info.practDate ? fmtMDY(info.practDate) : ""
  });
  return new Blob([bytes], {type:"application/pdf"});
}
function pdfName(c, rows, i, n){
  const a = rows[0].dateISO, b = rows[rows.length-1].dateISO;
  return safeFile(`SEVL ${c.last} ${c.first} ${a}${a!==b?" to "+b:""}${n>1?" ("+(i+1)+" of "+n+")":""}`) + ".pdf";
}

let lastGroup = null;
$("makePdf").addEventListener("click", async () => {
  const btn = $("makePdf"); btn.disabled = true; btn.textContent = "Saving...";
  try{
    const v = currentVisit, c = v.child;
    const rec = { id: uid("v"), childId: c.id, agencyId: v.agencyId, agency: v.agency, child: childSnap(c),
      dateISO: v.dateISO, status: v.status, type: v.type, location: v.location, start: v.start, end: v.end, minutes: v.minutes,
      sig: parentPad.toPng(), verified: !!settings.verified, added: Date.now(), setId: null };
    await dbWrite(vs => vs.put(rec));
    const n = (await waitingFor(c.id, v.agencyId)).length;
    lastGroup = { childId: c.id, agencyId: v.agencyId };
    $("doneName").textContent = childName(c) + ", " + fmtMDY(v.dateISO);
    $("doneSub").textContent = "Visit saved. " + c.first + " has " + plural(n, "visit") + " waiting for " + v.agency + " (" + plural(pdfCount(n), "PDF") + " when you make the forms).";
    parentPad.clear();
    show("done");
  } catch(e){
    tell("Couldn't save the visit: " + e.message);
  } finally { btn.textContent = "Signed. Save visit"; btn.disabled = parentPad.isEmpty(); }
});

async function shareFiles(files){
  if (navigator.canShare && navigator.canShare({files})){
    try { await navigator.share({files, title: files.length===1 ? files[0].name : files.length+" forms"}); return true; }
    catch(e){ if (e.name!=="AbortError") tell("Sharing failed: "+e.message); return false; }
  }
  files.forEach((f, i) => setTimeout(() => {
    const a = document.createElement("a"); a.href = URL.createObjectURL(f); a.download = f.name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href), 60000);
  }, i*400));
  return true;
}
const shareFile = (blob, name, type) => shareFiles([new File([blob], name, {type})]);
let viewing = null, viewUrl = null;
function viewBlob(blob, name){
  viewing = {blob, name}; if (viewUrl) URL.revokeObjectURL(viewUrl);
  viewUrl = URL.createObjectURL(blob);
  $("vwName").textContent = name; $("vwFrame").src = viewUrl;
  $("viewer").classList.remove("hide");
}
$("vwClose").addEventListener("click", () => { $("viewer").classList.add("hide"); $("vwFrame").src = "about:blank"; if (viewUrl){ URL.revokeObjectURL(viewUrl); viewUrl = null; } });
$("vwShare").addEventListener("click", () => viewing && shareFile(viewing.blob, viewing.name, "application/pdf"));
$("doneOpen").addEventListener("click", () => lastGroup && openGroup(lastGroup.childId, lastGroup.agencyId));
$("doneNew").addEventListener("click", () => { $("vChild").value=""; vStart.set(""); $("vDate").value=todayISO(); show("visit"); });

''')

# ---- forms tab logic ----
cut('/* ---------- forms ---------- */', '/* ---------- setup ---------- */', r'''/* ---------- forms ---------- */
async function renderForms(){
  const gBox = $("groupList"), sBox = $("setList"); gBox.innerHTML = ""; sBox.innerHTML = "";
  let visits = [], sets = [];
  try { visits = await dbAll("visits"); sets = await dbAll("sets"); }
  catch(e){ gBox.innerHTML = '<div class="empty">Couldn\'t open saved visits on this phone.</div>'; return; }
  $("formsClear").classList.toggle("hide", !visits.length && !sets.length);
  const groups = new Map();
  for (const v of visits.filter(v => !v.setId)){
    const k = v.childId+"|"+v.agencyId;
    if (!groups.has(k)) groups.set(k, {childId:v.childId, agencyId:v.agencyId, agency:v.agency, child:v.child, rows:[]});
    groups.get(k).rows.push(v);
  }
  const gl = [...groups.values()].sort((a,b) => (a.child.last+a.child.first).localeCompare(b.child.last+b.child.first));
  if (!gl.length) gBox.innerHTML = '<div class="empty">Nothing waiting. Visits show up here once they\'re signed.</div>';
  for (const g of gl){
    g.rows.sort(byDate);
    const c = liveChild(g.childId, g.child);
    const it = document.createElement("div"); it.className="item";
    const d = document.createElement("div"); d.className="grow";
    const b = document.createElement("b"); b.textContent = c.first + " " + c.last;
    const s = document.createElement("span"); s.className="small";
    s.textContent = g.agency + " · " + plural(g.rows.length, "visit") + " (" + fmtMDY(g.rows[0].dateISO) + (g.rows.length>1 ? " – " + fmtMDY(g.rows[g.rows.length-1].dateISO) : "") + ") → " + plural(pdfCount(g.rows.length), "PDF");
    d.append(b, s);
    const o = document.createElement("button"); o.className="pill"; o.textContent="Open"; o.onclick = () => openGroup(g.childId, g.agencyId);
    it.append(d, o); gBox.appendChild(it);
  }
  sets.sort((a,b) => b.created - a.created);
  if (!sets.length) sBox.innerHTML = '<div class="empty">No forms made yet.</div>';
  for (const st of sets){
    const n = st.pages.reduce((t,p)=>t+p.length,0);
    const it = document.createElement("div"); it.className="item";
    const d = document.createElement("div"); d.className="grow";
    const b = document.createElement("b"); b.textContent = st.child.first + " " + st.child.last;
    const s = document.createElement("span"); s.className="small";
    s.textContent = st.agency + " · signed " + fmtMDY(st.practDate) + " · " + plural(st.pages.length, "PDF") + ", " + plural(n, "visit");
    d.append(b, s);
    const o = document.createElement("button"); o.className="pill"; o.textContent="Open"; o.onclick = () => openSet(st.id);
    it.append(d, o); sBox.appendChild(it);
  }
}
$("formsClear").addEventListener("click", async () => {
  if (await ask("Delete EVERYTHING in Forms: all waiting visits and all forms made, with their signatures? Make sure every form has been shared or saved first. This can't be undone.", "Delete everything", true)){
    await dbWrite((vs, ss) => { vs.clear(); ss.clear(); }); renderForms();
  }
});

/* waiting group (one child + agency) */
let group = null;
async function openGroup(childId, agencyId){ group = {childId, agencyId}; show("group"); await renderGroup(); }
async function renderGroup(){
  const rows = await waitingFor(group.childId, group.agencyId);
  if (!rows.length){ show("forms"); return; }
  const c = liveChild(group.childId, rows[0].child);
  group.rows = rows; group.agency = rows[rows.length-1].agency; group.child = c;
  const pages = chunk(rows, PER_PDF);
  $("grTitle").textContent = c.first + " " + c.last;
  $("grSub").textContent = group.agency + " · " + plural(rows.length, "visit") + " waiting → " + plural(pages.length, "PDF");
  $("grMake").textContent = "Sign & make " + plural(pages.length, "form");
  const box = $("grRows"); box.innerHTML = "";
  pages.forEach((p, pi) => {
    if (pages.length > 1){ const hd = document.createElement("div"); hd.className="pagehead"; hd.textContent = "PDF " + (pi+1) + " of " + pages.length; box.appendChild(hd); }
    const list = document.createElement("div"); list.className = "list";
    p.forEach((r, i) => {
      const it = document.createElement("div"); it.className="item";
      const n = document.createElement("div"); n.className="rownum"; n.textContent = i+1;
      const g = document.createElement("div"); g.className="grow";
      const b = document.createElement("b"); b.style.whiteSpace = "normal"; b.textContent = fmtMDYs(r.dateISO) + " · " + fmtTime(r.start) + " – " + fmtTime(r.end);
      const sp = document.createElement("span"); sp.className="small"; sp.textContent = r.type + " · status " + r.status + " · location " + r.location + " · " + r.minutes + " min";
      g.append(b, sp);
      const d = document.createElement("button"); d.className="pill red"; d.textContent="✕"; d.setAttribute("aria-label","Remove visit");
      d.onclick = async () => {
        if (!await ask("Remove the visit on " + fmtMDY(r.dateISO) + " at " + fmtTime(r.start) + "? Its parent signature is deleted too.", "Remove visit", true)) return;
        await dbWrite(vs => vs.delete(r.id)); renderGroup();
      };
      it.append(n, g, d); list.appendChild(it);
    });
    box.appendChild(list);
  });
  if (!$("grDate").value) $("grDate").value = todayISO();
}
$("grBack").addEventListener("click", () => show("forms"));
$("grPreview").addEventListener("click", async () => {
  if (!group || !group.rows) return;
  const pages = chunk(group.rows, PER_PDF);
  const btn = $("grPreview"); btn.disabled = true; const t = btn.textContent; btn.textContent = "Building preview...";
  try {
    // preview the first PDF; the viewer's Share sends that one
    const blob = await buildPage(pages[0], {child: group.child, agency: group.agency});
    viewBlob(blob, "PREVIEW " + pdfName(group.child, pages[0], 0, pages.length));
  } catch(e){ tell("Couldn't build the preview: " + e.message); }
  btn.disabled = false; btn.textContent = t;
});
$("grMake").addEventListener("click", async () => {
  if (!group || !group.rows || !group.rows.length) return;
  if (!settings.sig){ tell("Add your signature in Setup first. It goes on the Practitioner Signature line."); return; }
  const rows = group.rows, pages = chunk(rows, PER_PDF), date = $("grDate").value || todayISO();
  if (!await ask("Sign and make " + plural(pages.length, "form") + " for " + group.child.first + " with " + plural(rows.length, "visit") + ", dated " + fmtMDY(date) + "?", "Sign & make")) return;
  const st = { id: uid("t"), childId: group.childId, agencyId: group.agencyId, agency: group.agency, child: group.child,
    created: Date.now(), practDate: date, practSig: settings.sig, pages: pages.map(p => p.map(r => r.id)) };
  await dbWrite((vs, ss) => { ss.put(st); rows.forEach(r => { r.setId = st.id; vs.put(r); }); });
  await openSet(st.id);
});

/* a set of forms that has been made */
let setId = null, setFiles = [];
async function openSet(id){ setId = id; show("set"); await renderSet(); }
async function renderSet(){
  const st = await dbGet("sets", setId);
  if (!st){ show("forms"); return; }
  const all = await dbAll("visits"), byId = new Map(all.map(v => [v.id, v]));
  const pages = st.pages.map(p => p.map(id => byId.get(id)).filter(Boolean)).filter(p => p.length);
  const n = pages.reduce((t,p)=>t+p.length,0);
  $("stTitle").textContent = st.child.first + " " + st.child.last;
  $("stSub").textContent = st.agency + " · signed " + fmtMDY(st.practDate) + " · " + plural(pages.length, "PDF") + ", " + plural(n, "visit");
  const box = $("stPdfs"); box.innerHTML = "";
  setFiles = []; $("stShareAll").disabled = true; $("stShareAll").textContent = "Preparing PDFs...";
  const info = { child: liveChild(st.childId, st.child), agency: st.agency, practSig: st.practSig, practDate: st.practDate };
  for (let i = 0; i < pages.length; i++){
    const p = pages[i], name = pdfName(info.child, p, i, pages.length);
    const it = document.createElement("div"); it.className="item";
    const nn = document.createElement("div"); nn.className="rownum"; nn.textContent = i+1;
    const g = document.createElement("div"); g.className="grow";
    const b = document.createElement("b"); b.textContent = fmtMDY(p[0].dateISO) + (p.length>1 ? " – " + fmtMDY(p[p.length-1].dateISO) : "");
    const sp = document.createElement("span"); sp.className="small"; sp.textContent = plural(p.length, "visit");
    g.append(b, sp);
    const v = document.createElement("button"); v.className="pill"; v.textContent="View"; v.disabled = true;
    const sh = document.createElement("button"); sh.className="pill"; sh.textContent="Share"; sh.disabled = true;
    it.append(nn, g, v, sh); box.appendChild(it);
    try {
      const blob = await buildPage(p, info);
      if (setId !== st.id) return;
      const file = new File([blob], name, {type:"application/pdf"});
      setFiles.push(file);
      v.disabled = sh.disabled = false;
      v.onclick = () => viewBlob(blob, name);
      sh.onclick = () => shareFiles([file]);
    } catch(e){ tell("Couldn't build PDF " + (i+1) + ": " + e.message); }
  }
  $("stShareAll").disabled = !setFiles.length;
  $("stShareAll").textContent = setFiles.length > 1 ? "Share / Save all " + setFiles.length + " PDFs" : "Share / Save PDF";
}
$("stShareAll").addEventListener("click", () => setFiles.length && shareFiles(setFiles));
$("stBack").addEventListener("click", () => show("forms"));
$("stUndo").addEventListener("click", async () => {
  const st = await dbGet("sets", setId); if (!st) return;
  if (!await ask("Put these visits back with the waiting visits? These forms (and your signature on them) are removed; the visits and parent signatures are kept.", "Put back")) return;
  const ids = new Set(st.pages.flat()), all = await dbAll("visits");
  await dbWrite((vs, ss) => { all.filter(v => ids.has(v.id)).forEach(v => { v.setId = null; vs.put(v); }); ss.delete(st.id); });
  show("forms");
});
$("stDelete").addEventListener("click", async () => {
  const st = await dbGet("sets", setId); if (!st) return;
  if (!await ask("Delete these forms and all their visits and signatures from the phone? Make sure they've been shared or saved first. This can't be undone.", "Delete", true)) return;
  const ids = st.pages.flat();
  await dbWrite((vs, ss) => { ids.forEach(id => vs.delete(id)); ss.delete(st.id); });
  show("forms");
});

''')

rep('<script>/*FILLJS*/</script>', '<script>/*FILLMULTI*/</script>')
open(os.path.join(here, 'multi.html'), 'w').write(h)
print('multi.html written', len(h))
