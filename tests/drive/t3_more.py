import asyncio, json, time, shutil
from playwright.async_api import async_playwright
from t_common import *
async def main():
  drive('/__reset','POST')
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); errs=[]
    ctx = await b.new_context(viewport={'width':390,'height':844}); await ctx.add_init_script(INIT); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    await setup_phone(pg)
    await pg.click('nav button[data-tab=setup]'); await pg.click('#drvConnect'); await pg.click('#mOk'); await wait_status(pg,'ok')
    for d in ('2026-12-01','2026-12-03','2026-12-08'): await visit(pg,'Carter, Emma',d)
    await wait_status(pg,'ok')
    # ---- signature size: new compact signatures vs the old full-size ones ----
    sz = await pg.evaluate('''async()=>{ const v=(await dbAll("visits"))[0]; const img=new Image(); img.src=v.sig; await img.decode(); return [v.sig.length, img.width, img.height]; }''')
    print('new signature: %d bytes as text, %dx%d px' % tuple(sz))
    # ---- second phone: restore, edit, both sync; phone A picks it up ----
    ctx2 = await b.new_context(viewport={'width':390,'height':844}); await ctx2.add_init_script(INIT); p2 = await ctx2.new_page(); p2.on('pageerror', lambda e: errs.append('p2 '+str(e)))
    await p2.goto(APP); await p2.wait_for_function('window.Sync && Sync.status'); await p2.click('#drvRestore'); await p2.click('#mOk'); await p2.wait_for_selector('#modal:not(.hide)'); await p2.wait_for_timeout(1200); await p2.click('#mOk')
    await p2.wait_for_function('Sync.status().status === "ok"', timeout=20000)
    await p2.click('nav button[data-tab=children]'); await p2.locator('#childList .pill').first.click(); await p2.fill('#cId','999-B'); await p2.click('#cSave')
    await p2.evaluate('Sync.syncNow()'); await p2.wait_for_function('Sync.status().status === "ok"', timeout=20000)
    await pg.evaluate('Sync.syncNow()'); await wait_status(pg,'ok')
    ids = await pg.evaluate('children.map(c=>c.last+":"+c.childId)'); print('phone A after phone B edit:', ids)
    # ---- undo "Made forms" via Recent changes removes its PDFs ----
    await pg.click('nav button[data-tab=forms]'); await pg.wait_for_timeout(300); await pg.click('#groupList .pill'); await pg.wait_for_selector('#v-group:not(.hide)')
    await pg.click('#grMake'); await pg.click('#mOk'); await pg.wait_for_selector('#stShare:not([disabled])'); await wait_status(pg,'ok'); await pg.wait_for_timeout(500)
    print('PDFs after make:', len([f for f in files() if f['mimeType']=='application/pdf']))
    await pg.click('nav button[data-tab=setup]'); await pg.click('#drvChanges'); await pg.wait_for_timeout(800)
    print('undoing:', await pg.text_content('#chList .item b'))
    await pg.locator('#chList .pill').first.click(); await pg.click('#mOk'); await pg.wait_for_timeout(800); await pg.click('#mOk'); await wait_status(pg,'ok'); await pg.wait_for_timeout(500)
    print('after undo: made forms', await pg.evaluate('(async()=>(await dbAll("sets")).length)()'), '| waiting visits', await pg.evaluate('(async()=>(await dbAll("visits")).filter(v=>!v.setId).length)()'), '| PDFs in Drive', len([f for f in files() if f['mimeType']=='application/pdf']))
    # ---- retention: a made form older than 12 months is removed (app + Drive) ----
    await pg.click('nav button[data-tab=forms]'); await pg.wait_for_timeout(300); await pg.click('#groupList .pill'); await pg.wait_for_selector('#v-group:not(.hide)')
    await pg.click('#grMake'); await pg.click('#mOk'); await pg.wait_for_selector('#stShare:not([disabled])'); await wait_status(pg,'ok'); await pg.wait_for_timeout(500)
    for f in files():
        if f['mimeType']=='application/pdf': drive('/__age?id=%s&days=400' % f['id'], 'POST')
    await pg.evaluate('''async()=>{ const s=(await dbAll("sets"))[0]; s.created = Date.now() - 400*864e5; await dbWrite(st => {}, true); const d=await db(); await new Promise(r=>{const t=d.transaction("sets","readwrite"); t.objectStore("sets").put(s); t.oncomplete=r;}); }''')
    # old log entry + an old month file
    await pg.evaluate('''async()=>{ const d = await new Promise(r=>{const q=indexedDB.open(NS+"sev-sync",1); q.onsuccess=()=>r(q.result);}); await new Promise(r=>{const t=d.transaction(["log","kv"],"readwrite"); t.objectStore("log").put({i:"old.0",b:"old",t:Date.now()-70*864e5,l:"Old change",o:"e",key:"s:settings",p:{},n:"x",up:1}); const kv=t.objectStore("kv"); const g=kv.get("meta"); g.onsuccess=()=>{ const m=g.result; m.v.lastRetention=null; kv.put(m); }; t.oncomplete=r;}); }''')
    folder = [f for f in files() if f['name']=='Visit Forms'][0]['id']
    await pg.evaluate('''async(fid)=>{ await fetch("%s/upload/drive/v3/files?uploadType=multipart",{method:"POST",headers:{Authorization:"Bearer test-token","Content-Type":"multipart/related; boundary=x"},body:'--x\\r\\nContent-Type: application/json\\r\\n\\r\\n'+JSON.stringify({name:"log-2026-09.json.gz",parents:[fid]})+'\\r\\n--x\\r\\nContent-Type: application/gzip\\r\\n\\r\\nzz\\r\\n--x--'}); }''' % DRIVE, folder)
    await pg.reload(); await pg.wait_for_function('window.Sync && Sync.status'); await pg.wait_for_timeout(500)
    await pg.evaluate('Sync.changed(true)'); await pg.evaluate('Sync.syncNow()'); await wait_status(pg,'ok'); await pg.wait_for_timeout(800)
    await pg.evaluate('Sync.syncNow()'); await wait_status(pg,'ok'); await pg.wait_for_timeout(500)
    print('retention: made forms left', await pg.evaluate('(async()=>(await dbAll("sets")).length)()'), '| PDFs left', len([f for f in files() if f['mimeType']=='application/pdf']),
          '| waiting visits kept', await pg.evaluate('(async()=>(await dbAll("visits")).filter(v=>!v.setId).length)()'))
    logs = sorted(f['name'] for f in files() if f['name'].startswith('log-')); print('log files:', logs)
    old = await pg.evaluate('''async()=>{ const d = await new Promise(r=>{const q=indexedDB.open(NS+"sev-sync",1); q.onsuccess=()=>r(q.result);}); return await new Promise(r=>{const q=d.transaction("log").objectStore("log").get("old.0"); q.onsuccess=()=>r(!!q.result);}); }''')
    print('70-day-old log entry still kept:', old)
    # ---- gzip timing on a realistic month (60 visits with signatures) ----
    t = await pg.evaluate('''async()=>{ const v=(await dbAll("visits"))[0] || {sig:settings.sig}; const sig = v.sig || settings.sig; const recs={}; for(let i=0;i<60;i++) recs["v:x"+i]={id:"x"+i,dateISO:"2026-12-01",status:"1",type:"DI",location:"1",start:"10:00",end:"11:00",minutes:60,sig:sig+(i%7?"":"A"),child:{first:"A",last:"B"},agency:"Classic"};
      const text=JSON.stringify(recs); const t0=performance.now(); const buf=await new Response(new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer(); const t1=performance.now();
      return [text.length, buf.byteLength, +(t1-t0).toFixed(1)]; }''')
    print('gzip of 60 visits: %d -> %d bytes in %s ms' % tuple(t))
    print('errors:', errs); await b.close()
asyncio.run(main())
