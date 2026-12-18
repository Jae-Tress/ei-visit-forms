import asyncio, json, time
from playwright.async_api import async_playwright
from t_common import *
async def main():
  drive('/__reset','POST')
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = await b.new_context(viewport={'width':390,'height':844}); await ctx.add_init_script(INIT)
    pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type=='error' and errs.append(m.text))
    await setup_phone(pg)
    print('before connect:', await status(pg), '| dot visible:', await pg.is_visible('#syncDot'), '| drive card:', await pg.is_visible('#driveCard'))
    await pg.click('nav button[data-tab=setup]'); await pg.click('#drvConnect')
    await pg.wait_for_selector('#modal:not(.hide)'); print('connect msg:', await pg.text_content('#mMsg')); await pg.click('#mOk')
    await wait_status(pg, 'ok'); print('after connect:', names())
    # urgent: a visit syncs within seconds
    t0 = time.time(); await visit(pg, 'Carter, Emma', '2026-12-10'); s1 = await status(pg)
    await wait_status(pg, 'ok'); print('visit synced in %.1fs (status right after save: %s)' % (time.time()-t0, s1))
    await visit(pg, 'Brooks, Liam', '2026-12-08'); await visit(pg, 'Carter, Emma', '2026-12-14', '3'); await wait_status(pg, 'ok')
    # make forms -> PDFs uploaded
    await pg.click('nav button[data-tab=forms]'); await pg.wait_for_timeout(300); await pg.click('#groupList .pill'); await pg.wait_for_selector('#v-group:not(.hide)')
    await pg.click('#grMake'); await pg.click('#mOk'); await pg.wait_for_selector('#stShare:not([disabled])')
    await wait_status(pg, 'ok'); await pg.wait_for_timeout(500)
    pdfs = [f for f in files() if f['mimeType']=='application/pdf']; print('PDFs after make:', [(f['name'], f['appProperties'].get('kind')) for f in pdfs])
    # undo -> PDFs removed; remake -> 2 PDFs again (replace, never duplicate)
    await pg.click('#stUndo'); await pg.click('#mOk'); await pg.wait_for_timeout(300); await wait_status(pg, 'ok')
    print('PDFs after undo:', len([f for f in files() if f['mimeType']=='application/pdf']))
    await pg.click('#groupList .pill'); await pg.wait_for_selector('#v-group:not(.hide)'); await pg.click('#grMake'); await pg.click('#mOk'); await pg.wait_for_selector('#stShare:not([disabled])'); await wait_status(pg, 'ok'); await pg.wait_for_timeout(500)
    print('PDFs after remake:', len([f for f in files() if f['mimeType']=='application/pdf']))
    # debounce: a Setup edit waits ~15s
    await pg.click('nav button[data-tab=setup]'); await pg.fill('#sPhone','555-0100'); await pg.click('#sSave')
    await pg.wait_for_timeout(400); st = await status(pg); n0 = len(drive('/__calls'))
    await pg.wait_for_timeout(8000); n1 = len(drive('/__calls'))
    await wait_status(pg, 'ok', 20000); n2 = len(drive('/__calls'))
    print('setup edit: status %s, calls during first 8s: %d, after: %d' % (st, n1-n0, n2-n1))
    # recent changes + undo of the undo-able
    await pg.click('#drvChanges'); await pg.wait_for_selector('#v-changes:not(.hide)'); await pg.wait_for_timeout(800)
    print('recent changes:', await pg.eval_on_selector_all('#chList .item b', 'els=>els.map(e=>e.textContent)'))
    print('state file:', [(f['name'], f['contentLen']) for f in files() if 'state' in f['name'] or 'log-' in f['name']])
    print('errors:', errs)
    await pg.screenshot(path='t1_changes.png'); await b.close()
asyncio.run(main())
