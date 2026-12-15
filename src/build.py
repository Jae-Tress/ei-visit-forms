"""Rebuild the app from src/.
  app.html      base page (shared UI: setup, children, visit form, signature pad, dialogs)
  make_multi.py turns app.html into multi.html: visits wait per agency; "Sign & make" gives one
                PDF per agency, a page per child (another page past 10 visits)
  make_sync.py  adds Google Drive sync (multi.html -> synced.html)
  fill-multi.js fills the NJEIS-020 form (up to 10 rows per page)
  invoice.js    builds the agency invoice (Classic): a row per child, 1 hour per visit
  sync.js       Drive sync engine + change log
  config.json   Google OAuth client ID
Outputs: index.html (live) and beta/index.html (test: separate storage, "Visit Forms TEST" Drive folder)
Usage: python3 src/build.py /path/to/pdf-lib.min.js [--no-beta]   (pdf-lib 1.17.1, dist/pdf-lib.min.js)"""
import base64, json, os, sys, subprocess
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, '..')
lib = open(sys.argv[1]).read()
cfg = json.load(open(os.path.join(here, 'config.json')))
b64 = base64.b64encode(open(os.path.join(here, 'NJEIS-020-template.pdf'), 'rb').read()).decode()
strip = lambda s: s.replace("if (typeof module !== 'undefined') module.exports = { buildSevPdfMulti };", "").replace("if (typeof module !== 'undefined') module.exports = { buildInvoicePdf };", "")
multi = strip(open(os.path.join(here, 'fill-multi.js')).read())
inv = strip(open(os.path.join(here, 'invoice.js')).read())
sync = open(os.path.join(here, 'sync.js')).read()
subprocess.run([sys.executable, os.path.join(here, 'make_multi.py')], check=True)
subprocess.run([sys.executable, os.path.join(here, 'make_sync.py')], check=True)
base = open(os.path.join(here, 'synced.html')).read()
base = base.replace('/*PDFLIB*/', lib, 1).replace('/*FILLMULTI*/', multi, 1).replace('/*INVOICE*/', inv, 1).replace('/*SYNC*/', sync, 1).replace('__TEMPLATE_B64__', b64, 1)
cid = cfg.get('google_client_id', '') or '__none__'

def variant(ns, folder, beta):
    h = base.replace('const NS = "__NS__", DRIVE_FOLDER = "__DRIVE_FOLDER__", GOOGLE_CLIENT_ID = "__GOOGLE_CLIENT_ID__";',
                     'const NS = %s, DRIVE_FOLDER = %s, GOOGLE_CLIENT_ID = %s;' % (json.dumps(ns), json.dumps(folder), json.dumps(cid)), 1)
    if beta:
        h = h.replace('<title>Visit Forms</title>', '<title>Visit Forms TEST</title>', 1)
        h = h.replace('href="icons/', 'href="../icons/').replace('<link rel="manifest" href="manifest.webmanifest">', '')
        h = h.replace('<p id="subtitle">', '<p id="subtitle"><b style="color:#d64541">TEST VERSION</b> · ', 1)
    return h

open(os.path.join(root, 'index.html'), 'w').write(variant('', 'Visit Forms', False))
print('built index.html')
if '--no-beta' not in sys.argv:
    os.makedirs(os.path.join(root, 'beta'), exist_ok=True)
    open(os.path.join(root, 'beta', 'index.html'), 'w').write(variant('beta.', 'Visit Forms TEST', True))
    print('built beta/index.html')
