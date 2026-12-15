"""Build the app (multi.html) from the app.html base: visits wait per child+agency; creating forms spreads all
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

# ---- forms tab, agency detail, made-file detail ----
cut('<section id="v-forms" class="hide">', '<!-- ============ SETUP ============ -->', '''<section id="v-forms" class="hide">
  <div class="card">
    <h2>Waiting for a form</h2>
    <p class="small">Signed visits not on a form yet, grouped by agency. Making the forms gives one PDF file per agency: a page for each child, and another page for a child with more than 10 visits.</p>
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
    <button class="btn sec hide" id="grPreviewInv">Preview invoice</button>
    <label for="grDate">Date you sign</label>
    <input id="grDate" type="date">
    <p class="small" style="margin:8px 0 0">Adds your signature and this date under “I certify…” on every page. The visits then move to Forms made.</p>
    <button class="btn" id="grMake">Sign &amp; make forms</button>
    <button class="btn ghost" id="grBack">Back</button>
  </div>
</section>

<section id="v-set" class="hide">
  <div class="card">
    <h2 id="stTitle"></h2>
    <p class="small" id="stSub" style="margin-top:-4px"></p>
    <div class="list" id="stKids"></div>
    <div class="row"><button class="btn sec" id="stView" disabled>View PDF</button><button class="btn sec" id="stDownload" disabled>Download</button></div>
    <button class="btn" id="stShare" disabled>Share / Save PDF</button>
  </div>
  <div class="card hide" id="invCard">
    <h2>Invoice</h2>
    <p class="small" id="invSub" style="margin-top:-4px"></p>
    <div class="notice hide" id="invWarn" style="margin:0 0 6px"></div>
    <div class="row"><button class="btn sec" id="invView" disabled>View invoice</button><button class="btn sec" id="invDownload" disabled>Download</button></div>
    <button class="btn sec" id="invShare" disabled>Share invoice</button>
    <button class="btn" id="stShareBoth" disabled>Share / Save form + invoice</button>
  </div>
  <div class="card">
    <button class="btn sec" id="stUndo" style="margin-top:0">Undo: put visits back to waiting</button>
    <button class="btn danger" id="stDelete">Delete this file and its visits</button>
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
async function dbWrite(fn, quiet){ const d = await db(); return new Promise((res,rej)=>{ const t = d.transaction(["visits","sets"],"readwrite"); fn(t.objectStore("visits"), t.objectStore("sets")); t.oncomplete=()=>{ if (!quiet){ touch(); saveSettings(); renderBackupDot(); } res(); }; t.onerror=()=>rej(t.error); }); }

''')

# ---- navigation ----
rep('const VIEWS = ["visit","review","done","children","childedit","forms","setup"];', 'const VIEWS = ["visit","review","done","children","childedit","forms","group","set","setup"];')
rep('forms:"Forms",setup:"Setup"};', 'forms:"Forms",group:"Waiting visits",set:"Forms made",setup:"Setup"};')
rep('done:"Form ready"', 'done:"Visit saved"')
rep('const tab = {review:"visit",done:"visit",childedit:"children"}[v] || v;', 'const tab = {review:"visit",done:"visit",childedit:"children",group:"forms",set:"forms"}[v] || v;')

# ---- review: say where it goes ----
rep('''  const dl = $("revList"); dl.innerHTML = "";
  for (const [k,v] of rows){''', '''  currentVisit.agencyId = ag;
  const waiting = await waitingAgency(ag);
  if (waiting.some(r => r.childId===c.id && r.dateISO===currentVisit.dateISO && r.start===currentVisit.start)
      && !await ask("There's already a waiting visit for "+c.first+" on "+fmtMDY(currentVisit.dateISO)+" at "+fmtTime(currentVisit.start)+". Save another one anyway?", "Save anyway")) return;
  $("revTarget").textContent = "Saved with the visits waiting for "+currentVisit.agency+" ("+plural(waiting.length+1, "visit")+" waiting).";
  const dl = $("revList"); dl.innerHTML = "";
  for (const [k,v] of rows){''')

# ---- save visit, build/merge PDFs, share/view ----
cut('let lastForm = null;', '/* ---------- children ---------- */', r'''/* ---------- visits & forms ---------- */
const PER_PDF = 10;
const childSnap = c => ({ last:c.last, first:c.first, mi:c.mi||"", dob:c.dob||"", county:c.county||"", childId:c.childId||"" });
const byDate = (a,b) => (a.dateISO+a.start).localeCompare(b.dateISO+b.start);
const chunk = (arr, n) => { const out=[]; for (let i=0;i<arr.length;i+=n) out.push(arr.slice(i,i+n)); return out; };
const pageCount = n => Math.max(1, Math.ceil(n/PER_PDF));
const plural = (n, w) => n + " " + w + (n===1 ? "" : (w==="child" ? "ren" : "s"));
function liveChild(childId, snap){ const c = children.find(x => x.id===childId); return c ? childSnap(c) : snap; }
const kidSort = (a,b) => (a.child.last+" "+a.child.first).localeCompare(b.child.last+" "+b.child.first);
async function waitingAgency(agencyId){
  return (await dbAll("visits")).filter(v => !v.setId && v.agencyId===agencyId).sort(byDate);
}
/* waiting visits of one agency -> [{childId, child, rows}] sorted by child name */
function byChild(rows){
  const m = new Map();
  for (const r of rows){ if (!m.has(r.childId)) m.set(r.childId, {childId:r.childId, child:liveChild(r.childId, r.child), rows:[]}); m.get(r.childId).rows.push(r); }
  const kids = [...m.values()]; kids.forEach(k => k.rows.sort(byDate)); return kids.sort(kidSort);
}
function monthYearOf(rows){
  const ms = [...new Set(rows.map(r => r.dateISO.slice(0,7)))].sort();
  const f = ym => ym.slice(5)+"/"+ym.slice(0,4);
  return ms.length ? (ms.length===1 ? f(ms[0]) : f(ms[0])+" - "+f(ms[ms.length-1])) : "";
}
async function pageBytes(rows, child, agency, practSig, practDate){
  const c = child;
  return buildSevPdfMulti(b64ToBytes(TEMPLATE_B64), {
    agency, pLast: settings.pLast, pFirst: settings.pFirst, discipline: settings.discipline,
    monthYear: monthYearOf(rows),
    cLast: c.last, cFirst: c.first, mi: c.mi, dob: fmtMDY(c.dob), county: c.county, childId: c.childId,
    rows: rows.map(r => ({ serviceDate: fmtMDYs(r.dateISO), status: r.status, type: r.type, location: r.location,
      start: fmtTime(r.start), end: fmtTime(r.end), total: r.minutes+" min",
      sigPng: r.sig ? dataUrlToBytes(r.sig) : null })),
    practSigPng: practSig ? dataUrlToBytes(practSig) : null,
    practDate: practDate ? fmtMDY(practDate) : ""
  });
}
/* kids: [{child, pages:[rows...]}] -> one PDF file, a page per child (more past 10 visits) */
async function agencyPdf(kids, agency, practSig, practDate){
  const { PDFDocument } = PDFLib;
  const out = await PDFDocument.create();
  for (const k of kids) for (const p of k.pages){
    const src = await PDFDocument.load(await pageBytes(p, k.child, agency, practSig, practDate));
    (await out.copyPages(src, src.getPageIndices())).forEach(pg => out.addPage(pg));
  }
  return new Blob([await out.save()], {type:"application/pdf"});
}
/* one child: lead with the child's name; several: lead with the agency */
function agencyFileName(agency, rows, kids){
  const ds = rows.map(r => r.dateISO).sort(), a = ds[0], b = ds[ds.length-1], span = a + (a!==b ? " to "+b : "");
  const who = kids && kids.length === 1 ? kids[0].child.last + " " + kids[0].child.first + " " + agency : agency + " " + (kids ? kids.length : "") + " children";
  return safeFile(`${who} ${span} SEVL`) + ".pdf";
}

let lastAgency = null;
$("makePdf").addEventListener("click", async () => {
  const btn = $("makePdf"); btn.disabled = true; btn.textContent = "Saving...";
  try{
    const v = currentVisit, c = v.child;
    const rec = { id: uid("v"), childId: c.id, agencyId: v.agencyId, agency: v.agency, child: childSnap(c),
      dateISO: v.dateISO, status: v.status, type: v.type, location: v.location, start: v.start, end: v.end, minutes: v.minutes,
      sig: parentPad.toPng(), added: Date.now(), setId: null };
    await dbWrite(vs => vs.put(rec));
    const waiting = await waitingAgency(v.agencyId), kids = byChild(waiting);
    const pages = kids.reduce((t,k)=>t+pageCount(k.rows.length),0);
    lastAgency = v.agencyId;
    $("doneName").textContent = childName(c) + ", " + fmtMDY(v.dateISO);
    $("doneSub").textContent = "Visit saved. " + v.agency + " now has " + plural(waiting.length, "visit") + " waiting for " + plural(kids.length, "child") + " (" + plural(pages, "page") + " when you make the forms).";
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
$("doneOpen").addEventListener("click", () => lastAgency && openGroup(lastAgency));
$("doneNew").addEventListener("click", () => { $("vChild").value=""; vStart.set(""); $("vDate").value=todayISO(); show("visit"); });

''')

# ---- forms tab logic ----
cut('/* ---------- forms ---------- */', '/* ---------- setup ---------- */', r'''/* ---------- invoice (agencies that need one, e.g. Classic) ---------- */
const NOT_BILLED = new Set(["2","3"]);   // practitioner / family missed or cancelled
const money = n => n.toLocaleString("en-US", {style:"currency", currency:"USD"});
const shortDate = iso => (+iso.slice(5,7)) + "/" + (+iso.slice(8,10));
function invoiceAgency(agencyId, agencyName){
  const a = settings.agencies.find(x => x.id === agencyId);
  if (a) return a.invoice ? a : null;
  return /classic/i.test(agencyName || "") ? { invoice: true, rate: 70 } : null;
}
/* kids: [{child, pages:[visits...]}] -> invoice rows, one per child with billable visits */
function invoiceRows(kids, rate){
  const rows = [];
  for (const k of kids){
    const v = k.pages.flat().filter(r => !NOT_BILLED.has(String(r.status))).sort(byDate);
    if (!v.length) continue;
    rows.push({ child: k.child.first + " " + k.child.last, dates: v.map(r => shortDate(r.dateISO)).join(", "), hours: v.length, amount: money(v.length * rate), n: v.length });
  }
  return rows;
}
async function invoiceBlob(kids, agency){
  const rows = invoiceRows(kids, agency.rate), hours = rows.reduce((t,r)=>t+r.n,0);
  const bytes = await buildInvoicePdf({ name: (settings.pFirst + " " + settings.pLast).trim(), addr1: settings.addr1||"", addr2: settings.addr2||"", phone: settings.phone||"",
    rows, totalHours: hours, totalAmount: money(hours * agency.rate) });
  return { blob: new Blob([bytes], {type:"application/pdf"}), rows, hours, total: money(hours * agency.rate) };
}
function invoiceFileName(agencyName, visits){
  const ds = visits.map(r => r.dateISO).sort(), a = ds[0], b = ds[ds.length-1];
  return safeFile(`${agencyName} Invoice ${a}${a!==b?" to "+b:""}`) + ".pdf";
}

/* ---------- forms ---------- */
/* older saved sets (one child each) read as a one-child agency file */
const setKids = st => st.kids || [{ childId: st.childId, child: st.child, pages: st.pages || [] }];
async function renderForms(){
  const gBox = $("groupList"), sBox = $("setList"); gBox.innerHTML = ""; sBox.innerHTML = "";
  let visits = [], sets = [];
  try { visits = await dbAll("visits"); sets = await dbAll("sets"); }
  catch(e){ gBox.innerHTML = '<div class="empty">Couldn\'t open saved visits on this phone.</div>'; return; }
  $("formsClear").classList.toggle("hide", !visits.length && !sets.length);
  const ags = new Map();
  for (const v of visits.filter(v => !v.setId)){
    if (!ags.has(v.agencyId)) ags.set(v.agencyId, {agencyId:v.agencyId, agency:v.agency, rows:[]});
    const g = ags.get(v.agencyId); g.rows.push(v); g.agency = agencyName(v.agencyId) || v.agency;
  }
  const gl = [...ags.values()].sort((a,b) => a.agency.localeCompare(b.agency));
  if (!gl.length) gBox.innerHTML = '<div class="empty">Nothing waiting. Visits show up here once they\'re signed.</div>';
  for (const g of gl){
    g.rows.sort(byDate);
    const kids = byChild(g.rows), pages = kids.reduce((t,k)=>t+pageCount(k.rows.length),0);
    const it = document.createElement("div"); it.className="item";
    const d = document.createElement("div"); d.className="grow";
    const b = document.createElement("b"); b.textContent = g.agency;
    const s = document.createElement("span"); s.className="small";
    s.textContent = plural(kids.length, "child") + " · " + plural(g.rows.length, "visit") + " (" + fmtMDY(g.rows[0].dateISO) + (g.rows.length>1 ? " – " + fmtMDY(g.rows[g.rows.length-1].dateISO) : "") + ") → " + plural(pages, "page");
    d.append(b, s);
    const o = document.createElement("button"); o.className="pill"; o.textContent="Open"; o.onclick = () => openGroup(g.agencyId);
    it.append(d, o); gBox.appendChild(it);
  }
  sets.sort((a,b) => b.created - a.created);
  if (!sets.length) sBox.innerHTML = '<div class="empty">No forms made yet.</div>';
  for (const st of sets){
    const kids = setKids(st), n = kids.reduce((t,k)=>t+k.pages.flat().length,0), pages = kids.reduce((t,k)=>t+k.pages.length,0);
    const it = document.createElement("div"); it.className="item";
    const d = document.createElement("div"); d.className="grow";
    const b = document.createElement("b"); b.textContent = st.agency;
    const s = document.createElement("span"); s.className="small";
    s.textContent = "Signed " + fmtMDY(st.practDate) + " · " + plural(kids.length, "child") + ", " + plural(n, "visit") + ", " + plural(pages, "page");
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

/* waiting visits of one agency */
let group = null;
async function openGroup(agencyId){ group = {agencyId}; show("group"); await renderGroup(); }
async function renderGroup(){
  const rows = await waitingAgency(group.agencyId);
  if (!rows.length){ show("forms"); return; }
  const kids = byChild(rows);
  group.agency = agencyName(group.agencyId) || rows[rows.length-1].agency;
  group.rows = rows; group.kids = kids.map(k => ({ childId: k.childId, child: k.child, pages: chunk(k.rows, PER_PDF) }));
  const pages = group.kids.reduce((t,k)=>t+k.pages.length,0);
  $("grTitle").textContent = group.agency;
  $("grSub").textContent = plural(kids.length, "child") + " · " + plural(rows.length, "visit") + " waiting → one PDF with " + plural(pages, "page");
  $("grMake").textContent = "Sign & make " + group.agency + " forms";
  const box = $("grRows"); box.innerHTML = "";
  for (const k of group.kids){
    k.pages.forEach((p, pi) => {
      const hd = document.createElement("div"); hd.className = "pagehead";
      hd.textContent = k.child.first + " " + k.child.last + (k.pages.length > 1 ? " · page " + (pi+1) + " of " + k.pages.length : "");
      box.appendChild(hd);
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
          if (!await ask("Remove " + k.child.first + "'s visit on " + fmtMDY(r.dateISO) + " at " + fmtTime(r.start) + "? Its parent signature is deleted too.", "Remove visit", true)) return;
          await dbWrite(vs => vs.delete(r.id)); renderGroup();
        };
        it.append(n, g, d); list.appendChild(it);
      });
      box.appendChild(list);
    });
  }
  if (!$("grDate").value) $("grDate").value = todayISO();
  $("grPreviewInv").classList.toggle("hide", !invoiceAgency(group.agencyId, group.agency));
}
$("grBack").addEventListener("click", () => show("forms"));
$("grPreview").addEventListener("click", async () => {
  if (!group || !group.kids) return;
  const btn = $("grPreview"); btn.disabled = true; const t = btn.textContent; btn.textContent = "Building preview...";
  try { viewBlob(await agencyPdf(group.kids, group.agency, null, null), agencyFileName(group.agency, group.rows, group.kids).replace(/ SEVL\.pdf$/, " SEVL PREVIEW.pdf")); }
  catch(e){ tell("Couldn't build the preview: " + e.message); }
  btn.disabled = false; btn.textContent = t;
});
$("grPreviewInv").addEventListener("click", async () => {
  const ag = group && invoiceAgency(group.agencyId, group.agency); if (!ag) return;
  try { const inv = await invoiceBlob(group.kids, ag); viewBlob(inv.blob, invoiceFileName(group.agency, group.rows).replace(/\.pdf$/, " PREVIEW.pdf")); }
  catch(e){ tell("Couldn't build the invoice: " + e.message); }
});
$("grMake").addEventListener("click", async () => {
  if (!group || !group.rows || !group.rows.length) return;
  if (!settings.sig){ tell("Add your signature in Setup first. It goes on the Practitioner Signature line."); return; }
  const rows = group.rows, kids = group.kids, pages = kids.reduce((t,k)=>t+k.pages.length,0), date = $("grDate").value || todayISO();
  if (!await ask("Sign and make the " + group.agency + " forms: " + plural(kids.length, "child") + ", " + plural(rows.length, "visit") + ", " + plural(pages, "page") + ", dated " + fmtMDY(date) + "?", "Sign & make")) return;
  const st = { id: uid("t"), agencyId: group.agencyId, agency: group.agency, created: Date.now(), practDate: date, practSig: settings.sig,
    kids: kids.map(k => ({ childId: k.childId, child: k.child, pages: k.pages.map(p => p.map(r => r.id)) })) };
  await dbWrite((vs, ss) => { ss.put(st); rows.forEach(r => { r.setId = st.id; vs.put(r); }); });
  await openSet(st.id);
});

/* an agency file that has been made */
let setId = null, setBlob = null, setName = "";
async function openSet(id){ setId = id; show("set"); await renderSet(); }
async function renderSet(){
  const st = await dbGet("sets", setId);
  if (!st){ show("forms"); return; }
  const byId = new Map((await dbAll("visits")).map(v => [v.id, v]));
  const kids = setKids(st).map(k => ({ childId: k.childId, child: liveChild(k.childId, k.child),
    pages: k.pages.map(p => p.map(id => byId.get(id)).filter(Boolean)).filter(p => p.length) })).filter(k => k.pages.length);
  const all = kids.flatMap(k => k.pages.flat()), pages = kids.reduce((t,k)=>t+k.pages.length,0);
  $("stTitle").textContent = st.agency;
  $("stSub").textContent = "Signed " + fmtMDY(st.practDate) + " · " + plural(kids.length, "child") + ", " + plural(all.length, "visit") + ", " + plural(pages, "page");
  const box = $("stKids"); box.innerHTML = "";
  let pno = 1;
  for (const k of kids){
    const it = document.createElement("div"); it.className="item";
    const g = document.createElement("div"); g.className="grow";
    const b = document.createElement("b"); b.textContent = k.child.first + " " + k.child.last;
    const sp = document.createElement("span"); sp.className="small";
    const v = k.pages.flat();
    sp.textContent = plural(v.length, "visit") + " (" + fmtMDY(v[0].dateISO) + (v.length>1 ? " – " + fmtMDY(v[v.length-1].dateISO) : "") + ") · " +
      (k.pages.length===1 ? "page " + pno : "pages " + pno + "-" + (pno + k.pages.length - 1));
    pno += k.pages.length;
    g.append(b, sp); it.appendChild(g); box.appendChild(it);
  }
  invBlob = null; $("invCard").classList.add("hide"); $("invSub").textContent = ""; $("invWarn").classList.add("hide");
  ["invView","invDownload","invShare","stShareBoth"].forEach(id => $(id).disabled = true);
  setBlob = null; setName = all.length ? agencyFileName(st.agency, all, kids) : "";
  $("stShare").disabled = $("stView").disabled = $("stDownload").disabled = true; $("stShare").textContent = "Preparing PDF...";
  if (!all.length) { $("stShare").textContent = "Share / Save PDF"; return; }
  try { const blob = await agencyPdf(kids, st.agency, st.practSig, st.practDate); if (setId === st.id) setBlob = blob; }
  catch(e){ tell("Couldn't build the PDF: " + e.message); }
  $("stShare").disabled = $("stView").disabled = $("stDownload").disabled = !setBlob;
  $("stShare").textContent = "Share / Save PDF";
  await renderInvoice(st, kids, all);
}
let invBlob = null, invName = "";
async function renderInvoice(st, kids, all){
  const ag = invoiceAgency(st.agencyId, st.agency);
  invBlob = null; $("invCard").classList.toggle("hide", !ag || !all.length);
  ["invView","invDownload","invShare","stShareBoth"].forEach(id => $(id).disabled = true);
  if (!ag || !all.length) return;
  const missing = [!settings.addr1 && !settings.addr2 ? "address" : "", !settings.phone ? "phone" : ""].filter(Boolean);
  $("invWarn").classList.toggle("hide", !missing.length);
  $("invWarn").textContent = "Your " + missing.join(" and ") + " " + (missing.length > 1 ? "are" : "is") + " blank on the invoice. Add " + (missing.length > 1 ? "them" : "it") + " in Setup.";
  try {
    const inv = await invoiceBlob(kids, ag);
    if (setId !== st.id) return;
    invBlob = inv.blob; invName = invoiceFileName(st.agency, all);
    const skipped = all.length - inv.hours;
    $("invSub").textContent = plural(inv.rows.length, "child") + " · " + plural(inv.hours, "hour") + " at " + money(ag.rate) + "/hr · Total " + inv.total +
      (skipped ? " · " + plural(skipped, "missed/cancelled visit") + " not billed" : "");
    ["invView","invDownload","invShare"].forEach(id => $(id).disabled = false);
    $("stShareBoth").disabled = !setBlob;
  } catch(e){ tell("Couldn't build the invoice: " + e.message); }
}
$("invView").addEventListener("click", () => invBlob && viewBlob(invBlob, invName));
$("invDownload").addEventListener("click", () => invBlob && downloadBlob(invBlob, invName));
$("invShare").addEventListener("click", () => invBlob && shareFile(invBlob, invName, "application/pdf"));
$("stShareBoth").addEventListener("click", () => setBlob && invBlob && shareFiles([new File([setBlob], setName, {type:"application/pdf"}), new File([invBlob], invName, {type:"application/pdf"})]));
$("stView").addEventListener("click", () => setBlob && viewBlob(setBlob, setName));
$("stDownload").addEventListener("click", () => setBlob && downloadBlob(setBlob, setName));
$("stShare").addEventListener("click", () => setBlob && shareFile(setBlob, setName, "application/pdf"));
$("stBack").addEventListener("click", () => show("forms"));
$("stUndo").addEventListener("click", async () => {
  const st = await dbGet("sets", setId); if (!st) return;
  if (!await ask("Put these visits back with the waiting visits? This file (and your signature on it) is removed; the visits and parent signatures are kept.", "Put back")) return;
  const ids = new Set(setKids(st).flatMap(k => k.pages.flat())), all = await dbAll("visits");
  await dbWrite((vs, ss) => { all.filter(v => ids.has(v.id)).forEach(v => { v.setId = null; vs.put(v); }); ss.delete(st.id); });
  show("forms");
});
$("stDelete").addEventListener("click", async () => {
  const st = await dbGet("sets", setId); if (!st) return;
  if (!await ask("Delete this " + st.agency + " file and all its visits and signatures from the phone? Make sure it's been shared or saved first. This can't be undone.", "Delete", true)) return;
  const ids = setKids(st).flatMap(k => k.pages.flat());
  await dbWrite((vs, ss) => { ids.forEach(id => vs.delete(id)); ss.delete(st.id); });
  show("forms");
});

''')


# ---- daily backup: rolling month of data ----
cut('  <div class="card">\n    <h2>Backup</h2>', '  <p class="small" style="text-align:center">Everything stays on this phone.', """  <div class="card">
    <h2>Daily backup</h2>
    <div class="notice hide" id="bkNeeded" style="margin:0 0 6px">There are changes since your last backup.</div>
    <p class="small">One file with your details, agencies and children, every visit still waiting for a form (with its signature), and the forms made in the last month. Each day's file is complete on its own: keep the newest, delete older ones. On iPhone, Download saves to Files › iCloud Drive › Downloads, so the copy survives even if the phone is lost.</p>
    <p class="small" id="bkLast"></p>
    <button class="btn" id="bkExport">Back up today (download)</button>
    <button class="btn sec" id="bkShare">Share backup instead…</button>
    <button class="btn sec" id="bkImportBtn">Restore from a backup file</button>
    <input type="file" id="bkImport" accept="application/json,.json" class="hide">
    <p class="small" id="bkPersist" style="margin-top:12px"></p>
  </div>
