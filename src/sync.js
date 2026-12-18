/* Google Drive sync + change log for Visit Forms.
   Data stays on the phone (localStorage + IndexedDB); this keeps a copy in the user's Drive:
     <folder>/state.json[.gz]       everything the app needs (signatures stored once)
     <folder>/log-YYYY-MM.json[.gz]  change log, one file per month, kept 2 months
     <folder>/PDFs/                   made forms and invoices, kept 12 months
   Uses app globals: settings, children, store, saveSettings, dbAll, dbWrite, migrateSettings,
   migrateChildren, setupReady, agencyPdf, invoiceAgency, invoiceBlob, setKids, liveChild,
   agencyFileName, invoiceFileName, fmtMDY, plural, tell, ask, NS, DRIVE_FOLDER, GOOGLE_CLIENT_ID. */
(() => {
  const TEST = window.__DRIVE_TEST || null;               // test harness: { api, token }
  const API = (TEST && TEST.api) || "https://www.googleapis.com";
  const SCOPE = "https://www.googleapis.com/auth/drive.file";
  const FOLDER_MIME = "application/vnd.google-apps.folder";
  const LOG_DAYS = 62, KEEP_DAYS = 366;
  const QUIET_MS = 15000, MAX_WAIT_MS = 60000, URGENT_MS = 1200;
  const DAY = 864e5;

  /* ---------------- local sync database ---------------- */
  let sdbp = null;
  function sdb(){
    if (!sdbp) sdbp = new Promise((res, rej) => {
      const r = indexedDB.open(NS + "sev-sync", 1);
      r.onupgradeneeded = () => { const d = r.result; d.createObjectStore("kv", {keyPath:"k"}); d.createObjectStore("log", {keyPath:"i"}); d.createObjectStore("pdfq", {keyPath:"i"}); };
      r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
    });
    return sdbp;
  }
  const rq = q => new Promise((res, rej) => { q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
  async function kvGet(k, d){ const x = await rq((await sdb()).transaction("kv").objectStore("kv").get(k)); return x ? x.v : d; }
  async function sTx(stores, fn){ const d = await sdb(); return new Promise((res, rej) => { const t = d.transaction(stores, "readwrite"); const out = fn(...stores.map(s => t.objectStore(s))); t.oncomplete = () => res(out); t.onerror = () => rej(t.error); }); }
  async function sAll(store){ return await rq((await sdb()).transaction(store).objectStore(store).getAll()) || []; }

  /* ---------------- helpers ---------------- */
  const now = () => Date.now();
  const monthOf = t => { const d = new Date(t); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"); };
  function fnv(s){ let h = 0x811c9dc5; for (let i = 0; i < s.length; i++){ h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); } return (h >>> 0).toString(36) + s.length.toString(36); }
  /* signatures (data URLs) are stored once per file in a table and referenced by key */
  function pack(obj){
    const g = {};
    const walk = v => {
      if (typeof v === "string" && v.startsWith("data:image/")) { const k = fnv(v); g[k] = v; return "\u0001" + k; }
      if (Array.isArray(v)) return v.map(walk);
      if (v && typeof v === "object") { const o = {}; for (const k in v) o[k] = walk(v[k]); return o; }
      return v;
    };
    const body = walk(obj); return { g, body };
  }
  function unpack(g, body){
    const walk = v => {
      if (typeof v === "string" && v.charCodeAt(0) === 1) return g[v.slice(1)] || null;
      if (Array.isArray(v)) return v.map(walk);
      if (v && typeof v === "object") { const o = {}; for (const k in v) o[k] = walk(v[k]); return o; }
      return v;
    };
    return walk(body);
  }
  const GZ = typeof CompressionStream === "function" && typeof DecompressionStream === "function";
  async function encode(obj){
    const text = JSON.stringify(obj);
    if (!GZ) return { bytes: new TextEncoder().encode(text), gz: false };
    const buf = await new Response(new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer();
    return { bytes: new Uint8Array(buf), gz: true };
  }
  async function decode(buf){
    const u = new Uint8Array(buf);
    if (u[0] === 0x1f && u[1] === 0x8b) {
      if (!GZ) throw new Error("This phone can't read the compressed Drive file.");
      return JSON.parse(await new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
    }
    return JSON.parse(new TextDecoder().decode(u));
  }

  /* ---------------- current data as keyed records ---------------- */
  const META_FIELDS = ["changedAt", "backupAt"];
  function cleanSettings(){ const s = Object.assign({}, settings); META_FIELDS.forEach(f => delete s[f]); return s; }
  async function snapshot(){
    const m = new Map();
    m.set("s:settings", cleanSettings());
    children.forEach(c => m.set("c:" + c.id, c));
    (await dbAll("visits")).forEach(v => m.set("v:" + v.id, v));
    (await dbAll("sets")).forEach(t => m.set("t:" + t.id, t));
    return m;
  }
  function describe(key, rec){
    const kind = key[0];
    if (!rec) return key;
    if (kind === "s") return "Setup details";
    if (kind === "c") return "child " + rec.first + " " + rec.last;
    if (kind === "v") return "visit " + (rec.child ? rec.child.first + " " + rec.child.last : "") + " " + (rec.dateISO ? fmtMDY(rec.dateISO) : "");
    if (kind === "t") return "made forms " + rec.agency + (rec.practDate ? " (signed " + fmtMDY(rec.practDate) + ")" : "");
    return key;
  }

  /* ---------------- state ---------------- */
  let meta = null;            // persisted: known, tomb, ids, versions, lastSync, connected, email, lastRetention
  let applying = false;       // true while writing remote/merged data locally (not logged)
  let nextLabel = null;       // label for the next change batch
  let seq = 0;                // bumps on every local change
  let busy = false, again = false;
  let timer = 0, firstPendingAt = 0;
  let status = "off", statusMsg = "", lastErr = "";
  let token = null, tokenExp = 0, tokenClient = null, gisReady = null;
  const listeners = [];

  async function saveMeta(){ await sTx(["kv"], kv => kv.put({ k:"meta", v: meta })); }
  function emit(){ listeners.forEach(f => { try { f(); } catch(e){} }); }
  function setStatus(s, msg){ status = s; statusMsg = msg || ""; if (s === "auth" && !TEST) loadGis().catch(() => {}); emit(); }  /* preload sign-in so the tap opens it at once */
  const isConfigured = () => !!(TEST || (GOOGLE_CLIENT_ID && !/^__/.test(GOOGLE_CLIENT_ID)));
  const connected = () => !!(meta && meta.connected);
  const pendingCount = async () => meta && meta.dirty ? Math.max(1, (await sAll("log")).filter(e => !e.up).length + (await sAll("pdfq")).length) : (await sAll("pdfq")).length;

  /* ---------------- change tracking ---------------- */
  let trackChain = Promise.resolve();
  function track(urgentHint){ const p = trackChain.then(() => trackNow(urgentHint)).catch(e => console.error('sync track', e)); trackChain = p; return p; }
  async function trackNow(urgentHint){
    if (applying || !meta) return;
    const cur = await snapshot();
    const t = now(), b = "b" + t.toString(36) + Math.random().toString(36).slice(2, 5);
    const entries = [];
    const known = meta.known, tomb = meta.tomb;
    for (const [key, rec] of cur){
      const j = JSON.stringify(rec);
      const k = known[key];
      if (!k){ known[key] = { j, u: t }; delete tomb[key]; entries.push({ o:"a", key, n: describe(key, rec) }); }
      else if (k.j !== j){ entries.push({ o:"e", key, p: JSON.parse(k.j), n: describe(key, rec) }); known[key] = { j, u: t }; }
    }
    for (const key of Object.keys(known)){
      if (!cur.has(key)){ const p = JSON.parse(known[key].j); entries.push({ o:"d", key, p, n: describe(key, p) }); tomb[key] = t; delete known[key]; }
    }
    const label = nextLabel; nextLabel = null;
    if (!entries.length) return;
    const urgent = urgentHint || entries.some(e => e.o === "d" || e.key[0] === "v" || e.key[0] === "t");
    const rows = entries.map((e, n) => Object.assign({ i: b + "." + n, b, t, l: label || "", up: 0 }, e));
    meta.dirty = true; seq++;
    await sTx(["kv", "log"], (kv, log) => { kv.put({ k:"meta", v: meta }); rows.forEach(r => log.put(r)); });
    schedule(urgent);
    emit();
  }

  /* ---------------- scheduling ---------------- */
  function schedule(urgent){
    if (!connected()) { emit(); return; }
    if (!firstPendingAt) firstPendingAt = now();
    clearTimeout(timer);
    const wait = urgent ? URGENT_MS : Math.max(0, Math.min(QUIET_MS, firstPendingAt + MAX_WAIT_MS - now()));
    timer = setTimeout(() => flush(), wait);
    if (status !== "offline" && status !== "auth" && status !== "error") setStatus("wait");   // a problem stays visible until a sync succeeds
  }
  async function flush(){
    clearTimeout(timer); timer = 0;
    if (!connected()) return;
    if (busy){ again = true; return; }
    busy = true;
    try { await syncOnce(); }
    finally {
      busy = false;
      if (again){ again = false; setTimeout(flush, 300); }
    }
  }

  /* ---------------- Google sign-in ---------------- */
  function loadGis(){
    if (gisReady) return gisReady;
    gisReady = new Promise((res, rej) => {
      if (window.google && google.accounts && google.accounts.oauth2) return res();
      const s = document.createElement("script"); s.src = "https://accounts.google.com/gsi/client"; s.async = true;
      s.onload = () => res(); s.onerror = () => { gisReady = null; rej(new Error("Couldn't load Google sign-in.")); };
      document.head.appendChild(s);
    });
    return gisReady;
  }
  function saveToken(t, secs){ token = t; tokenExp = now() + (secs - 120) * 1000; try { sessionStorage.setItem(NS + "sev.gt", JSON.stringify({ t, e: tokenExp })); } catch(e){} }
  function loadToken(){ try { const x = JSON.parse(sessionStorage.getItem(NS + "sev.gt") || "null"); if (x && x.e > now()){ token = x.t; tokenExp = x.e; } } catch(e){} }
  const tokenValid = () => !!token && tokenExp > now();
  /* interactive sign-in: must run from a tap */
  async function signIn(){
    if (TEST){ saveToken(TEST.token, 3600); return true; }
    await loadGis();
    return new Promise(res => {
      tokenClient = google.accounts.oauth2.initTokenClient({
        client_id: GOOGLE_CLIENT_ID, scope: SCOPE, prompt: meta && meta.email ? "" : "consent",
        login_hint: (meta && meta.email) || undefined,
        callback: async r => {
          if (!(r && r.access_token)) return res(false);
          saveToken(r.access_token, +r.expires_in || 3600);
          /* remember the account, so later reconnects skip the consent screen */
          try {
            const a = await api("GET", "/drive/v3/about", { query: { fields: "user(emailAddress)" } });
            const em = a && a.user && a.user.emailAddress;
            if (em && meta && meta.email !== em){ meta.email = em; await saveMeta(); }
          } catch(e){}
          res(true);
        },
        error_callback: () => res(false)
      });
      tokenClient.requestAccessToken();
    });
  }

  /* ---------------- Drive REST ---------------- */
  class AuthError extends Error {}
  class NetError extends Error {}
  async function api(method, path, { query, body, headers, raw } = {}){
    if (!tokenValid()) throw new AuthError("Google sign-in needed");
    const url = API + path + (query ? "?" + new URLSearchParams(query) : "");
    let r;
    try { r = await fetch(url, { method, body, headers: Object.assign({ Authorization: "Bearer " + token }, headers || {}) }); }
    catch(e){ throw new NetError("No connection"); }
    if (r.status === 401 || r.status === 403 && /auth/i.test(await r.clone().text())){ token = null; throw new AuthError("Google sign-in expired"); }
    if (r.status === 404) return null;
    if (!r.ok){ const t = await r.text(); throw new Error("Drive error " + r.status + (t ? ": " + t.slice(0, 140) : "")); }
    if (raw) return r;
    const ct = r.headers.get("content-type") || "";
    return ct.includes("json") ? r.json() : r.text();
  }
  const q = s => s.replace(/\\/g, "\\\\").replace(/'/g, "\\'");
  async function list(qs, fields){
    const out = await api("GET", "/drive/v3/files", { query: { q: qs, fields: "files(" + (fields || "id,name,version,createdTime,appProperties") + ")", pageSize: "1000", spaces: "drive" } });
    return (out && out.files) || [];
  }
  async function makeFolder(name, parent){
    const body = JSON.stringify(Object.assign({ name, mimeType: FOLDER_MIME }, parent ? { parents: [parent] } : {}));
    return (await api("POST", "/drive/v3/files", { query: { fields: "id" }, body, headers: { "Content-Type": "application/json" } })).id;
  }
  async function upload(metadata, bytes, mime){
    const bnd = "vf" + Math.random().toString(36).slice(2);
    const head = "--" + bnd + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n" + JSON.stringify(metadata) + "\r\n--" + bnd + "\r\nContent-Type: " + mime + "\r\n\r\n";
    const body = new Blob([head, bytes, "\r\n--" + bnd + "--"]);
    return api("POST", "/upload/drive/v3/files", { query: { uploadType: "multipart", fields: "id,version" }, body, headers: { "Content-Type": "multipart/related; boundary=" + bnd } });
  }
  const update = (id, bytes, mime) => api("PATCH", "/upload/drive/v3/files/" + id, { query: { uploadType: "media", fields: "id,version" }, body: new Blob([bytes]), headers: { "Content-Type": mime } });
  const fileMeta = id => api("GET", "/drive/v3/files/" + id, { query: { fields: "id,version,trashed" } });
  async function download(id){ const r = await api("GET", "/drive/v3/files/" + id, { query: { alt: "media" }, raw: true }); return r ? r.arrayBuffer() : null; }
  const remove = id => api("DELETE", "/drive/v3/files/" + id);

  async function ensureFolders(){
    if (meta.folderId){ const m = await fileMeta(meta.folderId); if (!m || m.trashed) { meta.folderId = null; meta.pdfId = null; meta.stateId = null; meta.logs = {}; } }
    if (!meta.folderId){
      const f = await list("name = '" + q(DRIVE_FOLDER) + "' and mimeType = '" + FOLDER_MIME + "' and trashed = false", "id,name");
      meta.folderId = f.length ? f[0].id : await makeFolder(DRIVE_FOLDER);
    }
    if (!meta.pdfId){
      const f = await list("name = 'PDFs' and mimeType = '" + FOLDER_MIME + "' and '" + meta.folderId + "' in parents and trashed = false", "id");
      meta.pdfId = f.length ? f[0].id : await makeFolder("PDFs", meta.folderId);
    }
    if (!meta.stateId){
      const f = await list("name contains 'state.json' and '" + meta.folderId + "' in parents and trashed = false", "id,name,version");
      if (f.length){ meta.stateId = f[0].id; meta.stateVer = null; }
    }
  }

  /* ---------------- state file ---------------- */
  async function buildState(){
    const cur = await snapshot();
    const recs = {}; for (const [k, v] of cur) recs[k] = v;
    const u = {}; for (const k in meta.known) u[k] = meta.known[k].u;
    const { g, body } = pack(recs);
    return { app: "sev-visit-forms", sync: 1, at: now(), g, r: body, u, d: meta.tomb };
  }
  async function readRemoteState(){
    if (!meta.stateId) return null;
    const buf = await download(meta.stateId); if (!buf) return null;
    const s = await decode(buf);
    return { recs: unpack(s.g || {}, s.r || {}), u: s.u || {}, d: s.d || {} };
  }

  /* write records into the app's own storage, without logging them as local changes */
  async function applyRecords(puts, dels){
    applying = true;
    try {
      const visitsPut = [], setsPut = [], visitsDel = [], setsDel = [];
      let ch = false, st = false;
      for (const [key, rec] of puts){
        const kind = key[0], id = key.slice(2);
        if (kind === "s"){ Object.assign(settings, migrateSettings(Object.assign({}, rec))); st = true; }
        else if (kind === "c"){ const i = children.findIndex(c => c.id === id); if (i >= 0) children[i] = rec; else children.push(rec); ch = true; }
        else if (kind === "v") visitsPut.push(rec);
        else if (kind === "t") setsPut.push(rec);
      }
      for (const key of dels){
        const kind = key[0], id = key.slice(2);
        if (kind === "c"){ const i = children.findIndex(c => c.id === id); if (i >= 0){ children.splice(i, 1); ch = true; } }
        else if (kind === "v") visitsDel.push(id);
        else if (kind === "t") setsDel.push(id);
      }
      if (ch) store.set(NS + "sev.children", children);
      if (st) saveSettings();
      if (visitsPut.length || setsPut.length || visitsDel.length || setsDel.length)
        await dbWrite((vs, ss) => { visitsPut.forEach(v => vs.put(v)); setsPut.forEach(t => ss.put(t)); visitsDel.forEach(id => vs.delete(id)); setsDel.forEach(id => ss.delete(id)); }, true);
    } finally { applying = false; }
  }

  /* basic merge: newer record wins; a deletion wins over an older record */
  async function mergeRemote(remote){
    const puts = [], dels = [];
    for (const key in remote.recs){
      const ru = remote.u[key] || 0, lk = meta.known[key], lt = meta.tomb[key] || 0;
      if ((!lk && !(lt && lt >= ru)) || (lk && ru > lk.u)){ puts.push([key, remote.recs[key]]); meta.known[key] = { j: JSON.stringify(remote.recs[key]), u: ru }; delete meta.tomb[key]; }
    }
    for (const key in remote.d){
      const dt = remote.d[key], lk = meta.known[key];
      if (lk && dt > lk.u){ dels.push(key); delete meta.known[key]; meta.tomb[key] = dt; }
    }
    if (puts.length || dels.length) await applyRecords(puts, dels);
    return puts.length + dels.length;
  }

  /* ---------------- logs ---------------- */
  async function pushLogs(){
    const cut = now() - LOG_DAYS * DAY;
    const all = await sAll("log");
    const old = all.filter(e => e.t < cut);
    if (old.length) await sTx(["log"], log => old.forEach(e => log.delete(e.i)));
    const live = all.filter(e => e.t >= cut);
    const months = [...new Set(live.filter(e => !e.up).map(e => monthOf(e.t)))];
    meta.logs = meta.logs || {};
    for (const m of months){
      const name = "log-" + m + ".json" + (GZ ? ".gz" : "");
      let entry = meta.logs[m];
      if (!entry){
        const f = await list("name contains 'log-" + m + "' and '" + meta.folderId + "' in parents and trashed = false", "id,name,version");
        if (f.length) entry = meta.logs[m] = { id: f[0].id, v: null };
      }
      // fold in entries written by another device
      if (entry){
        const fm = await fileMeta(entry.id);
        if (!fm || fm.trashed) entry = meta.logs[m] = null;
        else if (entry.v !== null && String(fm.version) !== String(entry.v) || entry.v === null){
          const buf = await download(entry.id);
          if (buf){ const s = await decode(buf); const theirs = unpack(s.g || {}, s.e || []); const mine = new Set(live.map(e => e.i));
            const add = theirs.filter(e => !mine.has(e.i)).map(e => Object.assign(e, { up: 1 }));
            if (add.length){ await sTx(["log"], log => add.forEach(e => log.put(e))); live.push(...add); } }
        }
      }
      const rows = live.filter(e => monthOf(e.t) === m).sort((a, b) => a.t - b.t).map(e => { const c = Object.assign({}, e); delete c.up; return c; });
      const { g, body } = pack(rows);
      const { bytes } = await encode({ app: "sev-visit-forms", log: 1, month: m, g, e: body });
      const mime = GZ ? "application/gzip" : "application/json";
      const res = entry ? await update(entry.id, bytes, mime) : await upload({ name, parents: [meta.folderId] }, bytes, mime);
      meta.logs[m] = { id: res.id, v: res.version };
      const sent = live.filter(e => monthOf(e.t) === m && !e.up).map(e => e.i);
      await sTx(["log"], log => sent.forEach(i => { const r = all.find(x => x.i === i) || live.find(x => x.i === i); if (r){ r.up = 1; log.put(r); } }));
    }
    // remove month files that fell out of the window
    const keep = new Set([monthOf(now()), monthOf(cut)]);
    const files = await list("name contains 'log-' and '" + meta.folderId + "' in parents and trashed = false", "id,name");
    for (const f of files){ const m = (f.name.match(/log-(\d{4}-\d{2})/) || [])[1]; if (m && !keep.has(m) && m < monthOf(cut)){ await remove(f.id); delete meta.logs[m]; } }
  }

  /* ---------------- PDFs ---------------- */
  async function queuePdf(op, setId){ await sTx(["pdfq"], pq => pq.put({ i: op + ":" + setId + ":" + now(), op, setId, t: now() })); meta.dirty = true; await saveMeta(); schedule(true); }
  async function setPdfs(setId){
    const st = (await dbAll("sets")).find(s => s.id === setId); if (!st) return [];
    const byId = new Map((await dbAll("visits")).map(v => [v.id, v]));
    const kids = setKids(st).map(k => ({ childId: k.childId, child: liveChild(k.childId, k.child),
      pages: k.pages.map(p => p.map(id => byId.get(id)).filter(Boolean)).filter(p => p.length) })).filter(k => k.pages.length);
    const all = kids.flatMap(k => k.pages.flat()); if (!all.length) return [];
    const out = [{ kind: "form", name: agencyFileName(st.agency, all, kids), blob: await agencyPdf(kids, st.agency, st.practSig, st.practDate) }];
    const ag = invoiceAgency(st.agencyId, st.agency);
    if (ag){ const inv = await invoiceBlob(kids, ag); out.push({ kind: "invoice", name: invoiceFileName(st.agency, all), blob: inv.blob }); }
    return out;
  }
  async function pdfsFor(setId){ return list("'" + meta.pdfId + "' in parents and appProperties has { key='setId' and value='" + q(setId) + "' } and trashed = false", "id,name"); }
  async function pushPdfs(){
    const jobs = (await sAll("pdfq")).sort((a, b) => a.t - b.t);
    for (const j of jobs){
      for (const f of await pdfsFor(j.setId)) await remove(f.id);         // replace, never duplicate
      if (j.op === "put") for (const p of await setPdfs(j.setId))
        await upload({ name: p.name, parents: [meta.pdfId], appProperties: { setId: j.setId, kind: p.kind } }, new Uint8Array(await p.blob.arrayBuffer()), "application/pdf");
      await sTx(["pdfq"], pq => pq.delete(j.i));
    }
  }

  /* ---------------- retention (once a day) ---------------- */
  async function retention(){
    const today = new Date().toDateString();
    if (meta.lastRetention === today) return;
    const cut = now() - KEEP_DAYS * DAY;
    const sets = (await dbAll("sets")).filter(s => (s.created || 0) < cut);
    if (sets.length){
      const ids = new Set(sets.flatMap(s => setKids(s).flatMap(k => k.pages.flat())));
      nextLabel = "Removed " + plural(sets.length, "made form") + " older than 12 months";
      await dbWrite((vs, ss) => { ids.forEach(id => vs.delete(id)); sets.forEach(s => ss.delete(s.id)); });
      for (const s of sets) await sTx(["pdfq"], pq => pq.put({ i: "del:" + s.id + ":" + now(), op: "del", setId: s.id, t: now() }));
    }
    if (meta.pdfId){
      const old = await list("'" + meta.pdfId + "' in parents and createdTime < '" + new Date(cut).toISOString() + "' and trashed = false", "id");
      for (const f of old) await remove(f.id);
    }
    meta.lastRetention = today;
  }

  /* ---------------- one sync pass ---------------- */
  let retryTimer = 0, backoff = 0;
  async function syncOnce(){
    if (!navigator.onLine){ setStatus("offline", "No connection. Changes will upload when the phone is back online."); return; }
    if (!tokenValid()){ setStatus("auth", "Google needs a quick tap to reconnect."); return; }
    const startSeq = seq;
    setStatus("wait");
    try {
      await ensureFolders();
      // pick up changes made on another device
      if (meta.stateId){
        const fm = await fileMeta(meta.stateId);
        if (!fm || fm.trashed){ meta.stateId = null; meta.stateVer = null; }
        else if (meta.stateVer !== null && meta.stateVer !== undefined && String(fm.version) !== String(meta.stateVer)){
          const remote = await readRemoteState(); if (remote) await mergeRemote(remote);
        } else if (meta.stateVer === null || meta.stateVer === undefined){
          const remote = await readRemoteState(); if (remote) await mergeRemote(remote);
        }
      }
      await retention();
      const { bytes } = await encode(await buildState());
      const mime = GZ ? "application/gzip" : "application/json";
      const res = meta.stateId ? await update(meta.stateId, bytes, mime) : await upload({ name: "state.json" + (GZ ? ".gz" : ""), parents: [meta.folderId] }, bytes, mime);
      meta.stateId = res.id; meta.stateVer = res.version;
      await pushLogs();
      await pushPdfs();
      meta.lastSync = now(); lastErr = ""; backoff = 0;
      if (seq === startSeq && !(await sAll("pdfq")).length){ meta.dirty = false; firstPendingAt = 0; }
      await saveMeta();
      if (meta.dirty) schedule(true); else setStatus("ok");
    } catch(e){
      await saveMeta().catch(() => {});
      if (e instanceof NetError){ setStatus("offline", "No connection. Changes will upload when the phone is back online."); retryLater(30000); }
      else if (e instanceof AuthError){ setStatus("auth", "Google needs a quick tap to reconnect."); }
      else { lastErr = e.message || String(e); setStatus("error", lastErr); backoff = Math.min((backoff || 15000) * 2, 300000); retryLater(backoff); }
    }
  }
  function retryLater(ms){ clearTimeout(retryTimer); retryTimer = setTimeout(() => { if (meta && meta.dirty) flush(); }, ms); }

  /* ---------------- restore & revert ---------------- */
  /* add-only restore from Drive: used on a new phone or after data loss */
  async function restoreFromDrive(){
    await ensureFolders();
    const remote = await readRemoteState();
    if (!remote) return null;
    const puts = [], counts = { c:0, v:0, t:0, a:0 };
    const cur = await snapshot();
    for (const key in remote.recs){
      const kind = key[0], rec = remote.recs[key];
      if (kind === "s"){
        const s = migrateSettings(rec), merged = Object.assign({}, settings);
        if (!setupReady()) ["pLast","pFirst","discipline","addr1","addr2","phone"].forEach(k => merged[k] = s[k]);
        if (!merged.sig && s.sig) merged.sig = s.sig;
        const have = new Set(merged.agencies.map(a => a.id));
        s.agencies.forEach(a => { if (!have.has(a.id)){ merged.agencies.push(a); counts.a++; } });
        puts.push([key, merged]);
      } else if (!cur.has(key)){ puts.push([key, rec]); counts[kind]++; }
    }
    nextLabel = "Restored from Google Drive";
    await applyRecords(puts, []);
    // logs from Drive so "Recent changes" works on the new phone
    const files = await list("name contains 'log-' and '" + meta.folderId + "' in parents and trashed = false", "id,name,version");
    const mine = new Set((await sAll("log")).map(e => e.i)), add = [];
    for (const f of files){ const buf = await download(f.id); if (!buf) continue; const s = await decode(buf); unpack(s.g || {}, s.e || []).forEach(e => { if (!mine.has(e.i)) add.push(Object.assign(e, { up: 1 })); }); }
    if (add.length) await sTx(["log"], log => add.forEach(e => log.put(e)));
    await track(true);
    return counts;
  }

  /* recent changes: batches with edits or deletions, newest first */
  async function recentBatches(){
    const cut = now() - LOG_DAYS * DAY;
    const rows = (await sAll("log")).filter(e => e.t >= cut);
    const by = new Map();
    for (const e of rows){ if (!by.has(e.b)) by.set(e.b, { b: e.b, t: e.t, l: e.l, items: [] }); by.get(e.b).items.push(e); }
    return [...by.values()].filter(x => x.items.some(e => e.o !== "a")).sort((a, b) => b.t - a.t).map(x => Object.assign(x, { title: x.l || summary(x.items) }));
  }
  function summary(items){
    const word = { a: "Added", e: "Changed", d: "Deleted" };
    const first = items.find(e => e.o !== "a") || items[0];
    const more = items.length - 1;
    return word[first.o] + " " + first.n + (more > 0 ? " and " + plural(more, "other item") : "");
  }
  /* put things back the way they were before a batch */
  async function revert(batchId){
    const items = (await sAll("log")).filter(e => e.b === batchId);
    if (!items.length) return false;
    const cur = await snapshot();
    const puts = [], dels = [];
    for (const e of items){
      if (e.o === "a"){ if (cur.has(e.key)) dels.push(e.key); }
      else puts.push([e.key, e.p]);
    }
    const label = items[0].l || summary(items);
    nextLabel = "Undid: " + label;
    // write through the normal paths so the revert itself is logged and synced
    let ch = false;
    const vP = [], tP = [], vD = [], tD = [];
    for (const [key, rec] of puts){
      const kind = key[0], id = key.slice(2);
      if (kind === "s"){ Object.assign(settings, migrateSettings(Object.assign({}, rec))); }
      else if (kind === "c"){ const i = children.findIndex(c => c.id === id); if (i >= 0) children[i] = rec; else children.push(rec); ch = true; }
      else if (kind === "v") vP.push(rec); else if (kind === "t") tP.push(rec);
    }
    for (const key of dels){
      const kind = key[0], id = key.slice(2);
      if (kind === "c"){ const i = children.findIndex(c => c.id === id); if (i >= 0){ children.splice(i, 1); ch = true; } }
      else if (kind === "v") vD.push(id); else if (kind === "t") tD.push(id);
    }
    const setTouched = new Set([...tP.map(t => t.id), ...tD]);
    if (ch) store.set(NS + "sev.children", children);
    saveSettings();
    if (vP.length || tP.length || vD.length || tD.length)
      await dbWrite((vs, ss) => { vP.forEach(v => vs.put(v)); tP.forEach(t => ss.put(t)); vD.forEach(id => vs.delete(id)); tD.forEach(id => ss.delete(id)); });
    for (const id of setTouched){ const exists = (await dbAll("sets")).some(s => s.id === id); await queuePdf(exists ? "put" : "del", id); }
    return true;
  }

  /* ---------------- public ---------------- */
  window.Sync = {
    configured: isConfigured,
    connected,
    status: () => ({ status, msg: statusMsg, lastSync: meta && meta.lastSync, email: meta && meta.email, err: lastErr }),
    pending: pendingCount,
    onChange(f){ listeners.push(f); },
    label(l){ nextLabel = l; },
    changed(urgent){ return track(!!urgent); },
    pdfPut: id => queuePdf("put", id),
    pdfDel: id => queuePdf("del", id),
    async connect(){
      const ok = await signIn();
      if (!ok){ setStatus(connected() ? "auth" : "off", "Google sign-in was cancelled."); return false; }
      meta.connected = true; meta.dirty = true;
      // first connection: back up PDFs of forms already made (within the 12-month window)
      if (!meta.pdfBackfill){
        const cut = now() - KEEP_DAYS * DAY;
        const sets = (await dbAll("sets")).filter(s => (s.created || 0) >= cut);
        await sTx(["pdfq"], pq => sets.forEach(s => pq.put({ i: "put:" + s.id + ":" + now(), op: "put", setId: s.id, t: now() })));
        meta.pdfBackfill = now();
      }
      await saveMeta();
      await flush();
      return true;
    },
    async reconnect(){ const ok = await signIn(); if (ok){ await flush(); } return ok; },
    async disconnect(){ meta.connected = false; token = null; try { sessionStorage.removeItem(NS + "sev.gt"); } catch(e){} await saveMeta(); setStatus("off"); },
    async syncNow(){ if (!tokenValid()) return Sync.reconnect(); await flush(); return true; },
    async restoreFromDrive(){ if (!tokenValid() && !(await signIn())) return null; meta.connected = true; await saveMeta(); const c = await restoreFromDrive(); await flush(); return c; },
    recentBatches, revert,
    async init(){
      meta = await kvGet("meta", null);
      if (!meta){ meta = { known: {}, tomb: {}, logs: {}, connected: false, dirty: true }; }
      meta.known = meta.known || {}; meta.tomb = meta.tomb || {}; meta.logs = meta.logs || {};
      // first run: current data becomes the baseline (nothing to log)
      if (!meta.baseline){
        const cur = await snapshot(), t = now();
        for (const [k, v] of cur) meta.known[k] = { j: JSON.stringify(v), u: 0 };
        meta.baseline = t; meta.dirty = true;
      }
      // prune old tombstones (older than the keep window)
      const tc = now() - KEEP_DAYS * DAY; for (const k in meta.tomb) if (meta.tomb[k] < tc) delete meta.tomb[k];
      await saveMeta();
      loadToken();
      setStatus(connected() ? (meta.dirty ? "wait" : "ok") : "off");
      window.addEventListener("online", () => { if (connected()) flush(); });
      window.addEventListener("offline", () => { if (connected()) setStatus("offline", "No connection. Changes will upload when the phone is back online."); });
      document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden" && connected() && meta.dirty) flush(); if (document.visibilityState === "visible" && connected() && meta.dirty) flush(); });
      window.addEventListener("pagehide", () => { if (connected() && meta.dirty) flush(); });
      await track(false);                 // catch anything changed while sync wasn't running
      if (connected() && meta.dirty) flush();
    }
  };
})();
