import asyncio, json, math, time, urllib.request
APP = 'http://localhost:8766/'
DRIVE = 'http://127.0.0.1:8780'
INIT = "window.__DRIVE_TEST = { api: '%s', token: 'test-token' };" % DRIVE
def drive(path, method='GET'):
    req = urllib.request.Request(DRIVE + path, method=method, data=b'' if method == 'POST' else None)
    with urllib.request.urlopen(req) as r: return json.loads(r.read() or b'null')
def files(): return drive('/__dump')
def names(): return sorted((f['name'], f['mimeType'].split('.')[-1]) for f in files())
async def sign(pg, sel):
    await pg.locator(sel).scroll_into_view_if_needed(); bb = await pg.locator(sel).bounding_box()
    await pg.mouse.move(bb['x']+30, bb['y']+120); await pg.mouse.down()
    for i in range(22): await pg.mouse.move(bb['x']+30+i*11, bb['y']+110+25*math.sin(i/3))
    await pg.mouse.up()
async def status(pg): return await pg.evaluate('Sync.status().status')
async def wait_status(pg, want, timeout=20000):
    await pg.wait_for_function('w => Sync.status().status === w', arg=want, timeout=timeout)
async def setup_phone(pg, kids=(('Carter','Emma'),('Brooks','Liam'))):
    await pg.goto(APP); await pg.wait_for_function('window.Sync && Sync.status')
    await pg.fill('#sLast','Sample'); await pg.fill('#sFirst','Jane'); await pg.fill('#sDisc','SI')
    await pg.fill('#sAddr1','1 St'); await pg.fill('#sPhone','555')
    await pg.fill('#sAgencies input','Classic Rehabilitation Ltd.'); await pg.dispatch_event('#sAgencies input','input'); await pg.click('#sSave')
    await pg.click('#mySigEdit'); await sign(pg,'#pad2'); await pg.click('#pad2Save')
    for last, first in kids:
        await pg.click('nav button[data-tab=children]'); await pg.click('#addChild')
        await pg.fill('#cLast',last); await pg.fill('#cFirst',first); await pg.fill('#cDob','2025-01-01'); await pg.select_option('#cCounty','Ocean'); await pg.fill('#cId','123')
        await pg.select_option('#cAgency', label='Classic Rehabilitation Ltd.'); await pg.locator('#cSlots .tp select').nth(0).select_option('10'); await pg.click('#cSave')
async def visit(pg, name, date, status_code='1'):
    await pg.click('nav button[data-tab=visit]'); await pg.select_option('#vChild', label=name)
    await pg.fill('#vDate', date); await pg.dispatch_event('#vDate','change')
    if not await pg.evaluate("!!vStart.get()"): await pg.locator('#vStartTP select').nth(0).select_option('10')
    await pg.select_option('#vStatus', status_code)
    await pg.click('#toReview'); await sign(pg,'#pad'); await pg.click('#makePdf'); await pg.wait_for_selector('#v-done:not(.hide)')
async def local_data(pg):
    return await pg.evaluate('''async()=>{ const s={...settings}; delete s.changedAt; delete s.backupAt;
      const v=(await dbAll("visits")).sort((a,b)=>a.id.localeCompare(b.id)); const t=(await dbAll("sets")).sort((a,b)=>a.id.localeCompare(b.id));
      return JSON.stringify({s, c: children, v, t}); }''')
