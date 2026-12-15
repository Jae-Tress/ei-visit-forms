import asyncio, json, shutil, base64
from playwright.async_api import async_playwright
from t_common import *
OLD = 'http://localhost:8772/'
async def main():
  drive('/__reset','POST')
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); errs=[]
    ctx = await b.new_context(viewport={'width':390,'height':844}); pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    # ---------- data made with today's live version ----------
    await pg.goto(OLD); await pg.wait_for_timeout(300)
    await pg.fill('#sLast','Sample'); await pg.fill('#sFirst','Jane'); await pg.fill('#sDisc','SI'); await pg.fill('#sAddr1','1 St'); await pg.fill('#sPhone','555')
    await pg.fill('#sAgencies input','Classic Rehabilitation Ltd.'); await pg.dispatch_event('#sAgencies input','input'); await pg.click('#sSave')
    await pg.click('#mySigEdit'); await sign(pg,'#pad2'); await pg.click('#pad2Save')
    for last, first in (('Carter','Emma'),('Brooks','Liam')):
        await pg.click('nav button[data-tab=children]'); await pg.click('#addChild')
        await pg.fill('#cLast',last); await pg.fill('#cFirst',first); await pg.fill('#cDob','2025-01-01'); await pg.select_option('#cCounty','Ocean'); await pg.fill('#cId','123')
        await pg.select_option('#cAgency', label='Classic Rehabilitation Ltd.'); await pg.locator('#cSlots .tp select').nth(0).select_option('10'); await pg.click('#cSave')
    for name, d in (('Carter, Emma','2026-12-01'),('Brooks, Liam','2026-12-02'),('Carter, Emma','2026-12-08')):
        await pg.click('nav button[data-tab=visit]'); await pg.select_option('#vChild', label=name); await pg.fill('#vDate', d); await pg.dispatch_event('#vDate','change')
        if not await pg.evaluate("!!vStart.get()"): await pg.locator('#vStartTP select').nth(0).select_option('10')
        await pg.click('#toReview'); await sign(pg,'#pad'); await pg.click('#makePdf'); await pg.wait_for_selector('#v-done:not(.hide)')
    await pg.click('nav button[data-tab=forms]'); await pg.wait_for_timeout(300); await pg.click('#groupList .pill'); await pg.wait_for_selector('#v-group:not(.hide)')
    await pg.click('#grMake'); await pg.click('#mOk'); await pg.wait_for_selector('#stShare:not([disabled])')
    await pg.click('nav button[data-tab=visit]'); await pg.select_option('#vChild', label='Brooks, Liam'); await pg.fill('#vDate','2026-12-09'); await pg.dispatch_event('#vDate','change')
    if not await pg.evaluate("!!vStart.get()"): await pg.locator('#vStartTP select').nth(0).select_option('10')
    await pg.click('#toReview'); await sign(pg,'#pad'); await pg.click('#makePdf'); await pg.wait_for_selector('#v-done:not(.hide)')
    before = await local_data(pg)
    oldpdf = await pg.evaluate('''async()=>{ await openSet((await dbAll("sets"))[0].id); await new Promise(r=>setTimeout(r,1500)); const u=new Uint8Array(await setBlob.arrayBuffer()); let t="";for(let i=0;i<u.length;i++)t+=String.fromCharCode(u[i]); return btoa(t); }''')
    # ---------- same storage, new version (no Drive configured, like the live build) ----------
    shutil.copy('/home/claude/ei-visit-forms/index.html', '/tmp/site3/index.html')
    await pg.goto(OLD); await pg.wait_for_function('window.Sync && Sync.status'); await pg.wait_for_timeout(800)
    after = await local_data(pg)
    print('new version, Drive not set up: data identical:', before == after, '| sync dot hidden:', not await pg.is_visible('#syncDot'), '| Drive card hidden:', not await pg.evaluate('!document.getElementById("driveCard").classList.contains("hide")'))
    newpdf = await pg.evaluate('''async()=>{ await openSet((await dbAll("sets"))[0].id); await new Promise(r=>setTimeout(r,1500)); const u=new Uint8Array(await setBlob.arrayBuffer()); let t="";for(let i=0;i<u.length;i++)t+=String.fromCharCode(u[i]); return btoa(t); }''')
    open('up_old.pdf','wb').write(base64.b64decode(oldpdf)); open('up_new.pdf','wb').write(base64.b64decode(newpdf))
    # app still works: a new visit with the new compact signature
    await pg.click('nav button[data-tab=visit]'); await pg.select_option('#vChild', label='Carter, Emma'); await pg.fill('#vDate','2026-12-14'); await pg.dispatch_event('#vDate','change')
    if not await pg.evaluate("!!vStart.get()"): await pg.locator('#vStartTP select').nth(0).select_option('10')
    await pg.click('#toReview'); await sign(pg,'#pad'); await pg.click('#makePdf'); await pg.wait_for_selector('#v-done:not(.hide)')
    a2 = json.loads(await local_data(pg)); bb = json.loads(before)
    print('old records untouched after a new visit:', all(any(x==y for y in a2['v']) for x in bb['v']), '| sets identical:', a2['t']==bb['t'], '| settings identical:', a2['s']==bb['s'])
    # ---------- then connect Drive (test harness) on the same data ----------
    await pg.add_init_script(INIT); await pg.goto(OLD); await pg.wait_for_function('window.Sync && Sync.status')
    await pg.click('nav button[data-tab=setup]'); await pg.click('#drvConnect'); await pg.click('#mOk'); await wait_status(pg,'ok')
    a3 = await local_data(pg)
    print('after connecting Drive: local data unchanged:', json.loads(a3) == a2, '| Drive has', sorted(f['name'] for f in files() if f['mimeType']!='application/vnd.google-apps.folder'))
    print('errors:', errs); await b.close()
asyncio.run(main())