""")
rep('<section id="v-visit">\n', """<section id="v-visit">
  <div id="bkBanner" class="card hide" style="background:var(--warn);border-color:var(--warnline)">
    <b>Daily backup</b>
    <p class="small" id="bkBannerText" style="margin:4px 0 0"></p>
    <button class="btn" id="bkBannerBtn" style="margin-top:10px">Back up today</button>
  </div>
""")
cut('function renderBackupInfo(){', '/* ---------- start ---------- */', r"""const BACKUP_DAYS = 31;
const needBackup = () => !!(children.length && settings.changedAt > (settings.backupAt||0));
const backedUpToday = () => !!settings.backupAt && new Date(settings.backupAt).toDateString() === new Date().toDateString();
function renderBackupInfo(){
  $("bkNeeded").classList.toggle("hide", !needBackup());
  $("bkLast").textContent = settings.backupAt ? "Last backup: " + new Date(settings.backupAt).toLocaleString() : "No backup saved yet.";
  try {
    if (navigator.storage && navigator.storage.persisted) navigator.storage.persisted().then(p => {
      $("bkPersist").textContent = p ? "✓ This phone has agreed to keep the app's data permanently."
        : "This phone hasn't agreed to keep the app's data permanently yet. Open the app from its home screen icon; daily backups cover you either way.";
    });
  } catch(e){}
}
function renderBackupBanner(){
  const show = needBackup() && !backedUpToday();
  $("bkBanner").classList.toggle("hide", !show);
  if (show) $("bkBannerText").textContent = settings.backupAt
    ? "Last backup " + new Date(settings.backupAt).toLocaleDateString() + ". There are changes since then."
    : "No backup yet. One tap saves everything from the last month to a file.";
}
async function backupBlob(){
  const { changedAt, backupAt, ...s } = settings;
  const since = Date.now() - BACKUP_DAYS*864e5;
  const sets = (await dbAll("sets")).filter(st => st.created >= since);
  const keep = new Set(sets.map(st => st.id));
  const visits = (await dbAll("visits")).filter(v => !v.setId || keep.has(v.setId));
  const data = { app:"sev-visit-forms", version:3, exported:new Date().toISOString(), days:BACKUP_DAYS, settings:s, children, visits, sets };
  return { blob: new Blob([JSON.stringify(data)], {type:"application/json"}), name: "Visit Forms backup " + todayISO() + ".json",
    counts: plural(visits.filter(v=>!v.setId).length, "waiting visit") + ", " + plural(sets.length, "form") + " made" };
}
function markBackedUp(){ settings.backupAt = Date.now(); saveSettings(); renderBackupInfo(); renderBackupDot(); renderBackupBanner(); }
async function doBackup(viaShare){
  try {
    const b = await backupBlob();
    if (viaShare){ if (await shareFile(b.blob, b.name, "application/json")) markBackedUp(); }
    else { downloadBlob(b.blob, b.name); markBackedUp(); tell("Backup saved: " + b.name + " (" + b.counts + ")."); }
  } catch(e){ tell("Couldn't make the backup: " + e.message); }
}
$("bkExport").addEventListener("click", () => doBackup(false));
$("bkShare").addEventListener("click", () => doBackup(true));
$("bkBannerBtn").addEventListener("click", () => doBackup(false));
$("bkImportBtn").addEventListener("click", () => $("bkImport").click());
$("bkImport").addEventListener("change", async e => {
  const f = e.target.files[0]; e.target.value=""; if(!f) return;
  try{
    const data = JSON.parse(await f.text());
    if (data.app!=="sev-visit-forms" || !Array.isArray(data.children)) throw new Error("This isn't a Visit Forms backup file.");
    const when = data.exported ? new Date(data.exported).toLocaleString() : "an unknown date";
    if (!await ask("Restore from the backup made " + when + "? Anything in it that's missing on this phone is added. Nothing on this phone is deleted or changed.", "Restore")) return;
    // details: take the backup's only if this phone has none yet; agencies and children: add missing ones
    const bs = migrateSettings(data.settings);
    if (!setupReady()) { for (const k of ["pLast","pFirst","discipline","addr1","addr2","phone"]) settings[k] = bs[k]; }
    if (!settings.sig && bs.sig) settings.sig = bs.sig;
    const haveAg = new Set(settings.agencies.map(a => a.id)); let nAg = 0;
    bs.agencies.forEach(a => { if (!haveAg.has(a.id)) { settings.agencies.push(a); nAg++; } });
    const haveCh = new Set(children.map(c => c.id)); let nCh = 0;
    migrateChildren(data.children, settings).forEach(c => { if (!haveCh.has(c.id)) { children.push(c); nCh++; } });
    const haveV = new Set((await dbAll("visits")).map(v => v.id)), haveS = new Set((await dbAll("sets")).map(x => x.id));
    const addV = (data.visits||[]).filter(v => !haveV.has(v.id)), addS = (data.sets||[]).filter(x => !haveS.has(x.id));
    await dbWrite((vs, ss) => { addV.forEach(v => vs.put(v)); addS.forEach(x => ss.put(x)); }, true);
    store.set("sev.children", children); settings.backupAt = Date.now(); saveSettings();
    renderSetup(); renderBackupDot(); renderBackupBanner();
    tell("Restored. Added " + plural(nAg, "agency").replace("agencys","agencies") + ", " + plural(nCh, "child") + ", " + plural(addV.length, "visit") + " and " + plural(addS.length, "form") + ". Nothing was deleted.");
  }catch(err){ tell("Couldn't restore: "+err.message); }
});

""")
# show the banner whenever the visit screen is drawn
rep('function renderVisit(){\n', 'function renderVisit(){\n  renderBackupBanner();\n')

rep('<script>/*FILLJS*/</script>', '<script>/*FILLMULTI*/</script>\n<script>/*INVOICE*/</script>')
open(os.path.join(here, 'multi.html'), 'w').write(h)
print('multi.html written', len(h))
